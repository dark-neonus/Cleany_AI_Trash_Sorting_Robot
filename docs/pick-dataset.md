# Pick dataset: what is recorded and what ACT trains on

Part of the [Cleany README](../README.md). The dataset for the box pipeline's pick model
([box-pipeline.md](box-pipeline.md#pick-model-act-with-a-dino-encoder)): hover pose to item lifted,
all materials. Agreed on 2026-11-20. Recorded with `scripts/dataset/record_pick.sh`: see
[How to record](#how-to-record).

## Decision

| | Recorded | Trained on |
| --- | --- | --- |
| Front and wrist camera | yes | yes |
| Joint positions (6), normalised | yes | yes |
| Velocity (6) | yes | no |
| Current (6) | yes | **gripper only** |
| Load (6) | yes | **gripper only** |
| Temperature (6) | yes | no |
| Voltage (6) | yes | no: explains current, which rises with supply voltage at the same load |
| Action: leader joint positions (6), normalised the same way | yes | yes (target) |

Everything is recorded so later runs can try more inputs without recording again. Training on all
of it is not planned.

- **Positions are normalised by each arm's own calibration range**, not given in degrees: body
  joints to [-1, 1], gripper to [0, 1]. This is LeRobot's `use_degrees=False` (-100…100 and
  0…100) divided by 100. The scale is then the same in every dataset (the mean/std that ACT
  computes per dataset is not), and the leader's "gripper closed" maps to the follower's even
  though their raw ranges differ (follower 2018–3514, leader 1568–2892 ticks). `wrist_roll` has no
  limits (0–4095), so its ±1 is a full turn. The box pipeline's poses and grasp-check thresholds
  are in degrees: convert at the boundary, keep the policy normalised.
- **Velocity is not trained on**: at 30 Hz it is almost the difference of consecutive positions,
  coarse at low speed, and it invites the "copycat" failure of imitation learning (the policy
  continues the current motion instead of looking at the images). The ACT paper uses positions only.
- **Gripper current and load are trained on**: they tell the policy it is squeezing something,
  which the cameras often cannot see under the fingers. They exist at inference too. Current and
  load of the other joints mostly reflect gravity, the item's weight, temperature and voltage.

## Dataset v2 (2026-12-02)

The recorder now writes a dataset of its own, **pick_v2** (`cleany-ai/cleany_pick_v2` and `..._items`, local
`data/pick_v2/`), and the models trained on it are named apart: `<setup>_act_dino_pick_v2_...`
(`models.py latest` takes the newest pick model, v1 or v2; there is no separate v2 detector). v1 (`pick`) stays as it is and cannot
be appended to: its features differ. What changed, and why (the pick model missed objects it had grasped before, and
offline it could not place items in demos it had not seen: 2026-12-01):

* **Hardcoded start positions** instead of random placement. The panel shows the drawing of
  [assets/start_positions.png](../assets/start_positions.png) (traced in
  [config/start_positions.yaml](../config/start_positions.yaml)): bottles and cans stand (13 circles) or lie
  along a line (24), caps have 21 spots. Click where the item is put, or run the **Slideshow**: the chosen position
  blinks, and after every kept episode the next one comes up (it passes positions that already have their picture;
  untick *skip recorded* to go through them all). An episode is refused until a position is chosen
  (`positions.required`). Fewer objects, more variety in shape, the same positions again and again.
* **The first frame is the object's picture at that position.** It is saved with the kept episode
  (`data/pick_v2/items/starts/<object>/<position>_front.jpg`, `_wrist.jpg`) and shown under the drawing when that
  object and position are chosen again ("No Image recorded yet" otherwise). A discarded episode takes it away and brings
  back the one it replaced. These are the static images ACT is checked on: the start frames of its demos.
* **Test objects are in the panel, marked TEST, and get pictures only.** Choosing one and a position, **Record image**
  [I] saves both cameras' picture with the arm at home (no movement, no episode; the episode buttons refuse it) to
  `data/pick_v2/test_images/<object>/<position>_front.jpg, _wrist.jpg` with a line in `manifest.jsonl`. They are never
  trained on. They are not in the training repos: `scripts/dataset/sync.sh push pick_v2` uploads them to a repo of their
  own, `cleany-ai/cleany_pick_v2_test` (private: `images/<object>/...`, `manifest.jsonl`, `objects/<id>/item.yaml`),
  and whoever evaluates (YOLO, DINO, first-frame ACT decisions) runs `scripts/dataset/sync.sh pull pick_v2` or
  pulls only that repo. **Add new object** has a *train* (default) / *TEST*
  choice: a test object goes to `objects/test/`.
* **Where the item is, raw.** Every frame of an episode carries `observation.item_box` (the item's YOLO box,
  x0 y0 x1 y1 in pixels of the 640x480 front image; the tray-change box when YOLO has none, `item_box_from` in the record)
  and `observation.drop_center` (the centre of the drop mechanism, pixels). Both are constant through an episode: the
  box found at hover, as the pipeline has it when it starts the model. Nothing relative is stored.
* **The drop mechanism's centre** is measured from an empty-tray photo ([assets/empty_tray.jpg](../assets/empty_tray.jpg)):
  the floor of the tray is the two doors, each side of it has two black slits, and the centre is the mean of the corners
  between them: **(299.0, 329.5)**, `trigger.drop_center` in [box_pipeline.yaml](../config/box_pipeline.yaml)
  (`scripts/tools/drop_center.py` measures it again if the camera or the mechanism moves; record anew then).
* **The model gets the item's position.** `scripts/train/train_act_dino.sh pick_v2` trains with `--policy.item_box=true`:
  at training time (and again at run time) the raw numbers become `observation.environment_state` = box centre
  minus the mechanism's centre, and the box's width and height, all over half the image size
  ([item_box.py](../scripts/common/item_box.py), `ItemStateStep` in the policy's processor), which ACT takes as one more
  token next to the joints and the two images. The pipeline passes the box it starts the grasp on. A v2 model run without it
  is refused; a v1 model is unchanged.
* **Same start gripper** for demos and pipeline (about closed, see below).

## How to record

### Once, before the first session

1. **Poses**, with the box, cameras and arm in their final place (see
   [box-pipeline.md](box-pipeline.md#setting-it-up-in-the-box)):

   ```bash
   scripts/tools/capture_poses.sh
   ```

   The recorder needs the pipeline's poses: `home`, `hover`, `transit`, `metal_bin` and
   `plastic_bin` (what they are: [box-pipeline.md](box-pipeline.md#setting-it-up-in-the-box)).
   It uses the same poses as the pipeline, so every episode starts where the pipeline will start
   its grasp, and it lets go of the item at `transit`, above the tray.
2. **Tray region**: `trigger.tray_region` in [box_pipeline.yaml](../config/box_pipeline.yaml).
3. **Check the leader holds a pose under torque.** It runs on 5 V (the follower on 12 V). If it
   sags at hover or cannot hold, set `start.leader_hold: false` in
   [pick_recording.yaml](../config/pick_recording.yaml): it then goes limp at hover and you
   start with Space while holding it.

### A session

```bash
scripts/dataset/sync.sh pull pick        # the shared copy (skip for the first session)
scripts/dataset/record_pick.sh           # record; appends to data/pick_v2/episodes (dataset v2)
scripts/dataset/sync.sh push pick        # upload
```

The doors open and close once (keep hands out), both arms go home and the empty tray is
photographed. **The tray must be empty then**: an item in that photo is never seen. If the photo
differs from the previous session's, the panel says so and records nothing until the tray is empty
and you press **Retake empty tray** (E); press it too after the light or the setup changed. Then, per item:

1. **READY.** Put one item on the tray, **click its picture in the object library** on the right of
   the panel (required), then press **Metal** (M), **Plastic** (P), **Pick other** (G) or **Save other** (O).
   Each tile shows the object's records against its target (`2/3`); the filter buttons narrow the
   list (Metal, Plastic, Caps, ...). An object that is not in the library yet: choose its type, type a
   name, press **Add new object** (N): it is photographed on the tray and added to
   [objects/train](../objects/README.md). An object of another class than the button is refused;
   held-out (test) objects are not in the panel at all.
   There are three classes: metal, plastic, other. **Pick other** is a pick episode for an object that
   is neither metal nor plastic (boxes, socks, toys, tools); **Save other** only saves its picture for
   YOLO and the classifier. How many to pick: ([collection-plan.md](collection-plan.md#how-much)). The counts line
   shows the episodes against the targets of the current phase (`targets` in
   [pick_recording.yaml](../config/pick_recording.yaml)).
2. **CLASSIFY.** Hands off the tray. The item's box is what differs from the empty-tray photo: in colour,
   or by edges the empty tray did not have (clear bottles) (`trigger.item_diff` in [box_pipeline.yaml](../config/box_pipeline.yaml)). The panel shows it
   (green), with any YOLO box that agrees (blue), and warns when DINO disagrees with your button. A
   labelled YOLO frame and a gallery crop are saved. **Glance at the green box**: it should fit the item.
   **Save other** ends here: the doors drop the item, back to READY.
3. **HOVER, ARMED.** Both arms move to the hover pose by themselves: hands off. Then grab the
   leader and **push it**: the moment it moves 3°, its torque goes off and recording starts
   (or press **Space**). **Esc** cancels: back home, nothing recorded.
4. **RECORDING.** Lower, grasp, lift. It ends by itself once the item is lifted, with the box
   pipeline's own grasp check (fingers blocked by the item and standing still, arm back up 8°, both
   for `episode.end_hold_s`, 0.6 s); a regrasp can be recorded in the same episode, or on **Space**,
   or after 20 s. The bar turns orange after 10 s: the pipeline gives the model 10 s to grasp,
   and a model copies the pace of its demos. **Backspace** throws the episode away.
5. **PLACE, HOME.** Let go of the leader: both arms carry the item to `transit`, high above the
   tray, open the gripper for 1 s so the item falls back onto the tray, and go home with the
   gripper closing on the way (as in the pipeline). The item lands near the spot below the
   gripper and may bounce or roll a little, so the next episode needs no hands, but it will not
   land in a fresh place every time: move or turn the item yourself every few episodes (see the
   recommendations). `release.where: bin` in the config carries it to its bin instead.
6. **READY again**, with the episode's length and how it ended. **Backspace** discards it (and
   its YOLO frame and crop) until you press the next Metal / Plastic / Pick other / Save other.

**Stop session** (or closing the window, or Ctrl+C) keeps the last finished episode, discards
one being recorded, and sends both arms home. The red **EMERGENCY STOP** releases both arms;
an episode being recorded is discarded; pressed again, the arms go home and you are back at
READY. Without the doors: `record_pick.sh --door none` (take Other items out by hand).

### The panel

Both cameras are shown live, side by side, from the cameras' own capture buffers, so they keep
running while the session waits for the doors or classifies. Each view has a badge with that
camera's real fps (green from 24, amber below, red NO SIGNAL after a second without a frame) and
its resolution; the front view also shows the session's boxes (tray region grey, YOLO blue, tray
change orange, target green). While recording, both views get a red frame and the episode time,
and a line under them shows the rate the dataset is actually recorded at (red below 90 % of the
30 fps target: frames are being lost). The front view is shown upside down (rotated 180°, the boxes with it; the recorded frames and the screenshots keep the camera's own orientation). Keys **1 / 2 / 3** switch between both cameras, front only
and wrist only (bigger), **B** toggles the boxes, **S** (or the button) saves a screenshot of both
cameras to `recordings/screenshots/`. Leader servo error flags (overload) appear as the red warning.

**Leader gripper overload.** Grabbing the leader's handle squeezes its trigger against the gripper
goal the leader holds at hover, and the servo reports Overload when the torque is released. The leader's
gripper therefore holds with only `start.leader_gripper_torque` (40 %) of its force under script, and
that Overload flag is only noted in the log (`leader_note`). Any other servo flag shows as the red
warning. **Follower limited commands:** when the follower lags behind the leader (the fingers blocked
by the item at the grasp, or a fast move) lerobot limits the command to `--max-step`; they are counted
and reported once at the end of the session instead of printed for every command.

**The dataset survives a crash.** lerobot writes the footers of the dataset's parquet files only when
it is finalized at the end of a session; a session that ended any other way (the process aborted at
exit, was killed) left a dataset that could not be opened, and the next start failed with a Hugging Face
"Repository Not Found". The recorder now finalizes and reopens the dataset after every saved episode
([pick_dataset.py](../scripts/common/pick_dataset.py), about 0.4 s while READY), so at most the episode
being recorded is lost. A dataset that cannot be read anyway is renamed to `data/pick/episodes.unusable_<time>`
(never deleted) and a new one is started, with the reason printed. The session log
(`logs/pick/pick_<time>.jsonl`) ends with `shutdown` steps and `end`: if `end` is missing the process died
after the last step shown.

**Bus glitches.** A servo reply now and then goes missing ("There is no status packet!"); lerobot tries
once and raises, which ended a session at the start (2026-11-23). Every call the recorder makes to
either arm is retried up to 4 times ([comm_retry.py](../scripts/common/comm_retry.py)); a call that keeps
failing still stops the session. The session summary says how many calls needed a retry.

**The leader's gripper is driven (hardware).** Since 2026-12-02 the script moves the leader's gripper like its
other joints (`start.drive_leader_gripper: true`) and holds it at `start.hover_gripper` (3, about closed) at
hover, with `start.leader_gripper_torque` (40 %) of its force so a hand on the trigger moves it instead of
overloading it. Every episode therefore starts with the same gripper as the box pipeline starts the pick model
with (`grasp.policy_start_gripper`, keep the two equal): before, the recorder opened it to 30 and then followed
the trigger, most demos began closed (66 of 83 at 0.02-0.03) and the pipeline's open start was a state the
model had barely seen. This needs a **7.4 V** servo in the leader's gripper: the 12 V model that was there
(Max_Voltage_Limit 14.0 V; the other five are 7.4 V models, limit 8.0 V) on the leader's 5 V cannot move the
handle (measured 2026-11-23: it stalls at arbitrary angles with almost no current, then reports Overload and
Input voltage errors). With the old servo set `drive_leader_gripper: false`: the follower's gripper opens by
itself to `hover_gripper` on the way to hover and at ARMED follows your trigger (`start.gripper_follow_step`
units a frame), so it is where the trigger is when the episode starts.

**Pace and shutdown.** The scripted moves (ready to hover, place, home) run as the box pipeline's: 90 deg/s
under faster follower limits of their own (`motion.servo_limits` in box_pipeline.yaml: 150 deg/s, 20 deg/step,
[servo_limits.py](../scripts/common/servo_limits.py)). From ARMED to the end of the episode the follower is back
on the limits the recorder starts with (90 deg/s, acceleration 40, 10 deg/step), the ones the pipeline runs the
pick model with, so the demonstrations match its dynamics. A move no longer waits 4 s for an arm that stopped 2-3 degrees short and stands
still ([paced_move.py](../scripts/common/paced_move.py)). When a servo answers the torque-off at exit with an
Overload flag (the gripper squeezing a glass bottle), lerobot raised before it disconnected the cameras and the
process aborted ("exception not rethrown"); [safe_disconnect.py](../scripts/common/safe_disconnect.py) now does each
step on its own.

### Where it lives: locally and on the Hub

The pick dataset is two repos in the org (private), laid out the same way locally under `data/pick/`:

| Local | Hub (`cleany-ai/`) | What |
| --- | --- | --- |
| `data/pick/episodes/` | `cleany_pick` | the LeRobot dataset: both cameras, joints, current/load/temperature, item embedding; the material is the episode's task |
| `data/pick/items/records.jsonl` | `cleany_pick_items` | one line per kept episode or Other item: session, episode index, material, `item_id` (the library object), boxes, DINO's opinion |
| `data/pick/items/registry/` | `cleany_pick_items` | copies of [objects/](../objects/README.md) (test objects without pictures) and `config/item_labels.yaml` made at push (the repo stays the source) |
| `data/pick/items/crops/<class>/` | `cleany_pick_items` | DINO gallery crops: `scripts/tools/build_gallery.sh --crops data/pick/items/crops` |
| `data/pick/items/yolo/` | `cleany_pick_items` | `images/`, `labels/` (YOLO format, `classes.txt`), `frames.jsonl` with every box found; one empty-tray frame per session |
| `data/pick/sheets/` | (local) | contact sheets of a session |
| `logs/pick/pick_<time>.jsonl` | (local) | every event of a session |

`scripts/dataset/sync.sh push pick` uploads both repos (pull and status work the same way); a push is
refused when the Hub has more episodes or records than you have. The old per-material datasets
(`cleany_plastic`, `cleany_metal`) stay on the Hub (local copies: `data/archive/setupv2/`) but are not synced by this repository any more. The item repo's README describes the layout.

**YOLO labels without a good YOLO.** The label box is the change from the empty-tray photo
(`label_from: tray_change`), never a YOLO box: the old-setup YOLO takes the arm, which hangs into the
front view, for an item. So record **one item at a time** (two items make one box around both). A dark
item right under the dark arm can be cut off at the top. Then retrain YOLO on `data/pick/items/yolo`
(as a one-class `item` detector is the plan).

### After a session

```bash
scripts/tools/check_split.sh       # fails when a held-out object got into the training data
scripts/tools/contact_sheet.sh     # data/pick/sheets/session_<stamp>_1.jpg + .yaml: to check the records by eye
```

Every record carries the id of the object chosen in the panel (`item_id`, and its crop is
`<id>_<time>.jpg`), and each object's `recorded` count in `objects/train/<id>/item.yaml` is
updated. Records made before the library (no `item_id`) are matched to objects in
[config/item_labels.yaml](../config/item_labels.yaml). `build_gallery.sh` skips held-out crops and
groups crops by object.

### Recommendations

The full strategy (items, train/test split, how many episodes, evaluation) is in
[collection-plan.md](collection-plan.md).

- **Balance the materials**: the panel counts metal / plastic / other.
- **Vary**: items, where the item lands, its orientation, a little lighting (as in
  [dataset-collection.md](dataset-collection.md#recommendations)).
- **Short, decisive grasps**: under 10 s. Discard hesitant ones.
- **Put glass, paper and cardboard through Other**: the gallery needs `other` examples
  (see [box-pipeline.md](box-pipeline.md#kaggle-check-of-the-classifier)).

### Not done yet

- **Replaying an episode**: lerobot's `replay.sh` knows only degrees, so it refuses the pick dataset.
- **A pick model on the arm**: the box pipeline converts both ways
  ([pick_grasper.py](../scripts/common/pick_grasper.py)); not yet run on the arm.

## What the servos report

Feetech STS3215, firmware 3, read on both arms on 2026-11-20 (torque off, arms idle). Every
register is one `sync_read` of about 1 ms per arm; the live block `Present_Position` (address 56)
to `Present_Current` (address 69) is contiguous, so one 15-byte read gets them all.

| Register | Unit | Note |
| --- | --- | --- |
| `Present_Position` | ticks, 4096 per turn (0.088°) | |
| `Present_Velocity` | ticks/s, signed | |
| `Present_Load` | 0.1 % PWM duty, signed, ±1000 | capped by `Torque_Limit` (follower gripper 500) |
| `Present_Current` | about 6.5 mA per unit | follower `Protection_Current` 310, gripper 250 |
| `Present_Voltage` | 0.1 V | follower 12.0 V, leader 5.1 V |
| `Present_Temperature` | °C | 23–33 at rest |
| `Moving`, `Status` | flags; `Status` holds error bits | |

### Current and load are not the same thing

- **Current is measured**: a sense resistor in the motor's power path. Torque is roughly
  proportional to it, so it is the force really produced, friction included. Noisy, and it shifts
  with temperature and supply voltage.
- **Load is commanded, not measured**: the PWM duty the servo's controller drives the motor with,
  set from the position error (goal − measured) times the P gain (`P_Coefficient` 16 on the
  follower). It means "how hard the servo is trying".
- At a stall (fingers blocked on an item) the two rise together. While moving, back-EMF makes
  them differ: high load, modest current. Load is clean but mostly repeats the position error;
  current is the independent physical signal. That is why the gripper gets both.

## Still to check on the arm

- `Present_Velocity` with torque off (leader moved by hand): does it update?
- Current and load on the follower with torque on, gripper closing on an item: the real range,
  to fix their scale (proposed: load / 1000, current / `Protection_Current`).
  Enabling torque moves the follower to its stored `Goal_Position`: check it is near the present
  position first.
