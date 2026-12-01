# Box pipeline

Part of the [Cleany README](../README.md). This is the final pipeline from the
[midterm](slides/midterm/midterm.tex) ("New pipeline") as worked out in
[pipeline-proposal.md](pipeline-proposal.md). It replaced the old two-ACT pipeline of the open-table
setup, which is no longer in this repository (git history, before the cleanup of 2026-11-24).

Math does what is predictable and models do what is not. The models only do two things: say
what an item is, and grasp it. Everything else is minimum-jerk moves between named poses, the
ESP32 doors, and a state machine.

```mermaid
flowchart TD
    W[WAIT: background difference<br/>against the empty tray] -->|something changed| S{SETTLE<br/>still for 0.5 s?}
    S -->|yes, or timeout 8 s| C[CLASSIFY: YOLO boxes,<br/>DINO material per item]
    C -->|metal or plastic item| H[HOVER]
    C -->|only other / unknown| D[DROP: doors open and close]
    C -->|tray empty| W
    H --> G[GRASP: pick model or scripted]
    G -->|check holds, or shut fingers| M[CARRY: transit, then the bin]
    G -->|timeout with open fingers, tries left| H
    G -->|3 tries| B
    M -->|slipped| B
    M --> R[RELEASE] --> B[HOME] --> S
    D --> S
```

## What is implemented

| Part | Where | State |
| --- | --- | --- |
| State machine, door sequencing, emergency stop handling | [box_states.py](../scripts/run/box_states.py) | Done, tested with a simulated arm, camera and door |
| Background trigger, settle gate, grasp check, moves, target choice | [box_logic.py](../scripts/common/box_logic.py) | Done, unit-tested |
| DINO classifier (metal / plastic / other) | [dino_classifier.py](../scripts/common/dino_classifier.py) | Done; thresholds **uncalibrated** |
| Runner (arm, cameras, ESP32, live view, showcase video) | [box_pipeline.py](../scripts/run/box_pipeline.py), [run_box_pipeline.sh](../scripts/run/run_box_pipeline.sh) | Dry run checked on recorded videos; **not yet run on the arm** |
| Pose capture | [capture_poses.sh](../scripts/tools/capture_poses.sh), [pose_catalog.py](../scripts/common/pose_catalog.py) | Done; poses captured on 2026-11-22 (check them with `capture_poses.sh --list`) |
| Gallery build and held-out evaluation | [build_gallery.sh](../scripts/tools/build_gallery.sh) | Done; only old-setup crops so far |
| Pick model (hover to lifted) | `grasp.model` in [box_pipeline.yaml](../config/box_pipeline.yaml), [pick_grasper.py](../scripts/common/pick_grasper.py) | `latest`: the newest uploaded pick model ([models/](../models/README.md)) |
| ACT with a frozen DINO encoder (`act_dino`) | [lerobot_policy_act_dino](../scripts/policies/lerobot_policy_act_dino/), [train_act_dino.sh](../scripts/train/train_act_dino.sh) | Done, tested |

Not in it yet (later steps of the proposal): the target image as a third camera, several
items with distractor demos, the one-class YOLO, and the target item's DINO embedding as
`observation.environment_state` (ACT already takes it; the recording tool has to write it).

## Setting it up in the box

