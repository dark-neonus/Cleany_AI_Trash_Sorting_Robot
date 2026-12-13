"""Pick recording session (scripts/run/pick_session.py) without arms, cameras, doors or GPU."""

import json
from pathlib import Path

import numpy as np
import pytest
import yaml
from box_logic import GRIPPER, JOINT_KEYS
from box_states import Hooks
from dino_classifier import Decision
from pick_session import Commands, PickSession, PickStore, Status, changed_box, safe_name

ROOT = Path(__file__).parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "box_pipeline.yaml").read_text())
RECORDING = yaml.safe_load((ROOT / "config" / "pick_recording.yaml").read_text())


def pose(**degrees):
    return {k: float(degrees.get(k.split(".")[0], 0)) for k in JOINT_KEYS}


POSES = {"home": pose(shoulder_lift=-100, elbow_flex=95), "hover": pose(shoulder_lift=-40),
         "transit": pose(shoulder_lift=-60),
         "metal_bin": pose(shoulder_pan=-40, shoulder_lift=-50), "plastic_bin": pose(shoulder_pan=40, shoulder_lift=-50)}


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += max(s, 1 / 30)


def tray(items=()):
    frame = np.full((480, 640, 3), 90, dtype=np.uint8)
    for x, y in items:
        frame[y:y + 60, x:x + 60] = 200
    return frame


def library(root=None):
    """One training object per button: the session refuses a record without a chosen object."""
    from item_registry import Item, Registry

    items = {i: Item(i, cls, i) for i, cls in (("m01", "metal"), ("p01", "plastic"), ("o01", "other"))}
    return Registry(items, root=root)


CHOICE = {"metal": "m01", "plastic": "p01", "pick_other": "o01", "other": "o01"}


