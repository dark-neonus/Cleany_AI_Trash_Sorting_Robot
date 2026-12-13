"""State machine of the box pipeline (docs/box-pipeline.md, proposal: docs/pipeline-proposal.md).

Math does what is predictable and models do what is not: the models only say what an item is
and grasp it; every other motion is a minimum-jerk move between named poses.

    WAIT      arm at home, doors closed: background difference against the empty tray
    SETTLE    wait until the image (nearly) stops changing (timeout: the item keeps rocking -> CLASSIFY anyway)
    CLASSIFY  detect every item over a few settled frames, classify each one, pick a target
    HOVER     move over the tray, gripper open
    GRASP     the grasper (policy or scripted) runs until the grasp check holds, or times out; a maybe
              (lifted with the fingers shut: a thin item, or nothing) and a timeout with the fingers shut
              are carried too, and the next CLASSIFY tells from the tray whether the item went
    CARRY     transit pose, then the bin of the class, gripper held by position; slip -> HOME
    RELEASE   open the gripper over the bin
    HOME      back to the start pose, then SETTLE and CLASSIFY again (the scene has changed)
    DROP      arm at home: the ESP32 doors open and close; for `other`, failed and stuck items
    RECOVER   a move jammed: let go, back the way the arm came, HOME, try again

All hardware comes in through small interfaces (see box_pipeline.py for the real ones and
tests/test_box_pipeline.py for fakes), so this module has no side effects on import.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import paced_move
from box_logic import (
    GRIPPER,
    GRIPPER_LOAD,
    JOINT_KEYS,
    BackgroundTrigger,
    GraspCheck,
    Item,
    SettleGate,
    approach_waypoint,
    change_mask,
    changed_share,
    choose_target,
    crop_box,
    group_detections,
    hold_command,
    interpolate,
    iou,
    max_joint_distance,
    record_failure,
    slipped,
    trajectory,
)


class Stop(Exception):
    """The user asked to stop."""


class Paused(Exception):
    """The emergency stop was pressed during a motion."""


class DoorError(RuntimeError):
    pass


class Clock:
    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float):
        if seconds > 0:
            time.sleep(seconds)


# --- door ----------------------------------------------------------------------------------------

class DoorSequencer:
    """One drop cycle on the ESP32 (scripts/common/drop_panel.py DropController).

    States (electronics/drop_firmware doorState()): OFF until the servos are attached at boot,
    OPENING / CLOSING while moving, PARTIAL while the doors move different ways or stand between
    the ends, STOPPED after STOP or an overload (latched: needs a person).

    OPEN is queued and only sent on the controller's next poll, so the status still says CLOSED
    for a moment: wait to see it leave CLOSED, then wait for CLOSED again."""

    def __init__(self, controller, clock: Clock, open_timeout_s=3.0, cycle_timeout_s=15.0, ready_timeout_s=30.0,
                 ready_hold_s=2.0, partial_s=1.0):
        self.controller, self.clock = controller, clock
        self.open_timeout_s, self.cycle_timeout_s, self.ready_timeout_s = open_timeout_s, cycle_timeout_s, ready_timeout_s
        self.ready_hold_s, self.partial_s = ready_hold_s, partial_s

    def _wait(self, condition, timeout_s, what, fatal=("STOPPED", "OFF"), hold_s=0.0):
        """Until condition holds for hold_s. PARTIAL is fatal only when it lasts partial_s."""
        end = self.clock.now() + timeout_s
        since, partial_since = None, None
        while self.clock.now() < end:
            now, status = self.clock.now(), self.controller.status
            if not status.connected:
                raise DoorError(f"drop mechanism disconnected while {what} ({status.message})")
            if status.state in fatal and status.state != "PARTIAL":
                raise DoorError(f"drop mechanism {status.state} while {what} ({status.message})")
            partial_since = (partial_since or now) if status.state == "PARTIAL" else None
            if "PARTIAL" in fatal and partial_since is not None and now - partial_since >= self.partial_s:
                raise DoorError(f"doors stuck half-way while {what} ({status.message})")
            since = (since if since is not None else now) if condition(status) else None
            if since is not None and now - since >= hold_s:
                return
            self.clock.sleep(0.05)
        raise DoorError(f"timeout ({timeout_s:g} s) while {what}, state {self.controller.status.state}")

    def calibrate(self):
        """One door cycle that also re-measures the current sensor's zero (the firmware's ZERO), sent once
        the arm and cameras are connected: their USB load moves the zero (electronics/ELECTRONICS.md)."""
        self.wait_ready()
        self.controller.calibrate_zero()
        self._wait(lambda s: s.calibrating or s.state != "CLOSED", self.open_timeout_s, "starting the door check",
                   fatal=("STOPPED", "OFF"))
        self.wait_ready()

    def wait_ready(self):
        """Connected and CLOSED for ready_hold_s, not calibrating. Opening the port can reset the
        C3: it reports OFF, then runs a door cycle with a zero measurement (CAL=1) after it."""
        end = self.clock.now() + self.ready_timeout_s
        while not self.controller.status.connected and self.clock.now() < end:
            self.clock.sleep(0.1)
        self._wait(lambda s: s.state == "CLOSED" and not s.calibrating, self.ready_timeout_s,
                   "waiting for CLOSED", fatal=("STOPPED",), hold_s=self.ready_hold_s)

    def drop(self):
        self.wait_ready()
        self.controller.send("OPEN")
        fatal = ("STOPPED", "OFF", "PARTIAL")
        self._wait(lambda s: s.state != "CLOSED", self.open_timeout_s, "opening", fatal)
        self._wait(lambda s: s.state == "CLOSED", self.cycle_timeout_s, "closing", fatal)


# --- graspers ------------------------------------------------------------------------------------

class ScriptedGrasper:
    """Fake grasp for testing the state machine without a model: lower to the `tray_low` pose,
    close the gripper, lift back to `hover`. Only grasps something placed under the `tray_low` pose.
    The plan advances paced by the arm (paced_move.py): slower while the arm lags it."""

    def __init__(self, poses, motion: dict, close_to: float = 0.0):
        self.poses, self.motion, self.close_to = poses, motion, close_to
        self.plan: list[dict] = []
        self.position, self.rate, self.last = 0.0, 1.0, None

    def reset(self, start: dict, box=None):
        m = self.motion
        opened = {**self.poses["tray_low"], GRIPPER: m["gripper_open"]}
        closed = {**opened, GRIPPER: self.close_to}
        lifted = {**self.poses["hover"], GRIPPER: self.close_to}
        self.plan = (trajectory(start, opened, m["speed_deg_s"], m["min_move_s"], m["fps"], m.get("ramp_s"))
                     + trajectory(opened, closed, m["speed_deg_s"], 0.8, m["fps"], m.get("ramp_s"))
                     + [closed] * int(0.3 * m["fps"])
                     + trajectory(closed, lifted, m["speed_deg_s"], m["min_move_s"], m["fps"], m.get("ramp_s")))
        self.position, self.rate, self.last = 0.0, 1.0, None

    def action(self, obs: dict) -> dict:
        if self.last is not None:
            lag = paced_move.worst_joint(self.last, obs)[1]  # the gripper is blocked on purpose: left out
            lag_deg = self.motion.get("lag_deg", paced_move.LAG_DEG)
            self.rate = paced_move.SMOOTH * self.rate + (1 - paced_move.SMOOTH) * paced_move.pacing(lag, lag_deg)
        self.position = min(self.position + self.rate, len(self.plan) - 1)
        i = int(self.position)
        self.last = interpolate(self.plan[i], self.plan[min(i + 1, len(self.plan) - 1)], self.position - i)
        return self.last


# --- the state machine ---------------------------------------------------------------------------

@dataclass
class Hooks:
    """What the state machine reports to the outside (log, display, recording)."""

    log: callable
    frame: callable = lambda obs, mode, detections=None, state="": None


class BoxPipeline:
    def __init__(self, arm, detector, classify, grasper, door, poses: dict, config: dict, hooks: Hooks,
                 clock: Clock | None = None, should_stop=lambda: False, paused=lambda: False):
        """arm: observe() -> obs dict (joints + 'front' [+ 'wrist'] RGB), send(action dict).
        detector(frame) -> [{'box', 'class', 'conf'}]; classify(items) sets item.cls / item.info.
        grasper: reset(start pose), action(obs) -> joint command. door: DoorSequencer or None."""
        self.arm, self.yolo, self.classify, self.grasper, self.door = arm, detector, classify, grasper, door
        self.poses, self.cfg, self.hooks = poses, config, hooks
        self.clock = clock or Clock()
        self.should_stop, self.paused = should_stop, paused
        self.log = hooks.log
        t = config["trigger"]
        self.region = tuple(t["tray_region"])
        self.trigger = BackgroundTrigger(self.region, t["pixel_diff"], t["occupied_fraction"],
                                         t.get("reference_shift_cells", 1))
        self.command: dict | None = None
        self.failed: list = []  # (box, attempts) of items that were not picked
        self.target: Item | None = None
        self.drops_in_a_row = 0
        self.move_from: dict | None = None  # where the current move leg started: the way back when it jams
        self.jam: paced_move.MoveError | None = None  # why the arm stopped
        self.jams = 0  # since the last release over a bin
        self.peak_load: float | None = None  # strongest gripper load of the last grasp attempt
        self.grasp_reason = ""  # GraspCheck.reason of the last grasp
        self.unverified: list | None = None  # box of an item carried on a maybe: the tray tells after HOME
        self.seen_items = 0  # items on the tray when the target was chosen
        self.from_timeout = False  # the carry starts where the grasp timed out, maybe low in the tray
        self.empty_carries = 0  # maybes in a row that left the item on the tray (it may have moved)
        self.state = "START"

    # -- low level ------------------------------------------------------------------------------

    def check(self):
        if self.should_stop():
            raise Stop
        if self.paused():
            raise Paused

    def observe(self) -> dict:
        return self.arm.observe()

    def detector(self, frame) -> list[dict]:
        """Detections centred in the tray region (items already in a bin are not seen) that lie on
        something new since the empty-tray reference: YOLO takes the arm, which hangs into the front
        view and is in the reference too, for an item."""
        x0, y0, x1, y1 = self.region
        found = [d for d in self.yolo(frame)
                 if x0 <= (d["box"][0] + d["box"][2]) / 2 <= x1 and y0 <= (d["box"][1] + d["box"][3]) / 2 <= y1]
        if not found or self.trigger.reference is None:
            return found
        t = self.cfg["trigger"]
        mask = change_mask(self.trigger.reference, frame, self.region, t["item_diff"])
        return [d for d in found if changed_share(d["box"], mask, self.region) >= t["min_changed_share"]]

    def joints(self, obs: dict) -> dict:
        return {k: obs[k] for k in JOINT_KEYS}

    def send(self, command: dict):
        self.command = dict(command)
        self.arm.send(self.command)

    def tick(self, started: float):
        self.clock.sleep(1 / self.cfg["motion"]["fps"] - (self.clock.now() - started))

    def move_to(self, target: dict, mode: str, on_step=None):
        """Minimum-jerk move from where the arm is (gripper: from its last command), paced by the arm
        (paced_move.py): the plan slows down smoothly while the arm lags it, and the move ends when the
        arm has settled on the pose. False when on_step aborted it (a slipped item)."""
        m = self.cfg["motion"]
        limits = getattr(self.arm, "limits", None)  # the real arm: scripted moves run under their own limits
        if limits is not None:
            limits("move")
        start = self.move_start()

        def on_tick(obs):
            self.hooks.frame(obs, mode, state=self.state)
            return on_step(obs) if on_step is not None else None

        waypoint = approach_waypoint(start, target, self.poses, m.get("approach"))
        for leg in ([waypoint] if waypoint else []) + [target]:
            if waypoint and leg is target:  # the second leg starts from where the arm is
                start = self.move_start()
            self.move_from = self.joints(self.observe())
            result = paced_move.run(start, leg, speed=m["speed_deg_s"], min_s=m["min_move_s"], fps=m["fps"],
                                    observe=self.observe, send=self.send, clock=self.clock, check=self.check,
                                    lag_deg=m.get("lag_deg", paced_move.LAG_DEG), on_tick=on_tick,
                                    ramp_s=m.get("ramp_s"), arrive_deg=m.get("arrive_deg", paced_move.ARRIVE_DEG),
                                    idle_s=m.get("idle_s", paced_move.IDLE_S))
            if result.aborted:
                break
            if result.error > paced_move.SHORT_DEG:
                self.log("arm_short", cls=mode, joint=result.joint, degrees=round(result.error, 1))
        return not result.aborted

    def move_start(self) -> dict:
        """Where a move starts: the last command for every joint the arm is following (closer than the lag
        limit), else where the arm is. Starting from the measured position after the pick model, which led the
        arm by ~9 degrees, made the goal jump back and the arm stall and reverse (2026-11-30). The gripper
        always starts from its command: it may be blocked by the item on purpose."""
        start = self.joints(self.observe())
        if self.command is None:
            return start
        lag = self.cfg["motion"].get("lag_deg", paced_move.LAG_DEG)
        for k in start:
            if k == GRIPPER or abs(self.command[k] - start[k]) <= lag:
                start[k] = self.command[k]
        return start

    def hold(self, seconds: float, mode: str):
        end = self.clock.now() + seconds
        while self.clock.now() < end:
            began = self.clock.now()
            self.check()
            self.send(self.command)
            self.hooks.frame(self.observe(), mode, state=self.state)
            self.tick(began)

    def front_frames(self, n: int | None = None):
        """Front frames at the control rate while the arm holds still (it keeps its command)."""
        count = 0
        while n is None or count < n:
            began = self.clock.now()
            self.check()
            if self.command is not None:
                self.send(self.command)
            obs = self.observe()
            yield obs
            count += 1
            self.tick(began)

    def while_door(self, door_call, label: str):
        """Run a door call (it blocks for seconds) in the background while the cameras keep being read,
        shown and recorded, and the arm keeps its command. Its errors are raised here."""
        errors = []

        def run():
            try:
                door_call()
            except BaseException as error:  # noqa: BLE001  raised in the pipeline's thread below
                errors.append(error)

        worker = threading.Thread(target=run, name="door", daemon=True)
        worker.start()
        for obs in self.front_frames():
            self.hooks.frame(obs, "yolo", state=label)
            if not worker.is_alive():
                break
        if errors:
            raise errors[0]

    # -- states ---------------------------------------------------------------------------------

    def start(self):
        self.state = "START"
        if self.door is not None:
            self.log("door_wait")
            self.while_door(self.door.wait_ready, "START: waiting for the doors")
        self.move_to(self.poses["home"], "yolo")
        if self.door is not None:  # the doors only open with the arm at home
            self.log("door_check")
            self.while_door(self.door.calibrate, "START: door check")
        # Reference after the door is closed and the arm is home: the tray must be empty now
        frames = list(self.front_frames(5))
        self.trigger.set_reference(frames[-1]["front"])
        self.log("ready", reference="taken")
        return "WAIT"

    def wait(self):
        every = self.cfg["trigger"].get("yolo_every_n", 5)
        for i, obs in enumerate(self.front_frames()):
            front = obs["front"]
            fraction = self.trigger.fraction(front)
            detections = self.detector(front) if i % every == 0 else []
            self.hooks.frame(obs, "yolo", detections, f"WAIT change {fraction:.3f}")
            if fraction > self.trigger.min_fraction or detections:
                self.log("triggered", changed=round(fraction, 4), detections=len(detections))
                return "SETTLE"

    def settle(self):
        t = self.cfg["trigger"]
        gate = SettleGate(self.region, t["pixel_diff"], t["still_fraction"], t["settle_s"])
        started = self.clock.now()
        for obs in self.front_frames():
            now = self.clock.now()
            settled = gate.update(now, obs["front"])
            self.hooks.frame(obs, "yolo", state=f"SETTLE {now - started:.1f}s")
            if settled:
                return "CLASSIFY"
            if now - started > t["settle_timeout_s"]:
                # A round can rocks for 20-30 s (2026-12-01): classify it anyway, the pick model copes
                self.log("never_settled", seconds=round(now - started, 1))
                return "CLASSIFY"

    def classify_tray(self):
        t = self.cfg["trigger"]
        frames, last = [], None
        for obs in self.front_frames(t["classify_frames"]):
            detections = self.detector(obs["front"])
            for d in detections:
                d["crop"] = crop_box(obs["front"], d["box"], self.cfg["classifier"].get("crop_pad", 0.15))
            frames.append(detections)
            self.hooks.frame(obs, "yolo", detections, "CLASSIFY")
            last = obs["front"]
        items = group_detections(frames)
        self.classify(items)
        occupied = self.trigger.occupied(last)
        self.log("classified", occupied=occupied,
                 items=[{"cls": it.cls, "box": [round(v) for v in it.box], **it.info} for it in items])
        if self.unverified is not None:
            self.check_carry(items)
        self.target = choose_target(items, self.failed, self.cfg["grasp"]["max_attempts"])
        if self.target is not None:
            self.seen_items = len(items)
            self.drops_in_a_row = 0
            self.log("target", cls=self.target.cls, box=[round(v) for v in self.target.box])
            return "HOVER"
        if items or occupied:
            return "DROP"
        self.failed.clear()
        self.drops_in_a_row = self.empty_carries = 0
        return "WAIT"

    def check_carry(self, items: list[Item]):
        """After a carry on a maybe (a thin item, or a timeout with the fingers shut): is the item gone
        from the tray? Gone: nothing at its place and fewer items than before (one that was only pushed
        elsewhere is still counted). Otherwise a failed attempt; it may have moved, so maybes in a row
        also count, and after max_attempts the item is given up."""
        box, self.unverified = self.unverified, None
        max_attempts = self.cfg["grasp"]["max_attempts"]
        if len(items) < self.seen_items and not any(iou(it.box, box) > 0.1 for it in items):
            self.log("sort_confirmed", box=[round(v) for v in box])
            self.failed = [(b, n) for b, n in self.failed if iou(b, box) <= 0.3]
            self.empty_carries = 0
            return
        if not items:  # nothing detected, yet not fewer than before: nothing to count against
            return
        self.empty_carries += 1
        item = max(items, key=lambda it: iou(it.box, box))
        attempts = max(record_failure(self.failed, item.box), self.empty_carries)
        self.log("carried_nothing", cls=item.cls, attempt=attempts, of=max_attempts)
        if attempts >= max_attempts:
            self.failed.append((list(item.box), max_attempts))  # choose_target leaves it to the doors
            self.empty_carries = 0
            self.log("gave_up", cls=item.cls, box=[round(v) for v in item.box])

    def hover(self):
        # A pick model starts with the gripper as open as it was when its demos started
        opening = getattr(self.grasper, "start_gripper", self.cfg["motion"]["gripper_open"])
        self.move_to({**self.poses["hover"], GRIPPER: opening}, self.target.cls)
        return "GRASP"

    def grasp(self):
        g, cls = self.cfg["grasp"], self.target.cls
        limits = getattr(self.arm, "limits", None)  # the real arm: the pick model runs with its demos' limits
        if limits is not None:
            limits("demo")
        try:
            grasped = self.run_grasper()
        finally:
            if limits is not None:
                limits("move")
        if grasped:
            self.unverified = list(self.target.box) if self.grasp_reason == "closed" else None
            return "CARRY"
        gripper = self.observe()[GRIPPER]
        if g.get("timeout_carry_deg") is not None and gripper <= g["timeout_carry_deg"]:
            # The fingers are shut on something or nothing: opening here dropped a lifted jug into a corner
            # the model could not grasp from (2026-12-01). Carry it to the bin; the tray tells after HOME.
            self.grasped_at, self.unverified, self.from_timeout = gripper, list(self.target.box), True
            self.log("timeout_carry", cls=cls, gripper=round(gripper, 1),
                     peak_load=None if self.peak_load is None else round(self.peak_load))
            return "CARRY"
        attempts = record_failure(self.failed, self.target.box)
        self.log("grasp_failed", cls=cls, attempt=attempts, of=g["max_attempts"],
                 peak_load=None if self.peak_load is None else round(self.peak_load))
        # The fingers are open: nothing is held
        self.move_to({**self.joints(self.observe()), GRIPPER: self.cfg["motion"]["gripper_open"]}, cls)
        if attempts < g["max_attempts"]:
            return "HOVER"
        self.log("gave_up", cls=cls, box=[round(v) for v in self.target.box])
        return "HOME"

    def run_grasper(self) -> bool:
        """The grasper until the grasp check holds (True) or the timeout (False)."""
        g, cls = self.cfg["grasp"], self.target.cls
        self.grasper.reset(self.joints(self.observe()) | {GRIPPER: self.command[GRIPPER]}, list(self.target.box))
        check = GraspCheck(self.poses["hover"], g["blocked_deg"], g["lift_joint"], g["lift_deg"], g["hold_s"],
                           g.get("still_deg_s", 25.0), g.get("held_load"), g.get("closed_deg"),
                           g.get("closed_hold_s", 0.5), g.get("twitch_s", 0.0))
        started, self.peak_load = self.clock.now(), None
        while self.clock.now() - started < g["timeout_s"]:
            began = self.clock.now()
            self.check()
            obs = self.observe()
            self.send(self.grasper.action(obs))
            if obs.get(GRIPPER_LOAD) is not None:  # the strongest squeeze of the attempt, for the log
                self.peak_load = max(self.peak_load or 0.0, abs(float(obs[GRIPPER_LOAD])))
            ok = check.update(self.clock.now(), {**self.joints(obs), GRIPPER_LOAD: obs.get(GRIPPER_LOAD)},
                              self.command)
            self.hooks.frame(obs, cls, state=f"GRASP {self.clock.now() - started:.1f}s")
            if ok:
                self.grasped_at, self.grasp_reason = obs[GRIPPER], check.reason
                load = obs.get(GRIPPER_LOAD)
                self.log("grasped", cls=cls, gripper=round(obs[GRIPPER], 1), by=check.reason,
                         load=None if load is None else round(float(load)),
                         seconds=round(self.clock.now() - started, 1))
                return True
            self.tick(began)
        return False

    def carry(self):
        g, cls = self.cfg["grasp"], self.target.cls
        holding = hold_command(self.grasped_at, g["squeeze_deg"])

        def watch(obs):
            if slipped(obs[GRIPPER], self.grasped_at, g["slip_deg"]):
                self.log("slipped", cls=cls, gripper=round(obs[GRIPPER], 1), grasped_at=round(self.grasped_at, 1))
                return False
            return True

        # After a timeout the arm may be low in the tray: up to hover first, as before a new attempt
        first, self.from_timeout = ("hover",) if self.from_timeout else (), False
        for pose in (*first, "transit", f"{cls}_bin"):
            if not self.move_to({**self.poses[pose], GRIPPER: holding}, cls, on_step=watch):
                return "HOME"
        return "RELEASE"

    def release(self):
        m, cls = self.cfg["motion"], self.target.cls
        self.move_to({**self.joints(self.observe()), GRIPPER: m["gripper_open"]}, cls)
        self.hold(m["release_s"], cls)
        self.jams = 0
        if self.unverified is None:
            self.log("sorted", cls=cls)
            # A sorted item frees its place: forget failures recorded there
            self.failed = [(box, n) for box, n in self.failed if iou(box, self.target.box) <= 0.3]
            self.empty_carries = 0
        else:
            self.log("sorted", cls=cls, maybe=True)  # check_carry confirms it from the tray
        return "HOME"

    def home(self):
        self.move_to(self.poses["home"], "yolo")
        return "SETTLE"

    def drop(self):
        if max_joint_distance(self.joints(self.observe()), self.poses["home"]) > 5:
            self.move_to(self.poses["home"], "yolo")  # the doors only open with the arm at home
        self.drops_in_a_row += 1
        if self.door is None:
            self.log("clear_tray", reason="no drop mechanism: take the items out by hand")
            for obs in self.front_frames():
                self.hooks.frame(obs, "yolo", state="DROP: clear the tray by hand")
                if not self.trigger.occupied(obs["front"]):
                    break
        else:
            self.log("drop", in_a_row=self.drops_in_a_row)
            self.while_door(self.door.drop, "DROP: doors moving")
        self.failed.clear()
        if self.drops_in_a_row >= self.cfg["door"]["max_drops_in_a_row"]:
            # Still "occupied" after dropping everything: the empty-tray reference is stale
            # (light changed, tray moved). The doors just emptied the tray, so take a new one.
            frames = list(self.front_frames(5))
            self.trigger.set_reference(frames[-1]["front"])
            self.drops_in_a_row = 0
            self.log("reference_refreshed")
            return "WAIT"
        return "SETTLE"

    def recover(self):
        """A move jammed (an item caught on the box, 2026-12-01): stop pushing, let go, go back the way
        the arm came (it was free there), then home and look again. Too many in a row, or the way back
        jams too: the error ends the run, and a person has to look."""
        error, back, gripper = self.jam, self.move_from, self.cfg["motion"]["gripper_open"]
        self.jams += 1
        self.log("jammed", error=str(error), in_a_row=self.jams)
        if self.jams >= self.cfg["motion"].get("max_jams", 3):
            raise error
        self.send({**self.joints(self.observe()), GRIPPER: self.command[GRIPPER]})  # relax where it is
        self.hold(0.5, "yolo")
        self.move_to({**self.joints(self.observe()), GRIPPER: gripper}, "yolo")
        self.hold(self.cfg["motion"]["release_s"], "yolo")
        self.move_to({**back, GRIPPER: gripper}, "yolo")
        self.unverified, self.from_timeout = None, False
        return "HOME"

    # -- loop -----------------------------------------------------------------------------------

    HANDLERS = {"WAIT": "wait", "SETTLE": "settle", "CLASSIFY": "classify_tray", "HOVER": "hover",
                "GRASP": "grasp", "CARRY": "carry", "RELEASE": "release", "HOME": "home", "DROP": "drop",
                "RECOVER": "recover"}

    def run(self, max_states: int | None = None):
        """Run until stopped. max_states limits the number of state changes (tests)."""
        while True:
            try:
                self.state = self.start()
                break
            except Paused:
                self.wait_while_paused()
        count = 0
        while max_states is None or count < max_states:
            self.log("state", state=self.state)
            try:
                self.state = getattr(self, self.HANDLERS[self.state])()
            except Paused:
                self.state = self.wait_while_paused()
            except paced_move.MoveError as error:
                if self.state == "RECOVER":  # the way back jammed too
                    raise
                self.jam, self.state = error, "RECOVER"
            count += 1

    def wait_while_paused(self):
        """Emergency stop: keep commanding the measured pose (the guard needs the calls to finish
        the release, and on resume the arm then stays where it was put), then go home."""
        self.log("estop", action="paused")
        while self.paused():
            if self.should_stop():
                raise Stop
            self.send(self.joints(self.observe()))
            self.clock.sleep(1 / self.cfg["motion"]["fps"])
        try:
            self.hold(2.5, "yolo")  # the guard blends the torque back in over ESTOP_RESUME_S (2 s)
        except Paused:  # pressed again while resuming
            return self.wait_while_paused()
        self.log("estop", action="resumed")
        return "HOME"

    def shutdown(self):
        """After a stop: back home, gripper as in the home pose. Errors here are reported, not raised."""
        try:
            self.should_stop = lambda: False
            self.paused = lambda: False
            self.move_to(self.poses["home"], "yolo")
        except Exception as error:  # noqa: BLE001
            self.log("shutdown_error", error=f"{error.__class__.__name__}: {error}")