1. **Poses.** With the arm, cameras and box in their final place:

   ```bash
   scripts/tools/capture_poses.sh          # a panel; the follower follows the leader arm
   scripts/tools/capture_poses.sh --hand   # or: torque off, move the follower by hand
   scripts/tools/capture_poses.sh --list   # what is captured, what looks wrong (no arm needed)
   ```

   The panel lists the poses in the order of a cycle, says for the selected one where the arm has
   to be and how to check it, and draws the arm live from above and from the side over the box,
   with the poses captured so far marked. "Right now" tells while you move whether the fingertips
   are over the tray or the bin and whether the gripper points down. Press Enter when the arm
   is in place and still: the pose is stored at once, checked against the others (a bin on the
   wrong side, two poses that are the same, a hover that is not above the tray), and the panel
   moves on. `hover` also saves `outputs/poses/hover_wrist.jpg`: all four tray corners must be
   visible in it. The pipeline refuses to move the arm while a pose is missing.

   | Pose | Where the fingertips are | Used for |
   | --- | --- | --- |
   | `home` | folded over the base, gripper **closed** | start and end of every cycle; the doors only open here |
   | `hover` | over the middle of the tray, gripper down, wrist camera sees the whole tray | the pick model starts its grasp here |
   | `transit` | high above the middle of the tray, higher than every wall | every carry passes here; the pick recorder lets go of the item here |
   | `metal_bin` | above the metal bin (left) | the item is released here |
   | `plastic_bin` | above the plastic bin (right) | the item is released here |
   | `tray_low` | *optional:* just above the tray floor | only the scripted grasp test below |

   ![The poses in the v3 box](../assets/poses_workspace.png)

   The figure is made from `config/poses.yaml` by `python scripts/tools/draw_poses.py --png`
   (run it again after capturing). The arm is exact (forward kinematics of the SO-101, from
   [arm_kinematics.py](../scripts/common/arm_kinematics.py)); the tray and bins are approximate,
   scaled from the v3 photo (measurements go in [workspace_layout.py](../scripts/common/workspace_layout.py)).
   A `poses.yaml` with the old names (`centre`, `grasp`, `tray_release`) is read as the new ones;
   `capture_poses.sh --migrate` rewrites it and keeps the old file as `poses.yaml.bak`.
   **Looking at the poses on the arm.** [show_poses.sh](../scripts/tools/show_poses.sh) moves the
   follower between them, the way the pipeline does (minimum-jerk moves at 60 deg/s that slow down
   smoothly if the arm cannot follow, only along routes the pipeline takes, the bins through
   `transit`; the arm must start at a captured pose, normally home; the red stop window ends
   everything; Ctrl+C or the end sends it home). It waits for the arm to settle on each pose and
   prints how close it got:

   ```bash
   scripts/tools/show_poses.sh walk                 # every pose in order, 1 s at each (--delay), then home
   scripts/tools/show_poses.sh slideshow            # Enter: next pose, b: back, q: quit
   scripts/tools/show_poses.sh go hover             # one pose, held; type another name or Enter to finish
   scripts/tools/show_poses.sh walk --dry-run       # no arm: the route and the timing
   ```

   Walking through them is also the first real test of the moves the pipeline makes, in
   particular each bin straight to `home`. Run it with the box empty and a hand near the stop.
   **How fast the arm can be moved by a script.** Measured on the follower (2026-11-22): with
   lerobot's `--max-step 10` limit it tracks only about 48 deg/s, while a plan of 45 deg/s
   *mean* peaks at about 85 deg/s, so the commanded goal runs ahead (after a second the elbow
   was 33 deg behind) and lerobot prints a "had to be clamped" warning per command. Two things
   to know:

   - **Do not hold the command until the arm catches up.** A goal that stops and starts makes
     the arm shake. [pose_show.py](../scripts/common/pose_show.py) instead slows the whole plan
     down *continuously* as the arm lags, so the goal never stops, and waits for the arm to settle
     on each pose. It runs smoothly at `--speed 60 --max-velocity 120 --max-step 20`. If it
     shakes again, lower `--acceleration` (try 20) or `--speed`.
   - **The pipeline and the pick recorder use it too**
     ([paced_move.py](../scripts/common/paced_move.py), called from `BoxPipeline.move_to`): a move
     slows down smoothly while the arm lags the plan and ends when the arm has settled, so the
     next state never starts while the arm is still on its way. The scripted grasp is paced the
     same way. The limit is 80 % of `--max-step`. Since 2026-11-30 scripted moves cruise at 90 deg/s
     under faster follower limits of their own (`motion.servo_limits`: 150 deg/s, 20 deg/step); the
     pick model's grasp switches back to the limits the pipeline was started with (the recording's:
     90 deg/s, acceleration 40, `--max-step 10`), so it moves as in its demonstrations. The pick model's own actions are not paced (the model decides).

2. **Tray region.** Set `trigger.tray_region` in [box_pipeline.yaml](../config/box_pipeline.yaml)
   to the tray in the 640×480 front image, so the bins and walls are not watched.
3. **Gallery.** Take front-camera crops of the items in the box, as
   `data/pick/items/crops/<metal|plastic|other>/<item>_<n>.jpg` (several per item, items named so the
   evaluation can hold out whole items), then:

   ```bash
   scripts/tools/build_gallery.sh --crops data/pick/items/crops
   ```

   It prints, per `max_distance`, how many held-out crops land in the right bin, the wrong bin,
   or `other`. Set `classifier.max_distance` (and `min_margin`) from that table.