class World:
    """Tray, follower, leader with a person's hand on it, doors, dataset recorder and button presses.

    presses: [(phase, command or 'stop', item position or None)], each sent once the session enters
    that phase. human: 'grasp' (lower, close, lift), 'idle' (never grasps) during RECORDING."""

    def __init__(self, presses, human="grasp", dino=None, estop_at=None):
        self.clock = FakeClock()
        self.presses, self.human, self.dino, self.estop_at = list(presses), human, dino, estop_at
        self.items, self.drops, self.stop = [], 0, False
        self.follower = dict(POSES["home"])
        self.holding = False
        self.leader = pose(shoulder_pan=10)  # starts away from the follower
        self.leader_torque, self.released_at = False, None
        self.phase, self.phase_since = None, 0.0
        self.episodes = {"begun": 0, "frames": 0, "saved": 0, "cancelled": 0}
        self.commands = Commands()
        self.commands.position = "s01"  # the start position chosen in the drawing
        self.events = []
        self.registry = library()

    # follower
    def observe(self):
        return {**self.follower, "front": tray(self.items), "wrist": np.zeros((360, 640, 3), np.uint8)}

    def send(self, action):
        # lowered onto the tray by the person (a scripted close at transit is above it: grabs nothing)
        low = self.phase == "RECORDING" and -70 <= self.follower["shoulder_lift.pos"] <= -50
        if self.items and low and self.follower[GRIPPER] > 20 >= action[GRIPPER]:
            self.holding = True
        elif action[GRIPPER] > 30:
            self.holding = False
        self.follower = dict(action)
        if self.holding:
            self.follower[GRIPPER] = max(action[GRIPPER], 15)

    def extras(self):
        return {k: np.zeros(6, np.float32) for k in ("velocity", "load", "current", "temperature", "voltage")}

    # leader
    def read(self):
        if self.leader_torque:
            pushed = self.phase == "ARMED" and self.clock.t - self.phase_since > 1.5
            return {**self.leader, "shoulder_pan.pos": self.leader["shoulder_pan.pos"] + (5 if pushed else 0)}
        if self.phase == "RECORDING" and self.human == "grasp":
            t = self.clock.t - self.released_at
            hover = POSES["hover"]["shoulder_lift.pos"]
            lift = hover - 20 * min(t, 1) + 15 * min(max(t - 2, 0), 1)
            grip = 60 if t < 1 else 0
            self.leader = {**self.leader, "shoulder_lift.pos": lift, GRIPPER: grip}
        return dict(self.leader)

    def command(self, degrees):
        assert self.leader_torque, "commanded the leader with its torque off"
        self.leader = dict(degrees)

    def set_torque(self, on):
        self.leader_torque = on
        if not on:
            self.released_at = self.clock.t

    # perception
    def detector(self, frame):
        return [{"box": [x, y, x + 60, y + 60], "class": "item", "conf": 0.9} for x, y in self.items]

    def embed(self, crops):
        return np.ones((len(crops), 4), np.float32) / 2

    def decide(self, vector):
        return None if self.dino is None else Decision(self.dino, {}, "test")

    # door
    def drop(self):
        self.drops += 1
        self.items.clear()

    # dataset
    def begin(self, task, item):
        assert item["embedding"].shape == (4,) and len(item["box"]) == 4 and len(item["drop_center"]) == 2
        self.episodes["begun"] += 1
        self.begun_with = item

    def add(self, obs, action, extras):
        self.episodes["frames"] += 1

    def cancel(self):
        self.episodes["cancelled"] += 1

    def save(self):
        self.episodes["saved"] += 1
        return self.episodes["saved"] - 1

    # session events: drive the button presses and the emergency stop
    def log(self, event, **data):
        self.events.append((event, data))
        if event == "phase":
            self.phase, self.phase_since = data["phase"], self.clock.t
            if self.presses and self.presses[0][0] == data["phase"]:
                _, command, item = self.presses.pop(0)
                if item is not None:
                    self.items.append(item)
                if command == "stop":
                    self.stop = True
                else:
                    if command in CHOICE and self.commands.item == "":
                        self.commands.item = CHOICE[command]  # the object chosen in the panel
                    self.commands.put(command)

    def paused(self):
        return self.estop_at is not None and self.estop_at <= self.clock.t < self.estop_at + 1

    def run(self, tmp_path, recording=RECORDING):
        store = PickStore(tmp_path, recording["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
        self.status = Status()
        session = PickSession(self, self, self.detector, self.embed, self.decide, self, self, store, POSES, CONFIG,
                              recording, Hooks(self.log), self.commands, self.status, clock=self.clock,
                              should_stop=lambda: self.stop or self.clock.t > 60, paused=self.paused,
                              registry=self.registry)
        session.run()
        return store

    def kept(self, store):
        return [json.loads(line) for line in store.records.read_text().splitlines()] if store.records.exists() else []


def test_metal_episode_is_recorded_from_hover_until_lifted(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    store = world.run(tmp_path)
    assert world.episodes["begun"] == 1 and world.episodes["saved"] == 1 and world.episodes["frames"] > 30
    [record] = world.kept(store)
    assert record["material"] == "metal" and record["kind"] == "episode" and record["ended"] == "lifted"
    assert record["seconds"] < 10 and record["episode"] == 0
    assert record["label_from"] == "tray_change"
    labels = list((store.yolo / "labels").glob("pick_*.txt"))
    assert len(labels) == 1 and labels[0].read_text().startswith("0 ")  # class metal
    assert list((store.yolo / "labels").glob("empty_*.txt"))  # negative frame of the empty tray
    assert len(list((store.crops / "metal").glob("m01_*.jpg"))) == 1 and record["item_id"] == "m01"
    assert world.drops == 1  # only at setup: the item went back onto the tray
    assert world.follower == POSES["home"] and not world.leader_torque


def test_discard_drops_the_episode_and_its_files(tmp_path):
    world = World([("READY", "plastic", (300, 200)), ("READY", "discard", None), ("READY", "stop", None)])
    store = world.run(tmp_path)
    assert world.episodes["cancelled"] == 1 and world.episodes["saved"] == 0
    assert world.kept(store) == [] and not list((store.yolo / "labels").glob("pick_*"))
    assert not list((store.crops / "plastic").glob("*.jpg"))


def test_other_item_is_classified_and_dropped_without_an_episode(tmp_path):
    world = World([("READY", "other", (300, 200)), ("READY", "stop", None)])
    store = world.run(tmp_path)
    assert world.drops == 2 and world.episodes["begun"] == 0
    [record] = world.kept(store)
    assert record["kind"] == "other" and record["material"] == "other"


def test_an_episode_without_a_grasp_ends_at_the_timeout_with_a_warning(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], human="idle")
    store = world.run(tmp_path)
    [record] = world.kept(store)
    assert record["ended"] == "timeout" and record["seconds"] == pytest.approx(20, abs=0.2)
    assert "timeout" in world.status.warning


def test_without_leader_hold_the_episode_starts_on_space(tmp_path):
    recording = {**RECORDING, "start": {**RECORDING["start"], "leader_hold": False}}
    world = World([("READY", "metal", (300, 200)), ("ARMED", "start", None), ("READY", "stop", None)])
    store = world.run(tmp_path, recording)
    assert world.kept(store)[0]["ended"] == "lifted"


def test_emergency_stop_while_recording_discards_the_episode(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)])
    # the emergency stop comes 0.5 s into the recording
    original = world.log

    def log(event, **data):
        original(event, **data)
        if event == "phase" and data["phase"] == "RECORDING":
            world.estop_at = world.clock.t + 0.5
    world.log = log
    store = world.run(tmp_path)
    assert world.episodes["cancelled"] == 1 and world.episodes["saved"] == 0 and world.kept(store) == []
    assert "Emergency stop" in world.status.warning


