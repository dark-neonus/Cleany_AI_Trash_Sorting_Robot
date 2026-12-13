"""Pick recording session: the states behind scripts/dataset/record_pick.py (docs/pick-dataset.md).

    SETUP      doors open and close (the tray is empty), both arms home, empty-tray photo
    READY      wait for Metal / Plastic / Pick other / Save other; Discard drops the last
               record; the previous record is kept (episode saved) when the next one starts or the
               session stops. The item must be chosen in the object library first, and its start position
               in the drawing (config/start_positions.yaml): the item stands there. A test object
               (held out) or one of another class is refused for an episode; a test object gets
               Record image instead: both cameras' picture at home, at the chosen position, saved
               for the evaluation (no arm movement, no episode). Add new object: the object on the
               tray becomes a new library entry (photo, class, name, train or test). Publish
               keeps the last record and uploads what is new (publish.py); nothing is recorded until it is done
    CLASSIFY   settle (the tray watched since READY: still for settle_s before the press, no wait); the item's box is what differs from the empty tray (YOLO only cross-checks).
               Saves a labelled YOLO frame (class from the button) and a gallery crop
    DROP       Save other: no episode, the doors drop it into the mixed bin, then READY
               (Pick other: an object that is neither metal nor plastic gets a pick episode too;
               both are class `other`)
    HOVER      both arms to the hover pose, gripper open, as the pipeline starts its grasp
    ARMED      the leader holds hover until pushed push_deg (or Space): its torque goes off and
    RECORDING  the follower follows it; every frame goes to the dataset. Ends when the box
               pipeline's grasp check holds (fingers blocked and arm lifted), on End, or timeout
    PLACE      the leader is driven again; transit (above the tray: the item is let go there and
               falls back onto the tray) or its bin, gripper fully open; then the gripper closes and the
               arm waits there until both grippers are shut (release.close_before_home): a leader gripper
               lagging on its 5 V supply is not dragged home half open
    HOME       both arms home, then READY

The leader is moved by script (mirroring every follower command) from SETUP to home, and from
HOVER to home again, except during RECORDING; it rests limp at home while READY. The red emergency stop releases the follower (arm_estop.py) and the leader;
an episode being recorded is discarded. Like box_states.py this module only talks to the
hardware through the objects it is given, so tests/test_pick_session.py runs it with fakes.
"""

from __future__ import annotations

import json
import queue
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
from box_logic import (
    GRIPPER,
    JOINT_KEYS,
    GraspCheck,
    SettleGate,
    changed_box,
    crop_box,
    group_detections,
    hold_command,
    iou,
    trajectory,
)
from box_states import BoxPipeline, Paused, Stop
from item_registry import TYPES, Registry, RegistryError, read_records, slug

MATERIALS = ("metal", "plastic", "other")
YOLO_CLASSES = {"metal": 0, "plastic": 1, "other": 2}
# READY's buttons: command -> (material, with a pick episode). "other" only saves the picture and drops it
ACTIONS = {"metal": ("metal", True), "plastic": ("plastic", True), "pick_other": ("other", True),
           "other": ("other", False)}


# --- files: YOLO frames, gallery crops, records ------------------------------------------------

def safe_name(text: str) -> str:
    """Item names become file name prefixes: letters, digits and '-' only (no '_': build_gallery
    groups crops by the part before the last '_')."""
    return slug(text)


@dataclass
class Record:
    material: str
    item: str
    stamp: str
    files: list[Path] = field(default_factory=list)
    data: dict = field(default_factory=dict)
    picture: np.ndarray | None = None  # the item's crop: its library picture once a record is kept
    starts: dict | None = None  # the episode's first frame, {"front": rgb, "wrist": rgb}: written when it ends
    start_paths: list[Path] = field(default_factory=list)  # where it was written (Discard takes it away again)