4. **DINOv3.** The default backbone, ViT-B/16 with the mean of its patch tokens
   (`classifier.pooling: mean`), is gated on the Hub. Accept its licence at
   [facebook/dinov3-vitb16-pretrain-lvd1689m](https://huggingface.co/facebook/dinov3-vitb16-pretrain-lvd1689m)
   and run `hf auth login`. Until then DINOv2 with registers (same size) is used, with a warning.
   Rebuild the gallery after switching backbone or pooling: a gallery only works with the
   backbone and pooling it was built with (2026-12-01: ViT-B mean 79% right, ViT-S CLS 51%, both
   with no crop in the wrong bin, on the 85 box crops).

## Running

```bash
# No arm: simulated arm and door, the front camera or a recorded video
scripts/run/run_box_pipeline.sh --recording false --dry-run --display
scripts/run/run_box_pipeline.sh --recording false --dry-run --source data/pick/episodes/videos/observation.images.front/chunk-000/file-000.mp4

# On the arm with a scripted grasp (the optional `tray_low` pose): tests everything but the model
scripts/run/run_box_pipeline.sh --recording true --display

# On the arm with the pick model
GRASP_MODEL=cleany-ai/<pick model> scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```

The tray must be empty at start: the empty-tray reference is taken once the doors report
`CLOSED` and the arm is home. Then the doors open and close once (the firmware's `ZERO`: the
current sensor's zero moves with the USB load of the cameras). Stop with `exit` + Enter or Ctrl+C: the arm goes home first. The red emergency stop
button releases the torque; pressed again, the arm stays where it was put, then goes home and
the pipeline continues. Without the drop mechanism use `--door none`: items that cannot be
sorted then wait until you take them out.

Every event goes to `logs/pipeline/box_<timestamp>.jsonl`: triggers, every item with its class,
DINO distances and the reason (`unlike anything known`, `metal vs plastic too close`), grasp
results, slips, drops. With `--recording true`, `showcase.mp4` shows the state top right,
`frames.jsonl` has the joints, the command and the gripper's load and current per frame, and `crops/`
one DINO crop per classified item (named in the log's `crop`). Before a crop goes into the gallery, check it
is a training object: test objects (`objects/test/`, [photo](../assets/setup_v3_test_object_v1.jpg))
must never get there (`scripts/tools/check_split.sh`).

## How it decides

- **Trigger.** Share of tray pixels that differ from the empty reference (after a 4×4 blur)
  above `occupied_fraction`, or any YOLO box. Independent of what the item is. A cell that matches
  the reference within `reference_shift_cells` (4 px) counts as unchanged: the arm never stops at
  home on exactly the same pixels, and its outline alone made the tray look occupied after every sort.
- **YOLO boxes** count only where something is new: a box with less than `min_changed_share` of its
  area changed since the empty reference is dropped (since 2026-11-28; changed: a colour difference over
  `item_diff`, or new edges, which is how a clear bottle shows). YOLO
  takes the arm, which hangs into the front view and is in the reference too, for an item.
- **Classify.** YOLO only gives boxes (any class, conf ≥ 0.25). Boxes from `classify_frames`
  settled frames are grouped by overlap; each item's crops are embedded and averaged, then
  compared with the gallery: mean distance to the k nearest crops per class. Metal or plastic
  only when it is the closest class, nearer than `max_distance`, and clearly nearer than the
  other (`min_margin`); otherwise `other`. A wrong bin is worse than the mixed bin.
  `classifier.type: yolo` uses YOLO's own class instead.
- **Target.** The sortable item with the most free space around it; items overlapping another
  box, or that failed 3 times, are left to the doors.
- **Settle.** Still means under `still_fraction` (2 %) of the tray changing between frames for 0.5 s. A
  round can rocks for 20-30 s at 0.1-2.6 % a frame (2026-12-01): it is classified after 8 s anyway
  (`never_settled` in the log) instead of being dropped.
- **Grasp check.** The item has been lifted (the lift joint is back 8° from its lowest point of the attempt)
  and the fingers stand (nearly) still, under 25 deg/s (a gripper still closing trails its command by ~20°
  with nothing in it). Then either:
  - **sure** (0.3 s): the measured gripper stays over 4° above the commanded one, blocked by the item;
  - **maybe** (0.5 s): the fingers are shut, `closed_deg` (6°) or less. A thin item (a jug's handle, a carry
    handle, a crushed can) closes them as far as nothing does, and the gripper's load does not tell the two
    apart (2026-12-01: held 52-96, empty 28-52; `held_load` stays off). It is carried like a grasp.

  The pick model twitches while it holds an item in the air: breaks up to `twitch_s` (0.2 s) do not restart
  the hold time. Timeout 20 s: fingers at `timeout_carry_deg` (25°) or less are carried too, over the hover
  pose (a gripper opened in the air dropped a jug into a corner); wider open, the attempt failed.
- **Tray check after a maybe.** Back at home the tray is classified again. The item counts as gone
  (`sort_confirmed`) when nothing is at its place and the tray has fewer items than before; otherwise
  `carried_nothing`, one failed attempt. After 3 it is left to the doors. An empty maybe costs a trip to the
  bin (~8 s), less than the 20 s timeout it replaces.
- **Carry.** The gripper is commanded 3° past where it closed on the item, not fully closed, so
  the servo does not stall. Closing 6° further means the item slipped: home, re-detect.
- **Jam.** When the arm does not follow a move for 3 s (an item caught on the box), it stops pushing, opens
  the gripper, goes back to where that move started, then home, and looks at the tray again (`jammed` in
  the log). The 3rd jam in a row (`motion.max_jams`), or one on the way back, ends the run.
- **Moves.** Minimum-jerk profile, duration from the largest joint distance at
  `speed_deg_s` (mean), at least `min_move_s`.
- **Stale reference.** If the tray still looks occupied after 2 drops in a row, the reference is
  retaken (the doors just emptied the tray), so a light change cannot make it drop forever.

## Pick model: ACT with a DINO encoder

`act_dino` is ACT with the ResNet-18 replaced by a frozen DINO ViT, by default the same DINOv3
ViT-S/16 as the classifier. ACT turns each camera image into a feature map and feeds every cell
to its transformer as one token; DINO's patch tokens, put back on their grid, are such a map. So
only the backbone and the 1×1 projection change ([modeling_act_dino.py](../scripts/policies/lerobot_policy_act_dino/modeling_act_dino.py)).

- **Frozen**: no gradients, always in eval mode. Only ACT's layers train (40 M parameters, as with
  ResNet). The encoder's weights are saved in the checkpoint (about 240 MB in all).
- **Images resized to 240×320**: a 15×20 patch grid, 300 tokens per camera, as many as ResNet-18 on
  480×640. `--policy.dino_height/width` changes it.
- **Defaults for the short hover-to-lifted episodes**: `chunk_size` 45, temporal ensembling 0.01.
- **Backbone fallback**: if DINOv3 cannot be downloaded, DINOv2 with registers is used and written
  into the saved config, so the model never runs on a different encoder than it was trained with.
- **Normalisation**: ImageNet mean/std, LeRobot's default (`dataset.use_imagenet_stats`).
- Our scripts import the plugin themselves (training, the box pipeline); plain
  `lerobot-*` commands do not know `act_dino`.

```bash
scripts/train/train_act_dino.sh metal --steps=2000          # smoke test
scripts/train/train_act_dino.sh metal                       # 50k steps
scripts/train/train_act_dino.sh metal --resume              # continue; `exit` + Enter stops
POLICY=act_dino scripts/train/upload_model.sh metal
```

Measured on the RTX 2050 (2026-11-15, old `cleany_metal` dataset, 2 cameras):

| | ACT ResNet-18 | ACT DINOv3 |
| --- | --- | --- |
| Training, batch 8 | | 0.8 s per step, 2.5 GB GPU memory |
| One forward pass (both cameras) | 42 ms | 39 ms (DINO 12 ms per camera) |

Neither fits 33 ms, so with temporal ensembling (a forward pass every control step) the pick ran
at about 15 Hz on the arm (GTX 1070, 2026-11-30: 34 ms a pass, plus servo reads and the display),
half the speed of the demonstrations. The pipeline now reads only the two servo registers the model needs
(gripper current and load) and the live view draws in a thread of its own (~22 Hz).
`grasp.policy_n_action_steps: 5` (the model every 5th step, its chunk played in between, no ensembling)
ran at 28 Hz but the arm twitched and oscillated, so it is off (`null`).

The dataset names are still per material (`metal`, `plastic`); the hover-start pick dataset for
all materials does not exist yet. What it will record and train on: [pick-dataset.md](pick-dataset.md).

### v2 pick models: told where the item is

A model trained on dataset v2 (`scripts/train/train_act_dino.sh pick_v2`, [pick-dataset.md](pick-dataset.md#dataset-v2-2026-12-02))
has an item-position input. When the pipeline starts the grasp (`grasper.reset`) it hands the model the box of the target
item (the one it chose to pick, in 640x480 pixels) and `trigger.drop_center`, the same raw numbers the recorder stored;
the model's processor turns them into the item's position relative to the drop mechanism. Nothing to set: the model's own
config says whether it wants them (`item_box`), and a v1 model is run as before. `--grasp-model latest-v2` (or
`grasp.model: latest-v2`) takes the newest v2 model; `YOLO_KIND=yolo_v2` the v2 detector.

## Old-setup check of the classifier

`scripts/tools/build_gallery.sh` on the 160 labelled frames of the old setup (each episode held
out in turn):

| max_distance | DINOv3 ViT-S/16: correct / wrong bin / other | DINOv2 ViT-S + registers: correct / wrong bin / other |
| --- | --- | --- |
| 0.30 | 82.5 % / 0.0 % / 17.5 % | 76.9 % / 0.0 % / 23.1 % |
| 0.35 | 93.8 % / 0.6 % / 5.6 % | 87.5 % / 0.0 % / 12.5 % |
| 0.40 | 95.0 % / 0.6 % / 4.4 % | 94.4 % / 0.0 % / 5.6 % |
| 0.50 | 97.5 % / 1.2 % / 1.2 % | 96.9 % / 1.2 % / 1.9 % |

These numbers are **optimistic**: the same cans appear in several episodes, and there are no
`other` items. They only show that the classifier works; the thresholds have to come from crops
taken in the box.

## Kaggle check of the classifier

[`scripts/tools/eval_classifier.py`](../scripts/tools/eval_classifier.py) on the Kaggle
[Garbage Classification](https://www.kaggle.com/datasets/mostafaabla/garbage-classification)
dataset (12 classes; all 769 metal and 865 plastic photos, 150 of each of the other 10 classes as
unknown items), DINOv3 ViT-S/16, `k=5`, `min_margin=0.03`. Run on 2026-11-14.

**1. Our gallery (160 old-setup crops) against Kaggle photos.** Nothing transfers: at
`max_distance` 0.35 every metal and plastic photo goes to `other`; at 0.6, 29 % reach the right
bin and 4 % the wrong one. Unknown items do stay out (100 % up to 0.4). A gallery only works for
the camera and scene it was taken with, so the box gallery must come from the box camera.

**2. In-domain: a gallery of half the Kaggle metal and plastic photos, tested on the other
half and all unknown classes** (every photo is a different item, so this is the real
open-set test):

| max_distance | Right bin | Wrong bin | Sortable sent to other | Unknown kept out | Worst unknown classes |
| --- | --- | --- | --- | --- | --- |
| 0.40 | 76.5 % | 0.7 % | 22.8 % | 95.2 % | white glass 79 %, green glass 81 % |
| 0.50 | 91.6 % | 0.9 % | 7.6 % | 84.3 % | white glass 48 %, green glass 51 %, brown glass 62 % |
| 0.60 | 95.7 % | 1.0 % | 3.3 % | 65.4 % | green glass 20 %, white glass 25 % |

**3. Same, plus 20 photos of each unknown class in the gallery as `other`:**

| max_distance | Right bin | Wrong bin | Sortable sent to other | Unknown kept out | Worst unknown classes |
| --- | --- | --- | --- | --- | --- |
| 0.40 | 76.1 % | 0.7 % | 23.1 % | 98.9 % | white glass 92 % |
| 0.50 | 91.2 % | 0.9 % | 8.0 % | 95.2 % | white glass 78 %, green glass 90 % |
| 0.60 | 95.2 % | 1.0 % | 3.8 % | 92.7 % | white glass 75 %, paper 86 % |

What this means for the box:

- **Metal against plastic is easy for DINOv3**: about 1 % wrong bin at every threshold.
- **Glass is the unknown that looks most like a known class** (clear bottles look like plastic
  ones). With no `other` examples, a threshold that sorts 90 % of recyclables lets half the
  glass into a bin.
- **A few `other` examples fix most of it**: 20 per kind cuts the unknowns that get into a
  bin from 16 % to 5 % at 0.5 (from 35 % to 7 % at 0.6), without costing recyclables. Put glass bottles, paper and cardboard into
  `data/pick/items/crops/other/` when building the box gallery.
- **The threshold is a trade-off to choose on box crops**: around 0.5 on these photos, but the
  scale depends on the camera, so measure it again on the box gallery.

Reproduce (the dataset is about 240 MB):

```bash
uv run --no-project --with kagglehub python -c "import kagglehub; print(kagglehub.dataset_download('mostafaabla/garbage-classification'))"
python scripts/tools/eval_classifier.py --test <that path>/garbage_classification                      # 1
python scripts/tools/eval_classifier.py --test <that path>/garbage_classification --in-domain          # 2
python scripts/tools/eval_classifier.py --test <that path>/garbage_classification --in-domain --other-examples 20   # 3
```