def test_changed_box_finds_the_item_and_ignores_noise():
    empty = tray()
    box = changed_box(empty, tray([(300, 200)]), (0, 0, 640, 480), 25)
    assert box == pytest.approx([300, 200, 360, 260], abs=4)
    noisy = empty.copy()
    noisy[100:104, 100:104] = 255  # one blurred cell
    assert changed_box(empty, noisy, (0, 0, 640, 480), 25) is None


def test_item_names_are_safe_gallery_prefixes():
    assert safe_name("Red Bull_can 2") == "red-bull-can-2" and safe_name("  ") == "item"


def test_pick_other_records_an_episode_of_class_other(tmp_path):
    world = World([("READY", "pick_other", (300, 200)), ("READY", "stop", None)])
    store = world.run(tmp_path)
    [record] = world.kept(store)
    assert record["material"] == "other" and record["kind"] == "episode" and record["ended"] == "lifted"
    assert record["session"] == store.session
    assert len(list((store.crops / "other").glob("o01_*.jpg"))) == 1
    assert list((store.yolo / "labels").glob("pick_*.txt"))[0].read_text().startswith("2 ")
    assert world.drops == 1 and world.status.counts["other"] == 1 and world.status.counts["saved"] == 0


def test_the_arm_in_view_is_never_taken_for_the_item(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    detect = world.detector
    arm = {"box": [215, 2, 415, 100], "class": "item", "conf": 0.99}  # YOLO sees the arm, with or without an item
    world.detector = lambda frame: [arm, *detect(frame)]
    [record] = world.kept(world.run(tmp_path))
    assert record["target_box"] == pytest.approx([300, 200, 360, 260], abs=4)
    assert record["yolo_boxes"] == [[300, 200, 360, 260]]

    empty = World([("READY", "metal", None), ("READY", "stop", None)])
    empty.detector = lambda frame: [arm]
    assert empty.kept(empty.run(tmp_path / "empty")) == [] and empty.episodes["begun"] == 0


def test_slivers_of_shifted_edges_do_not_stretch_the_box():
    empty, frame = tray(), tray([(300, 200)])
    empty[20:460, 600:608] = 20  # a slot in the tray wall
    frame[20:460, 603:611] = 20  # the same slot, shifted by 3 px since the empty photo
    assert changed_box(empty, frame, (0, 0, 640, 480), 25) == pytest.approx([300, 200, 360, 260], abs=4)


def test_a_clear_item_is_found_by_its_creases_when_the_colour_hardly_changes():
    empty = tray()
    frame = empty.copy()
    for y in range(200, 360, 12):  # creases and highlights of a clear bottle: thin, faint overall
        frame[y:y + 3, 240:340] = 150
    assert changed_box(empty, frame, (0, 0, 640, 480), 90) == pytest.approx([240, 200, 340, 351], abs=20)  # padded a little: no sharp outline


def test_held_out_items_and_a_wrong_class_are_refused(tmp_path):
    from item_registry import Item, Registry

    reg = Registry({"m01": Item("m01", "metal", "hell-classic"),
                    "m-peach": Item("m-peach", "metal", "redbull-peach", "test", names=["redbull-peach"])})
    world = World([("READY", "metal", (300, 200)), ("READY", "plastic", None), ("READY", "stop", None)])
    world.commands.item = "Redbull Peach 2"
    store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
    world.status = Status()
    session = PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES,
                          CONFIG, RECORDING, Hooks(world.log), world.commands, world.status, clock=world.clock,
                          should_stop=lambda: world.clock.t > 5, registry=reg)
    session.run()
    assert world.episodes["begun"] == 0 and world.kept(store) == []
    assert "TEST object" in " ".join(str(d) for e, d in world.events if e == "warning")
    world.commands.item = "m01"
    assert "a metal object" in session.refuse("plastic") and session.refuse("metal") is None
    assert session.refuse("other")  # a can is not saved as class other