class PickStore:
    """Everything a session writes besides the LeRobot dataset."""

    def __init__(self, project_root: Path, outputs: dict, save_image, load_image=None):
        """save_image(path, rgb): writes a JPEG; load_image(path) -> rgb reads one (cv2 in the runner;
        without it the empty-tray photo is not checked against the previous one)."""
        self.yolo = project_root / outputs["yolo_frames"]
        self.crops = project_root / outputs["crops"]
        self.records = project_root / outputs["records"]
        self.starts = project_root / outputs["starts"]  # <object>/<position>_front.jpg, _wrist.jpg: first frame of kept episodes
        self.test_images = project_root / outputs["test_images"]  # same for test objects, taken at home
        self.save_image, self.load_image = save_image, load_image
        self.session = self._stamp()  # every record of this session carries it (contact sheets)
        for sub in ("images", "labels"):
            (self.yolo / sub).mkdir(parents=True, exist_ok=True)
        (self.yolo / "classes.txt").write_text("\n".join(YOLO_CLASSES) + "\n")
        self.records.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _stamp() -> str:
        return datetime.now().strftime("%Y%m%dT%H%M%S%f")[:-3]

    def _yolo_frame(self, stem: str, frame: np.ndarray, boxes: list[tuple[str, list[float]]], meta: dict) -> list[Path]:
        h, w = 480, 640  # boxes are in 640x480 coordinates whatever the frame size
        image, label = self.yolo / "images" / f"{stem}.jpg", self.yolo / "labels" / f"{stem}.txt"
        self.save_image(image, frame)
        lines = [f"{YOLO_CLASSES[c]} {(b[0] + b[2]) / 2 / w:.6f} {(b[1] + b[3]) / 2 / h:.6f} "
                 f"{(b[2] - b[0]) / w:.6f} {(b[3] - b[1]) / h:.6f}" for c, b in boxes]
        label.write_text("".join(f"{line}\n" for line in lines))
        with (self.yolo / "frames.jsonl").open("a") as f:
            f.write(json.dumps({"image": image.name, **meta}) + "\n")
        return [image, label]

    def empty_tray(self, frame: np.ndarray):
        """A negative YOLO frame (no items), kept at once."""
        stamp = self._stamp()
        self._yolo_frame(f"empty_{stamp}", frame, [], {"material": None, "kind": "empty_tray"})

    def last_empty(self) -> np.ndarray | None:
        """The newest empty-tray photo kept so far (an earlier session's, or a retake)."""
        photos = sorted((self.yolo / "images").glob("empty_*.jpg"))
        return self.load_image(photos[-1]) if photos and self.load_image is not None else None

    def classification(self, material: str, item: str, frame: np.ndarray, label_box, crop, meta: dict) -> Record:
        stamp = self._stamp()
        rec = Record(material, safe_name(item), stamp, data=dict(meta))
        boxes = [(material, label_box)] if label_box is not None else []
        rec.files += self._yolo_frame(f"pick_{stamp}", frame, boxes, {"material": material, "item": rec.item, **meta})
        if crop is not None:
            path = self.crops / material / f"{rec.item}_{stamp}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            self.save_image(path, crop)
            rec.files.append(path)
        return rec

    @staticmethod
    def picture_path(root: Path, object_id: str, position: str, camera: str) -> Path:
        return root / object_id / f"{position}_{camera}.jpg"

    def has_start(self, object_id: str, position: str) -> bool:
        """Has this training object a kept episode's first frame at this position?"""
        return all(self.picture_path(self.starts, object_id, position, c).exists() for c in ("front", "wrist"))

    def has_test_image(self, object_id: str, position: str) -> bool:
        return all(self.picture_path(self.test_images, object_id, position, c).exists() for c in ("front", "wrist"))

    def _save_pair(self, root: Path, object_id: str, position: str, frames: dict):
        for camera in ("front", "wrist"):
            path = self.picture_path(root, object_id, position, camera)
            path.parent.mkdir(parents=True, exist_ok=True)
            self.save_image(path, frames[camera])

    def save_test_image(self, object_id: str, position: str, frames: dict, note: dict | None = None) -> bool:
        """A test object's pictures at this position (replacing earlier ones), a line in manifest.jsonl.
        Returns True when it replaced pictures."""
        again = self.has_test_image(object_id, position)
        self._save_pair(self.test_images, object_id, position, frames)
        line = {"time": self._stamp(), "session": self.session, "item_id": object_id, "position": position,
                "at": "home", **(note or {})}
        with (self.test_images / "manifest.jsonl").open("a") as f:
            f.write(json.dumps(line) + "\n")
        return again

    def commit(self, rec: Record, **extra):
        line = {"time": rec.stamp, "session": self.session, "material": rec.material, "item": rec.item,
                **rec.data, **extra}
        with self.records.open("a") as f:
            f.write(json.dumps(line) + "\n")
        for path in rec.start_paths:  # kept: the picture it replaced is not needed any more
            path.with_suffix(".prev.jpg").unlink(missing_ok=True)

    def write_starts(self, rec: Record) -> bool:
        """The episode's first frame as its object's picture at its start position (the one it replaces is kept
        until the record is committed, so a discard brings it back). False when it has no object or position."""
        object_id, position = rec.data.get("item_id"), rec.data.get("position")
        if rec.starts is None or not object_id or not position:
            return False
        for camera in ("front", "wrist"):
            path = self.picture_path(self.starts, object_id, position, camera)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                path.replace(path.with_suffix(".prev.jpg"))
            self.save_image(path, rec.starts[camera])
            rec.start_paths.append(path)
        return True

    def discard(self, rec: Record):
        for path in rec.files:
            path.unlink(missing_ok=True)
        for path in rec.start_paths:
            path.unlink(missing_ok=True)
            previous = path.with_suffix(".prev.jpg")
            if previous.exists():
                previous.replace(path)
        rec.start_paths = []
        frames = self.yolo / "frames.jsonl"  # drop its line from the YOLO frame index
        if frames.exists():
            kept = [ln for ln in frames.read_text().splitlines() if f"pick_{rec.stamp}." not in ln]
            frames.write_text("".join(f"{ln}\n" for ln in kept))

    def read(self) -> list[dict]:
        return read_records(self.records)

    def counts(self, extra: list[dict] = ()) -> dict[str, int]:
        """Episodes per material, and under "saved" the pictures saved without one (extra: not yet written)."""
        counts = dict.fromkeys((*MATERIALS, "saved"), 0)
        for record in [*self.read(), *extra]:
            counts[record["material"] if record.get("kind") == "episode" else "saved"] += 1
        return counts