def test_the_panel_shows_progress_and_the_least_recorded_item(tmp_path):
    from item_registry import Item, Registry

    reg = Registry({"m01": Item("m01", "metal", "hell-classic", brand="Hell"), "m02": Item("m02", "metal", "x")})
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    world.commands.item = "m01"
    store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
    world.status = Status()
    PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES, CONFIG, RECORDING,
                Hooks(world.log), world.commands, world.status, clock=world.clock,
                should_stop=lambda: world.stop, registry=reg).run()
    s = world.status
    assert s.item_counts == {"m01": 1} and s.suggest["metal"].startswith("m02")
    assert s.target_phase == "pilot" and s.targets["pilot"]["metal"] == 23 and s.targets["pilot"]["other"] == 15


def test_the_recording_rate_is_published_for_the_panel(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    world.run(tmp_path)
    assert world.status.rec_fps == pytest.approx(30, abs=3)  # the fake clock ticks at 30 fps


class Stiff(World):
    """A leader whose gripper cannot be driven (a 12 V servo on 5 V): it stays where the person left it."""

    def __init__(self, *a, trigger=0, stop_after=None, **k):
        super().__init__(*a, **k)
        self.leader = {**self.leader, GRIPPER: trigger}
        self.stop_after = stop_after

    def command(self, degrees):
        super().command({**degrees, GRIPPER: self.leader[GRIPPER]})

    def run(self, tmp_path, recording=RECORDING):  # the script must not drive it: the follower follows the trigger instead
        return super().run(tmp_path, {**recording, "start": {**recording["start"], "drive_leader_gripper": False}})

    def read(self):
        if self.stop_after and self.phase == "ARMED" and self.clock.t - self.phase_since > self.stop_after:
            self.stop = True
        return super().read()


def test_the_followers_gripper_opens_by_itself_to_the_hover_opening_then_follows_the_trigger(tmp_path):
    world = Stiff([("READY", "metal", (300, 200))], trigger=10, stop_after=4)
    seen = []
    send = world.send
    world.send = lambda action: (seen.append((world.phase, action[GRIPPER])), send(action))[1]
    world.run(tmp_path)
    opening = RECORDING["start"].get("hover_gripper", 60)
    armed = [g for phase, g in seen if phase == "ARMED"]
    assert armed[0] == opening  # the follower opened to the hover opening on its own
    assert armed[-1] == 10  # then it followed the trigger
    assert max(abs(b - a) for a, b in zip(armed, armed[1:])) <= 4  # a few units a frame


def test_pushing_the_leader_starts_the_episode_wherever_the_trigger_is(tmp_path):
    world = Stiff([("READY", "metal", (300, 200)), ("READY", "stop", None)], trigger=0, dino="metal")
    store = world.run(tmp_path)
    [record] = world.kept(store)
    assert record["ended"] == "lifted" and world.status.warning == ""


def test_the_script_can_still_drive_a_leader_whose_gripper_works(tmp_path):
    recording = {**RECORDING, "start": {**RECORDING["start"], "drive_leader_gripper": True}}
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    store = world.run(tmp_path, recording)
    assert world.kept(store)[0]["ended"] == "lifted"


def test_a_record_needs_an_object_chosen_in_the_library(tmp_path):
    world = World([("READY", "metal", (300, 200))])
    world.commands.item = "something typed"
    world.estop_at, world.stop = None, False
    store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
    world.status = Status()
    PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES, CONFIG,
                RECORDING, Hooks(world.log), world.commands, world.status, clock=world.clock,
                should_stop=lambda: world.clock.t > 5, registry=world.registry).run()
    assert world.episodes["begun"] == 0 and world.kept(store) == []
    assert "Choose the item in the library" in world.status.warning
    optional = {**RECORDING, "items": {**RECORDING["items"], "required": False}}
    session = PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES,
                          CONFIG, optional, Hooks(world.log), world.commands, world.status, clock=world.clock,
                          registry=world.registry)
    assert session.refuse("metal") is None


def test_add_new_object_photographs_the_tray_and_chooses_the_new_object(tmp_path):
    import yaml as _yaml
    from item_registry import Registry

    world = World([("READY", "add_object", (300, 200)), ("READY", "metal", None), ("READY", "stop", None)],
                  dino="metal")
    world.registry = Registry(root=tmp_path / "objects")
    world.commands.new_object = ("metal can", "Hell Cola")
    store = world.run(tmp_path)
    folder = tmp_path / "objects" / "train" / "m-hell-cola"
    assert (folder / "thumb.jpg").exists() and (folder / "photo.jpg").exists() and (folder / "tray.jpg").exists()
    saved = _yaml.safe_load((folder / "item.yaml").read_text())
    assert saved["class"] == "metal" and saved["kind"] == "can" and saved["name"] == "Hell Cola"
    assert saved["recorded"] == 1 and saved["source"]["photo"] == "recorder"
    [record] = world.kept(store)
    assert record["item_id"] == "m-hell-cola" and record["kind"] == "episode"
    assert Registry.load(tmp_path / "objects").items["m-hell-cola"].recorded == 1


def test_add_new_object_with_an_empty_tray_adds_nothing(tmp_path):
    from item_registry import Registry

    world = World([("READY", "add_object", None), ("READY", "stop", None)])
    world.registry = Registry(root=tmp_path / "objects")
    world.run(tmp_path)
    assert not (tmp_path / "objects" / "train").exists() and "nothing on the tray" in world.status.warning


def test_a_discarded_record_leaves_no_library_picture(tmp_path):
    from item_registry import Registry

    world = World([("READY", "add_object", (300, 200)), ("READY", "metal", None), ("READY", "discard", None),
                   ("READY", "stop", None)])
    world.registry = Registry(root=tmp_path / "objects")
    world.commands.new_object = ("metal can", "Cola")
    world.run(tmp_path)
    folder = tmp_path / "objects" / "train" / "m-cola"
    assert (folder / "thumb.jpg").exists() and not (folder / "tray.jpg").exists()


def test_an_item_in_the_empty_tray_photo_blocks_recording_until_it_is_retaken(tmp_path):
    def session(world):
        store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: np.save(path.open("wb"), rgb),
                          lambda path: np.load(path.open("rb")))
        world.status = Status()
        PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES, CONFIG,
                    RECORDING, Hooks(world.log), world.commands, world.status, clock=world.clock,
                    should_stop=lambda: world.stop or world.clock.t > 200, registry=world.registry).run()
        return store

    session(World([("READY", "stop", None)]))  # a first session: its empty photo is the one to compare with

    left_there = World([("READY", "metal", None), ("READY", "stop", None)])
    left_there.items.append((300, 200))
    left_there.drop = lambda: None  # it did not fall through the doors
    store = session(left_there)
    assert left_there.episodes["begun"] == 0 and "Retake empty tray" in left_there.status.warning
    assert len(list((store.yolo / "images").glob("empty_*"))) == 1  # not kept as a negative frame

    retaken = World([("READY", "empty", None), ("READY", "metal", (300, 200)), ("READY", "stop", None)])
    retaken.items.append((100, 300))
    retaken.drop = lambda: None
    log = retaken.log

    def take_out_first(event, **data):  # the person empties the tray before pressing Retake
        if event == "phase" and data["phase"] == "READY" and retaken.presses[0][1] == "empty":
            retaken.items.clear()
        log(event, **data)

    retaken.log = take_out_first
    session(retaken)
    assert retaken.episodes["begun"] == 1


def test_an_episode_counts_as_soon_as_it_ends_and_a_discard_takes_it_back(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "discard", None), ("READY", "stop", None)],
                  dino="metal")
    seen, original = {}, world.log

    def log(event, **data):
        original(event, **data)
        if event == "phase" and data["phase"] in ("PLACE", "STOPPING"):  # right after the episode; after discard
            seen[data["phase"]] = (dict(world.status.item_counts), world.status.counts["metal"], world.status.session)
    world.log = log
    world.run(tmp_path)
    assert seen["PLACE"] == ({"m01": 1}, 1, 1)  # counted before the next item starts
    assert seen["STOPPING"] == ({}, 0, 0)