# --- status shown by the panel -------------------------------------------------------------------

@dataclass
class Status:
    phase: str = "CONNECTING"
    message: str = "Connecting to the arms, cameras and doors"
    warning: str = ""
    material: str | None = None
    counts: dict = field(default_factory=lambda: dict.fromkeys((*MATERIALS, "saved"), 0))
    session: int = 0  # records kept in this session
    targets: dict = field(default_factory=dict)  # phase -> {class: episodes} (docs/collection-plan.md)
    target_phase: str = ""
    item_counts: dict = field(default_factory=dict)  # item id -> kept episodes
    suggest: dict = field(default_factory=dict)  # class -> 'm03 Hell classic (1)', least recorded
    pending: str = ""  # what Discard would drop
    elapsed: float = 0.0
    timeout: float | None = None
    rec_fps: float = 0.0  # frames per second the dataset is really recorded at (RECORDING)
    last: str = ""
    frame: np.ndarray | None = None  # front camera
    wrist: np.ndarray | None = None  # wrist camera
    target_box: list | None = None
    change_box: list | None = None
    yolo_boxes: list = field(default_factory=list)
    library_version: int = 0  # bumped when an object is added to the library: the panel redraws it
    pictures_version: int = 0  # bumped when start frames or test images are written: the panel shows them again
    episodes_kept: int = 0  # bumped when an episode ends and is kept (the slideshow goes on to the next position)
    test_images_taken: int = 0  # bumped when a test object's picture is saved (the same)


class Commands:
    """Button and key presses from the panel, consumed by the session in its own thread."""

    def __init__(self):
        self.queue: queue.Queue[str] = queue.Queue()
        self.item = ""  # id of the library object chosen in the panel
        self.position = ""  # id of the start position chosen in the panel (config/start_positions.yaml)
        self.new_object = ("metal can", "", "train")  # Add new object: (type, one of item_registry.TYPES; name; split)

    def put(self, command: str):
        self.queue.put(command)

    def get(self) -> str | None:
        try:
            return self.queue.get_nowait()
        except queue.Empty:
            return None

    def clear(self):
        while self.get() is not None:
            pass


# --- the session -----------------------------------------------------------------------------------

class PickSession(BoxPipeline):
    """BoxPipeline's moves, perception helpers and emergency-stop handling, plus the leader arm.

    arm: observe() -> obs (degrees + 'front', 'wrist'), send(action), extras() -> register values.
    leader: read() -> degrees, command(degrees), set_torque(on).
    embed(crops) -> (n, d) unit vectors; decide(vector) -> dino_classifier.Decision or None.
    recorder: begin(task, item), add(obs, action, extras), cancel(), save() -> episode index.
    """

    def __init__(self, arm, leader, detector, embed, decide, door, recorder, store: PickStore, poses: dict,
                 config: dict, recording: dict, hooks, commands: Commands, status: Status, clock=None,
                 should_stop=lambda: False, paused=lambda: False, registry: Registry | None = None,
                 publisher=None):
        super().__init__(arm, detector, None, None, door, poses, config, hooks, clock=clock,
                         should_stop=should_stop, paused=paused)
        self.leader, self.embed, self.decide, self.recorder, self.store = leader, embed, decide, recorder, store
        self.rec_cfg, self.commands, self.status = recording, commands, status
        self.mirror = False  # the leader repeats every follower command
        self.material: str | None = None
        self.pick = True  # False: save the picture only, no episode
        self.record: Record | None = None  # classification of the current item
        self.item: dict | None = None  # embedding and box recorded with the episode
        self.pending: tuple[str, Record, dict] | None = None  # last record, kept unless discarded
        self.recording = False
        self.tray_unconfirmed = False  # the empty-tray photo may have an item in it
        self.registry = registry or Registry()
        self.publisher = publisher  # publish.Publisher: the Publish button (None: no button)
        self.ready_gate: SettleGate | None = None  # the tray watched during READY, so CLASSIFY need not wait
        self.require_item = (recording.get("items") or {}).get("required", True)
        self.require_position = (recording.get("positions") or {}).get("required", False)
        self.drop_center = tuple(float(v) for v in config["trigger"]["drop_center"])  # stored with every episode
        targets = recording.get("targets") or {}
        self.status.targets = {k: v for k, v in targets.items() if isinstance(v, dict)}
        self.status.target_phase = targets.get("phase", "")
        self.refresh_items()

    # -- helpers ------------------------------------------------------------------------------------

    def send(self, command: dict):
        super().send(command)
        if self.mirror:
            self.leader.command(self.command)

    def set_phase(self, phase: str, message: str = "", **kw):
        s = self.status
        s.phase, s.message, s.elapsed, s.timeout = phase, message, 0.0, None
        for k, v in kw.items():
            setattr(s, k, v)
        self.log("phase", phase=phase)

    def warn(self, text: str):
        self.status.warning = text
        self.log("warning", text=text)

    def show(self, obs: dict):
        self.status.frame = obs.get("front")
        self.status.wrist = obs.get("wrist")

    def front_frames(self, n=None):
        for obs in super().front_frames(n):
            self.show(obs)
            yield obs

    def align_leader(self):
        """Torque on the leader where it is, then a minimum-jerk move onto the follower's pose, so
        mirroring starts without a jump."""
        self.mirror = False
        self.leader_torque(True)
        start = self.leader.read()
        target = self.joints(self.observe())
        m = self.cfg["motion"]
        # no min_move_s floor: the leader resting at home is a few degrees off, and was given 0.6 s for it
        # (2026-12-13: a third of the time from M/P to hover); the ramps keep the short move smooth
        for step in trajectory(start, target, m["speed_deg_s"], 0.0, m["fps"], m.get("ramp_s")):
            began = self.clock.now()
            self.check()
            self.leader.command(step)
            if self.command is not None:
                super().send(self.command)  # keep the follower where it is
            self.tick(began)
        self.mirror = True

    def pending_records(self) -> list[dict]:
        """The last record as it will be written: it is kept unless discarded, so the panel counts it now
        (before, it was counted only when the next item started)."""
        if self.pending is None:
            return []
        kind, rec, extra = self.pending
        return [{"time": rec.stamp, "material": rec.material, "item": rec.item, **rec.data, **extra, "kind": kind}]

    def set_pending(self, kind: str, rec: Record, extra: dict, label: str):
        self.pending, self.status.pending = (kind, rec, extra), label
        self.status.session += 1
        if kind == "episode":
            if self.store.write_starts(rec):
                self.status.pictures_version += 1
            self.status.episodes_kept += 1  # the slideshow goes on to the next position
        self.refresh_items()

    def refresh_items(self):
        """Counts per class and per item (kept and pending records), and the least-recorded training item
        per class, for the panel."""
        reg, records = self.registry, [*self.store.read(), *self.pending_records()]
        self.status.counts = self.store.counts(self.pending_records())
        counts = reg.item_counts(records)
        self.status.item_counts = dict(counts)
        try:
            reg.write_counts(counts)  # N/target in each object's item.yaml
        except OSError as error:
            self.log("library_error", error=str(error))
        self.status.suggest = {}
        for cls in MATERIALS:
            item = reg.suggest(cls, records)
            if item is not None:
                self.status.suggest[cls] = f"{item.id} {item.label()} ({counts[item.id]})"

    def refuse(self, material: str) -> str | None:
        """Why this item may not be recorded as `material`, or None."""
        name = self.commands.item
        held = self.registry.held_out(name) if name else None
        if held is not None:
            return (f"{held.id} ({held.label()}) is a TEST object: no episodes, only Record image [I] at home. "
                    f"Choose a training object to record an episode")
        item = self.registry.by_name(name) if name else None
        if item is None and self.require_item:
            return ("Choose the item in the library first (click its picture), or put it on the tray and "
                    "Add new object")
        if item is not None and item.cls != material:
            return f"{item.id} is a {item.cls} object in the library, not {material}: check the item or the button"
        if self.require_position and not self.commands.position:
            return "Choose the start position in the drawing first (or start the slideshow), and put the item there"
        return None

    def take_test_image(self, obs: dict):
        """Record image: both cameras' picture of the chosen test object at the chosen position, the arm at home."""
        item = self.registry.by_name(self.commands.item) if self.commands.item else None
        if item is None or item.split != "test":
            self.warn("Record image is for test objects: choose one in the library (TEST). Training objects "
                      "get their picture from their episodes")
            return
        position = self.commands.position
        if not position:
            self.warn("Choose the position in the drawing first, and put the object there")
            return
        if obs.get("front") is None or obs.get("wrist") is None:
            self.warn("No picture from both cameras yet")
            return
        again = self.store.save_test_image(item.id, position, {"front": obs["front"], "wrist": obs["wrist"]})
        self.status.warning = ""
        self.status.pictures_version += 1
        self.status.test_images_taken += 1
        self.status.last = f"{'re-recorded' if again else 'recorded'} {item.id} at {position} (test image)"
        self.log("test_image", item_id=item.id, position=position, again=again)

    def add_object(self):
        """The object on the tray becomes a new training object in the library, chosen at once."""
        kind_name, name, *rest = self.commands.new_object
        split = rest[0] if rest else "train"
        if kind_name not in TYPES:
            self.warn(f"Unknown object type {kind_name!r}")
            return
        cls, kind = TYPES[kind_name]
        t, c = self.cfg["trigger"], self.cfg["classifier"]
        last = list(self.front_frames(3))[-1]["front"]
        box = changed_box(self.trigger.reference, last, self.region, t["item_diff"])
        if box is None:
            self.warn("Add new object: nothing on the tray. Put the object in the box, hands out, then Add again")
            return
        self.status.change_box = box
        crop = crop_box(last, box, c.get("crop_pad", 0.15))
        try:  # the front camera is mounted upside down: the library pictures are turned upright
            item = self.registry.add_object(cls, kind, name, np.ascontiguousarray(np.rot90(crop, 2)),
                                            self.store.save_image, np.ascontiguousarray(np.rot90(last, 2)),
                                            {"photo": "recorder", "session": self.store.session,
                                             "box": [round(float(v), 1) for v in box]},
                                            taken={r.get("item_id") for r in self.store.read()}, split=split)
        except (RegistryError, OSError) as error:
            self.warn(f"Add new object failed: {error}")
            return
        self.commands.item = item.id
        self.status.library_version += 1
        self.status.warning = ""
        self.status.last = (f"added {item.id} ({kind_name}, {split.upper()}) to the library: it is the chosen item now"
                            + (": test objects get pictures only" if split == "test" else ""))
        self.refresh_items()
        self.log("object_added", id=item.id, cls=cls, kind=kind, name=item.name, box=box, split=split)

    def leader_torque(self, on: bool):
        """Torque on or off for the leader; servo error flags it reports (overload) are shown, not fatal."""
        seen, noted = len(getattr(self.leader, "warnings", ())), len(getattr(self.leader, "notes", ()))
        self.leader.set_torque(on)
        for text in getattr(self.leader, "warnings", ())[seen:]:
            self.warn(text)
        for text in getattr(self.leader, "notes", ())[noted:]:
            self.log("leader_note", text=text)  # expected (a hand on the trigger): in the log only

    def commit_pending(self):
        if self.pending is None:
            return
        kind, rec, extra = self.pending
        if kind == "episode":
            extra = {**extra, "episode": self.recorder.save()}
        self.store.commit(rec, kind=kind, **extra)
        item = self.registry.items.get(rec.data.get("item_id"))
        if item is not None:
            self.tray_picture(item, rec.picture)
        self.pending, self.status.pending = None, ""
        self.refresh_items()  # counted since it ended: the totals stay as they are
        self.log("kept", kind=kind, material=rec.material, **extra)

    def discard_pending(self):
        if self.pending is None:
            return
        kind, rec, _ = self.pending
        if kind == "episode":
            self.recorder.cancel()
        self.store.discard(rec)
        self.pending, self.status.pending = None, ""
        self.status.pictures_version += 1
        self.status.session -= 1
        self.refresh_items()
        self.status.last = f"discarded the last {kind if kind == 'episode' else 'other item'}"
        self.log("discarded", kind=kind, material=rec.material)

    # -- states -------------------------------------------------------------------------------------

    def start(self):
        self.set_phase("SETUP", "Arms home, doors open and close, then a photo of the empty tray")
        self.align_leader()
        self.move_to(self.poses["home"], "yolo")
        if self.door is not None:
            self.door.drop()  # whatever is on the tray falls into the mixed bin
        self.empty_photo(check=True)
        return "READY"

    def empty_photo(self, check: bool):
        """The reference every item is compared with. An item lying there when it is taken is never
        seen, so at start (check) it is compared with the previous empty photo: if they differ, nothing
        is recorded until Retake empty tray says the tray is empty (the light or the setup may have
        changed instead: then Retake too)."""
        frame = list(self.front_frames(5))[-1]["front"]
        self.trigger.set_reference(frame)
        previous = self.store.last_empty() if check else None
        t = self.cfg["trigger"]
        box = None if previous is None else changed_box(previous, frame, self.region, t["item_diff"])
        self.tray_unconfirmed = box is not None
        if self.tray_unconfirmed:
            self.status.change_box = box
            self.warn("The tray does not look empty (green box: what differs from the last empty photo). Take "
                      "everything out, then press Retake empty tray [E]")
        else:
            self.store.empty_tray(frame)
            self.status.warning = ""
        self.log("ready", reference="taken", unconfirmed=box)

    def ready(self):
        self.set_phase("READY", "Put an item at its start position, choose it in the library and the position in the "
                                "drawing, then Metal, Plastic, Pick other or Save other (test object: Record image)", target_box=None, yolo_boxes=[],
                       **({} if self.tray_unconfirmed else {"change_box": None}))
        if self.mirror:  # the leader rests at home: no torque while waiting
            self.mirror = False
            self.leader_torque(False)
        t = self.cfg["trigger"]
        self.ready_gate = SettleGate(self.region, t["pixel_diff"], t["still_fraction"], t["settle_s"])
        for obs in self.front_frames():
            self.ready_gate.update(self.clock.now(), obs["front"])
            command = self.commands.get()
            if self.publisher is not None and self.publisher.busy and command not in (None, "publish"):
                self.warn("Publishing: wait until the upload is done")
                continue
            if command == "publish":
                self.publish()
            elif command == "discard":
                self.discard_pending()
            elif command == "test_image":
                self.take_test_image(obs)
            elif command == "empty":
                self.empty_photo(check=False)
                self.status.last = "empty-tray photo taken"
                return "READY"
            elif self.tray_unconfirmed and (command in ACTIONS or command == "add_object"):
                self.warn("First empty the tray and press Retake empty tray [E]")
            elif command == "add_object":
                self.add_object()
                return "READY"  # READY again: its message, and the leader stays limp
            elif command in ACTIONS:
                material, pick = ACTIONS[command]
                reason = self.refuse(material)
                if reason is not None:
                    self.warn(reason)
                    continue
                self.commit_pending()
                self.material, self.pick = material, pick
                self.status.warning, self.status.material = "", material
                return "CLASSIFY"

    def publish(self):
        """Publish: keep the last record (the dataset is finalized after it), then upload in the background."""
        if self.publisher is None:
            self.warn("No publisher in this session")
            return
        self.commit_pending()
        if self.publisher.publish():
            self.status.last = "publishing: new and changed files only"
            self.log("publish")

    def classify_item(self):
        t, c = self.cfg["trigger"], self.cfg["classifier"]
        self.set_phase("CLASSIFY", f"Looking at the {self.material} item: keep hands off the tray")
        # the tray has been watched since READY: still for settle_s before the press, it is classified at once
        gate = self.ready_gate or SettleGate(self.region, t["pixel_diff"], t["still_fraction"], t["settle_s"])
        self.ready_gate = None
        started = self.clock.now()
        for obs in self.front_frames():
            if gate.update(self.clock.now(), obs["front"]):
                break
            if self.clock.now() - started > t["settle_timeout_s"]:
                self.warn(f"The tray did not settle in {t['settle_timeout_s']} s: try again")
                return "READY"

        frames, seen = [], []
        for obs in self.front_frames(t["classify_frames"]):
            seen.append(self.detector(obs["front"]))
            frames.append(obs["front"])
        last = frames[-1]
        # The item is what differs from the empty tray. YOLO is only a cross-check: it takes the arm,
        # which hangs into the view, for an item, so its boxes that are not on the change are dropped
        change = changed_box(self.trigger.reference, last, self.region, t["item_diff"])
        if change is None:
            self.status.change_box, self.status.yolo_boxes = None, []
            self.warn("Nothing on the tray (no change from the empty tray). If the item was already there when "
                      "that photo was taken: take it out and press Retake empty tray [E]")
            return "READY"
        yolo = [it.box for it in group_detections(seen) if iou(change, it.box) > 0.3]
        self.status.change_box, self.status.yolo_boxes = change, yolo

        notes = []
        crops = [crop_box(f, change, c.get("crop_pad", 0.15)) for f in frames]
        crops = [cr for cr in crops if cr is not None]
        vectors = self.embed(crops) if crops else []
        embedding = vectors.mean(axis=0) if len(vectors) else None
        decision = self.decide(embedding) if embedding is not None else None
        if decision is not None and decision.cls != self.material:
            notes.append(f"DINO says {decision.cls} ({decision.reason}), you said {self.material}")

        crop = crop_box(last, change, c.get("crop_pad", 0.15))
        # The model is told where the item is by the box the pipeline will have: YOLO's, else the tray change's
        box, box_from = (max(yolo, key=lambda b: iou(b, change)), "yolo") if yolo else (change, "change")
        meta = {"label_from": "tray_change", "change_box": change, "yolo_boxes": yolo, "target_box": change,
                "item_box": [round(float(v), 1) for v in box], "item_box_from": box_from,
                "dino": None if decision is None else {"cls": decision.cls, "reason": decision.reason,
                                                      "distances": decision.distances}}
        chosen = self.registry.by_name(self.commands.item) if self.commands.item else None
        if chosen is not None:
            meta["item_id"] = chosen.id
        if self.commands.position:
            meta["position"] = self.commands.position
        self.record = self.store.classification(self.material, self.commands.item or "item", last, change, crop, meta)
        self.record.picture = crop
        self.item = {"embedding": embedding, "box": np.array(box, dtype=np.float32),
                     "drop_center": np.array(self.drop_center, dtype=np.float32)}
        self.status.target_box = change
        if notes:
            self.warn(" · ".join(notes))
        self.log("classified", material=self.material, **meta)
        return "HOVER" if self.pick else "DROP"

    def tray_picture(self, item, crop):
        """With the first kept record of an object, its crop on the tray becomes its library picture
        (tray.jpg: shown instead of the cut-out from the shelf photo)."""
        if crop is None or item.path is None or (item.path / "tray.jpg").exists():
            return
        try:
            self.store.save_image(item.path / "tray.jpg", np.ascontiguousarray(np.rot90(crop, 2)))
            self.status.library_version += 1
        except OSError as error:
            self.log("library_error", error=str(error))

    def drop(self):
        self.set_phase("DROP", "The doors drop the item into the mixed bin")
        if self.door is not None:
            self.door.drop()
        else:
            self.warn("No drop mechanism: take the item out by hand")
        self.set_pending("other", self.record, {}, "other item")
        self.status.last = "other item recorded"
        return "READY"

    def hover(self):
        self.set_phase("HOVER", "Both arms to the hover pose: hands off the leader")
        self.align_leader()
        opening = self.rec_cfg["start"].get("hover_gripper", self.cfg["motion"]["gripper_open"])
        self.move_to({**self.poses["hover"], GRIPPER: opening}, self.material)
        return "ARMED"

    def armed(self):
        s = self.rec_cfg["start"]
        limits = getattr(self.arm, "limits", None)  # from here the arm moves as in the demos (servo_limits.py)
        if limits is not None:
            limits("demo")
        hold = s.get("leader_hold", True)
        self.commands.clear()  # presses made before the arms got to hover do not count
        # A leader whose gripper the script cannot drive (a 12 V servo on 5 V): the follower's gripper
        # follows the trigger from here on, a few units per frame, so it is where the trigger is when
        # the episode starts (no snap, and the first recorded frames agree with the action)
        follow = not s.get("drive_leader_gripper", True)
        step = s.get("gripper_follow_step", 4)
        if hold:
            self.set_phase("ARMED", "Grab the leader and push it to start (or Space). Cancel: back home")
        else:
            self.mirror = False
            self.leader_torque(False)
            self.set_phase("ARMED", "Hold the leader, then Space to start. Cancel: back home")
        if follow:
            self.status.message += ". The follower's gripper follows your trigger"
        keys = tuple(k for k in JOINT_KEYS if k != GRIPPER) if follow else JOINT_KEYS  # the trigger is not a push
        started, baseline = self.clock.now(), None
        for _ in self.front_frames():
            command = self.commands.get()
            if command == "cancel":
                self.store.discard(self.record)  # nothing recorded with it: keep the files only with an episode
                return "HOME"
            now = self.leader.read() if (hold or follow) else None
            if follow:
                held = self.command[GRIPPER]
                self.command[GRIPPER] = held + max(-step, min(step, now[GRIPPER] - held))
            if command == "start":
                break
            if hold:
                if self.clock.now() - started < s["settle_s"] or baseline is None:
                    baseline = now
                    continue
                if max(abs(now[k] - baseline[k]) for k in keys) > s["push_deg"]:
                    break
        return "RECORDING"

    def record_episode(self):
        e, g = self.rec_cfg["episode"], self.cfg["grasp"]
        self.mirror = False
        self.leader_torque(False)
        task = self.rec_cfg["dataset"]["tasks"][self.material]
        self.recorder.begin(task, self.item)
        self.recording = True
        self.set_phase("RECORDING", "Lower, grasp, lift: it ends by itself once the item is lifted",
                       timeout=e["timeout_s"])
        check = GraspCheck(self.poses["hover"], g["blocked_deg"], g["lift_joint"], g["lift_deg"],
                           e.get("end_hold_s", g["hold_s"]), g.get("still_deg_s", 25.0))
        started, reason, discard, frames = self.clock.now(), None, False, 0
        self.status.rec_fps = 0.0
        while reason is None:
            began = self.clock.now()
            self.check()
            command = self.commands.get()
            action = self.leader.read()
            super().send(action)
            obs = self.observe()
            self.show(obs)
            self.recorder.add(obs, action, self.arm.extras())
            frames += 1
            if frames == 1 and obs.get("front") is not None and obs.get("wrist") is not None:
                self.record.starts = {"front": obs["front"], "wrist": obs["wrist"]}  # the item at its start position
            elapsed = self.clock.now() - started
            self.status.elapsed = elapsed
            if elapsed > 0.5:
                self.status.rec_fps = frames / elapsed
            if command == "end":
                reason = "end"
            elif command == "discard":
                reason, discard = "discarded", True
            elif e.get("end_on_grasp", True) and check.update(self.clock.now(), self.joints(obs), action):
                reason = "lifted"
            elif elapsed >= e["timeout_s"]:
                reason = "timeout"
            self.tick(began)
        self.recording = False
        seconds = round(self.clock.now() - started, 1)
        if discard:
            self.recorder.cancel()
            self.store.discard(self.record)
            self.status.last = f"episode discarded ({seconds} s)"
        else:
            self.set_pending("episode", self.record, {"seconds": seconds, "ended": reason}, "episode")
            slow = seconds > e["warn_after_s"]
            self.status.last = f"{self.material} episode: {seconds} s, ended: {reason}"
            if reason == "timeout" or slow:
                self.warn(f"Episode took {seconds} s ({reason}): the pipeline allows "
                          f"{self.cfg['grasp']['timeout_s']} s. Discard it unless it was clean")
        self.log("episode_end", reason=reason, seconds=seconds, discarded=discard)
        return "PLACE"

    def place(self):
        r = self.rec_cfg["release"]
        self.set_phase("PLACE", "Let go of the leader: both arms put the item down")
        self.align_leader()
        holding = hold_command(self.joints(self.observe())[GRIPPER], self.cfg["grasp"]["squeeze_deg"])
        self.move_to({**self.poses["transit"], GRIPPER: holding}, self.material)
        if r["where"] == "bin" and f"{self.material}_bin" in self.poses:  # other: no bin, let go at transit
            self.move_to({**self.poses[f"{self.material}_bin"], GRIPPER: holding}, self.material)
        self.move_to({**self.joints(self.observe()), GRIPPER: r["gripper"]}, self.material)
        self.hold(r["hold_s"], self.material)
        if r.get("close_before_home", True):
            self.close_gripper(r)
        return "HOME"  # without close_before_home the gripper closes while the arm goes home, as in the pipeline

    def close_gripper(self, r: dict):
        """Close the gripper where the arm is and wait until it is shut on the follower and, when the script drives
        it, on the leader too: the leader's gripper can lag on its 5 V supply, and going home with it half open
        dragged it along behind (2026-12-13). Gives up after close_timeout_s (logged), the arm then goes home anyway."""
        closed = self.poses["home"][GRIPPER]
        tolerance = r.get("closed_tolerance", 8)
        self.status.message = "Closing both grippers before going home"
        self.move_to({**self.joints(self.observe()), GRIPPER: closed}, self.material)
        leader_too = self.mirror and getattr(self.leader, "drive_gripper", True)
        end = self.clock.now() + r.get("close_timeout_s", 3.0)
        follower = leader = None
        while self.clock.now() < end:
            began = self.clock.now()
            self.check()
            self.send(self.command)
            obs = self.observe()
            self.hooks.frame(obs, self.material, state=self.state)
            follower = obs[GRIPPER]
            leader = self.leader.read()[GRIPPER] if leader_too else None
            # the leader's goal is kept GRIPPER_MARGIN (3) inside its end stop: closed there counts
            if follower <= closed + tolerance and (leader is None or leader <= max(closed, 3.0) + tolerance):
                return
            self.tick(began)
        self.log("gripper_not_closed", follower=follower, leader=leader, closed=closed)

    def home(self):
        self.set_phase("HOME", "Both arms home")
        if not self.mirror:
            self.align_leader()
        self.move_to(self.poses["home"], "yolo")
        return "READY"

    def on_estop(self):
        """Emergency stop: the follower is released by arm_estop; release the leader too."""
        if self.recording:
            self.recording = False
            self.recorder.cancel()
            self.store.discard(self.record)
            self.warn("Emergency stop: the episode being recorded was discarded")
        self.mirror = False
        self.leader_torque(False)
        self.status.phase, self.status.message = "E-STOP", "Arm torque off. Press the red button again to resume"
        self.wait_while_paused()  # until released, then the follower re-engages where it is
        return "HOME"

    # -- loop ---------------------------------------------------------------------------------------

    HANDLERS = {"READY": "ready", "CLASSIFY": "classify_item", "DROP": "drop", "HOVER": "hover", "ARMED": "armed",
                "RECORDING": "record_episode", "PLACE": "place", "HOME": "home"}

    def run(self, max_states: int | None = None):
        """Until Stop. Any stop keeps the last finished record and discards a half-recorded episode."""
        state, count = "START", 0
        try:
            while max_states is None or count < max_states:
                try:
                    state = self.start() if state == "START" else getattr(self, self.HANDLERS[state])()
                except Paused:
                    resumed = self.on_estop()
                    state = "START" if state == "START" else resumed
                count += 1
        except Stop:
            self.log("stopped_by_user")
        finally:
            self.finish()

    def finish(self):
        """Keep the last record, cancel an episode cut short, both arms home, leader limp."""
        self.should_stop = lambda: False
        self.paused = lambda: False
        try:
            if self.recording:
                self.recording = False
                self.recorder.cancel()
                self.store.discard(self.record)
            self.commit_pending()
        except Exception as error:  # noqa: BLE001
            self.log("finish_error", error=f"{error.__class__.__name__}: {error}")
        try:
            self.set_phase("STOPPING", "Both arms home")
            self.align_leader()
            self.move_to(self.poses["home"], "yolo")
        except Exception as error:  # noqa: BLE001
            self.log("shutdown_error", error=f"{error.__class__.__name__}: {error}")
        finally:
            self.mirror = False
            try:
                self.leader_torque(False)
            except Exception as error:  # noqa: BLE001
                self.log("shutdown_error", error=f"{error.__class__.__name__}: {error}")
            self.set_phase("STOPPED", "Session stopped")