def test_scripted_moves_are_fast_and_the_episode_keeps_the_demonstration_limits(tmp_path):
    class Limited(World):
        def limits(self, name):
            self.events.append(("limits", {"name": name}))

    world = Limited([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    world.run(tmp_path)
    steps = [d["phase"] if e == "phase" else d["name"] for e, d in world.events if e in ("phase", "limits")]
    current, during = None, {}
    for step in steps:
        if step in ("move", "demo"):
            current = step
        else:
            during.setdefault(step, set()).add(current)
    assert during["RECORDING"] == {"demo"}  # the episode: as the pipeline runs the pick model
    after = steps[steps.index("PLACE"):]
    assert next(s for s in after if s in ("move", "demo")) == "move"  # the moves after it: fast again


def test_the_recorder_and_the_pipeline_start_the_gripper_the_same_way():
    """The demos must start as the pick model is started in the pipeline (2026-12-01: 30 vs about closed was a
    13 deg shoulder lift error offline), and the leader holds that gripper for it."""
    assert RECORDING["start"]["drive_leader_gripper"] is True
    assert RECORDING["start"]["hover_gripper"] == CONFIG["grasp"]["policy_start_gripper"]


def test_the_episode_keeps_the_raw_box_and_the_first_frame_is_the_object_at_its_position(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    store = world.run(tmp_path)
    [record] = world.kept(store)
    box = world.begun_with["box"]
    assert record["position"] == "s01" and record["item_box_from"] == "yolo" and list(box) == [300, 200, 360, 260]
    assert list(world.begun_with["drop_center"]) == CONFIG["trigger"]["drop_center"]
    assert store.has_start("m01", "s01") and not store.has_start("m01", "s02")
    assert world.status.episodes_kept == 1 and world.status.pictures_version >= 1


def test_discarding_an_episode_brings_back_the_picture_it_replaced(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "discard", None), ("READY", "stop", None)], dino="metal")
    store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
    store._save_pair(store.starts, "m01", "s01", {"front": b"", "wrist": b""})
    old = store.picture_path(store.starts, "m01", "s01", "front")
    old.write_bytes(b"first episode")
    world.status = Status()
    PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES, CONFIG, RECORDING,
                Hooks(world.log), world.commands, world.status, clock=world.clock,
                should_stop=lambda: world.stop or world.clock.t > 60, registry=world.registry).run()
    assert world.episodes["cancelled"] == 1 and old.read_bytes() == b"first episode"
    assert not list(old.parent.glob("*.prev.jpg"))


def test_an_episode_needs_a_start_position(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    world.commands.position = ""
    store = world.run(tmp_path)
    assert world.episodes["begun"] == 0 and world.kept(store) == []
    assert "start position" in " ".join(str(d) for e, d in world.events if e == "warning")


def test_a_test_object_gets_pictures_at_home_and_no_episode(tmp_path):
    from item_registry import Item, Registry

    world = World([])
    world.registry = Registry({"m-t": Item("m-t", "metal", "t", "test")})
    world.commands.item, world.commands.position = "m-t", "l03"
    world.commands.put("test_image")
    world.commands.put("metal")  # an episode: refused
    store = world.run(tmp_path)
    assert world.episodes["begun"] == 0 and world.kept(store) == [] and world.drops == 1  # nothing but the setup drop
    assert store.has_test_image("m-t", "l03") and not store.has_start("m-t", "l03")
    [line] = [json.loads(ln) for ln in (store.test_images / "manifest.jsonl").read_text().splitlines()]
    assert line["item_id"] == "m-t" and line["position"] == "l03" and line["at"] == "home"
    assert world.follower == POSES["home"]
    assert "TEST object" in " ".join(str(d) for e, d in world.events if e == "warning")  # the episode button


def test_images_are_only_for_test_objects_and_need_a_position(tmp_path):
    world = World([("READY", "test_image", None), ("READY", "stop", None)])
    world.commands.item = "m01"  # a training object
    store = world.run(tmp_path)
    assert not store.test_images.exists() or not list(store.test_images.rglob("*.jpg"))
    assert "test objects" in " ".join(str(d) for e, d in world.events if e == "warning")


def test_a_new_object_can_be_marked_as_test_and_then_gets_pictures_only(tmp_path):
    from item_registry import Registry

    world = World([("READY", "add_object", (300, 200)), ("READY", "test_image", None)], dino="metal")
    world.registry = Registry(root=tmp_path / "objects")
    world.commands.new_object = ("metal can", "Peach", "test")
    world.commands.position = "s02"
    store = world.run(tmp_path)
    folder = tmp_path / "objects" / "test" / "m-peach"
    assert (folder / "item.yaml").exists() and not (tmp_path / "objects" / "train").exists()
    assert Registry.load(tmp_path / "objects").items["m-peach"].split == "test"
    assert world.commands.item == "m-peach" and store.has_test_image("m-peach", "s02")
    assert world.episodes["begun"] == 0


class LaggingGripper(World):
    """A leader whose gripper follows its goal slowly (undervolted), or not at all (stuck)."""

    def __init__(self, *a, step=2.0, stuck_at=None, **k):
        super().__init__(*a, **k)
        self.step, self.stuck_at, self.grippers_at_home = step, stuck_at, None

    def command(self, degrees):
        now = self.leader[GRIPPER]
        moved = now + max(-self.step, min(self.step, degrees[GRIPPER] - now))
        super().command({**degrees, GRIPPER: self.stuck_at if self.stuck_at is not None else moved})

    def log(self, event, **data):
        if event == "phase" and data["phase"] == "HOME" and self.grippers_at_home is None:
            self.grippers_at_home = (self.follower[GRIPPER], self.leader[GRIPPER])
        super().log(event, **data)


def test_after_the_release_both_grippers_are_shut_before_the_arm_goes_home(tmp_path):
    world = LaggingGripper([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal")
    world.run(tmp_path)
    follower, leader = world.grippers_at_home
    closed, tolerance = POSES["home"][GRIPPER], RECORDING["release"]["closed_tolerance"]
    assert follower <= closed + tolerance and leader <= max(closed, 3) + tolerance
    assert not any(event == "gripper_not_closed" for event, _ in world.events)


def test_a_gripper_that_never_shuts_is_logged_and_the_arm_still_goes_home(tmp_path):
    world = LaggingGripper([("READY", "metal", (300, 200)), ("READY", "stop", None)], dino="metal", stuck_at=40)
    world.run(tmp_path)
    assert any(event == "gripper_not_closed" for event, _ in world.events)
    assert world.follower == POSES["home"]


class FakePublisher:
    def __init__(self, world, busy=False):
        self.world, self.busy, self.saved_at_publish = world, busy, None

    def publish(self):
        self.saved_at_publish = self.world.episodes["saved"]
        self.world.stop = True
        return True


def run_with(world, tmp_path, publisher):
    store = PickStore(tmp_path, RECORDING["outputs"], lambda path, rgb: Path(path).write_bytes(b"jpg"))
    world.status = Status()
    PickSession(world, world, world.detector, world.embed, world.decide, world, world, store, POSES, CONFIG,
                RECORDING, Hooks(world.log), world.commands, world.status, clock=world.clock,
                should_stop=lambda: world.stop or world.clock.t > 60, registry=world.registry,
                publisher=publisher).run()
    return store


def test_publish_keeps_the_last_episode_first(tmp_path):
    world = World([("READY", "metal", (300, 200)), ("READY", "publish", None)], dino="metal")
    publisher = FakePublisher(world)
    run_with(world, tmp_path, publisher)
    assert publisher.saved_at_publish == 1  # the pending episode was saved before the upload started


def test_nothing_is_recorded_while_publishing(tmp_path):
    world = World([("READY", "metal", (300, 200))])
    publisher = FakePublisher(world, busy=True)
    run_with(world, tmp_path, publisher)
    assert world.episodes["begun"] == 0 and "Publishing" in world.status.warning


class PressLater(World):
    """Presses Metal a second after READY, with the item lying still on the tray all that time."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.pressed, self.times = False, {}

    def observe(self):
        if self.phase == "READY" and not self.pressed and self.clock.t - self.phase_since > 1:
            self.pressed = True
            self.commands.item = CHOICE["metal"]
            self.commands.put("metal")
        return super().observe()

    def log(self, event, **data):
        if event == "phase":
            self.times.setdefault(data["phase"], self.clock.t)
            if data["phase"] == "READY" and not self.items:
                self.items.append((300, 200))  # put down as READY starts, after the empty-tray photo
            if data["phase"] == "HOVER":
                self.stop = True
        super().log(event, **data)


def test_a_tray_that_was_still_before_the_press_is_classified_without_waiting(tmp_path):
    world = PressLater([])
    world.run(tmp_path)
    took = world.times["HOVER"] - world.times["CLASSIFY"]
    assert took < CONFIG["trigger"]["settle_s"]  # only the classify frames, no settle wait
