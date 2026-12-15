# data/ — data card

The data is not in git: the LeRobot datasets, item records, YOLO frames, and held-out test
pictures are downloaded into `data/` from the Hugging Face Hub, and everything in `data/`
except this card is git-ignored.

## Name and source

All primary data was recorded by the team with our own SO-101 follower/leader arms inside the
closed **`setupv3` sorting box** (fixed top/front camera, wrist camera on the gripper, built-in
LED light, two sorting bins, and ESP32 trap doors into a mixed bin).

| Dataset | Hub repo | Local folder | What it is |
|---|---|---|---|
| `pick_v2` episodes | [`cleany-ai/cleany_pick_v2`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2) (private) | `data/pick_v2/episodes/` | Primary v2 teleoperated pick demos (`hover` → lifted) across 68 fixed start positions (+ freestyle), with raw item box and drop centre |
| `pick_v2` items & YOLO | [`cleany-ai/cleany_pick_v2_items`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2_items) (private) | `data/pick_v2/items/` | `records.jsonl`, object registry snapshot, item crops, verified YOLO frames/labels (`yolo/`), and start-position frames |
| `pick_v2` held-out test | [`cleany-ai/cleany_pick_v2_test`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2_test) (private) | `data/pick_v2/test_images/` | Held-out pictures of never-seen `objects/test/` items (metal, plastic, and `other`), each with verified YOLO bounding-box `.txt` labels |
| `pick` (v1, frozen) | [`cleany-ai/cleany_pick`](https://huggingface.co/datasets/cleany-ai/cleany_pick) & [`cleany_pick_items`](https://huggingface.co/datasets/cleany-ai/cleany_pick_items) (private) | `data/pick/` | Earlier Nov 2026 v1 box episodes and YOLO frames; kept frozen and combined with `pick_v2` for detector and classifier training |

Demonstrations and held-out pictures were recorded through `scripts/dataset/record_pick.sh`;
collection rules, start positions, and labelling workflow are documented in
[docs/pick-dataset.md](../docs/pick-dataset.md) and [docs/collection-plan.md](../docs/collection-plan.md).
Earlier open-table (`setupv2`) datasets (`cleany_plastic`, `cleany_metal`, `cleany_yolo_frames`)
remain archived on the Hub for midterm reproducibility.

## License and terms of use

- **Team-recorded datasets (`cleany_pick*`):** **CC BY 4.0** — free to use and share with
  attribution to this project (independent of the MIT license of the code). Repos are kept
  private on Hugging Face during the course with instructor access granted per
  [docs/CONTRIBUTING.md](../docs/CONTRIBUTING.md).
- **External ablation dataset (Kaggle *Garbage Classification*):** used *only* as an optional
  training-side comparison in `scripts/train/kaggle/launch_compare.py` (2 234 photos: 769 metal,
  865 plastic, 600 other), never redistributed in this repo and **not** used in any deployed
  model (`YOLO26n`, `DINOv3 Linear Probe`, `ACT-DINO`, `Diffusion Policy` train exclusively on
  our box data).

## Size and format

| Dataset | Scale (as of 2026-12-15) | Breakdown | Format |
|---|---|---|---|
| `cleany_pick_v2` | **376 episodes**, 64 650 frames (30 fps, ~36 min) | 12 training objects; 281 ended lifted, 93 manual end, 2 timeout | LeRobot v3.0: parquet tables + H.264 MP4 videos |
| `cleany_pick_v2_items` | **376 records**, **407 YOLO frames** | 85 metal, 168 plastic, 123 other; 29 boxes audited & fixed with re-cut crops | JSONL + JPEG + YOLO `.txt` + PNG crops |
| `cleany_pick_v2_test` | **318 test images** + 318 `.txt` labels | 8 held-out objects: 136 metal, 78 plastic, 104 other (never seen in training) | JPEG + YOLO `.txt` + `boxes.json` |
| `cleany_pick` + `_items` (v1) | **83 episodes**, 105 YOLO frames | 20 training objects (57 lifted); 34 plastic, 18 metal, 32 other records | LeRobot v3.0 + JPEG + YOLO `.txt` |
| Combined vision benchmark | **512 train frames** (463 item + 49 empty) + **318 test images** | 35 unique training objects in 5-fold CV + 8 held-out test objects | YOLO one-class (`0 item`) + 3-class crops (`metal`, `plastic`, `other`) |

## Schema

LeRobot `pick_v2` dataset, one row per frame (30 fps):

| Feature | Type | Shape | Description |
|---|---|---|---|
| `observation.state` | float32 | 6 | Follower joint positions: `shoulder_pan`, `shoulder_lift`, `elbow_flex`, `wrist_flex`, `wrist_roll` (deg), `gripper` (0–100) |
| `action` | float32 | 6 | Leader arm target joint positions, same order and units |
| `observation.images.front` | video | 480×640×3 | Fixed top/front camera looking down at the sorting tray |
| `observation.images.wrist` | video | 360×640×3 | Camera mounted on the follower gripper |
| `motors.velocity`, `load`, `current`, `temperature`, `voltage` | float32 | 6 each | Servo telemetry per joint |
| `item.embedding` | float32 | 768 | Frozen DINOv3 embedding of the target item crop |
| `observation.item_box` | float32 | 4 | Raw YOLO bounding box of the item in front-camera coordinates |
| `observation.drop_center` | float32 | 2 | Drop mechanism centre in front-camera coordinates (used to compute relative item offset during training) |
| `timestamp`, `frame_index`, `episode_index`, `index`, `task_index` | — | 1 | LeRobot bookkeeping (`task` = `"Pick up the item"`) |

YOLO frames: `images/<id>.jpg` (640×480) and `labels/<id>.txt`, one line per item:
`0 <cx> <cy> <w> <h>` normalised to `[0, 1]` (single class `0 = item`; material is decided by
the DINOv3 linear probe). Empty tray frames have an empty `.txt` file.

## `data/` layers

| Layer | Local path | Produced by |
|---|---|---|
| Raw episodes & items | `data/pick_v2/episodes/`, `data/pick_v2/items/`, `data/pick/` | `scripts/dataset/record_pick.sh`, synced via `scripts/dataset/sync.sh` |
| Raw held-out test | `data/pick_v2/test_images/` | `Record image` (`I`) in recorder panel + manual box verification (`cleany_pick_v2_test`) |
| Interim / audited labels | `data/pick_v2/items/yolo/`, `data/pick_v2/items/crops/` | Recorder + visual audit / `scripts/yolo/relabel_pick_v2.py` |
| Processed training bundles | `outputs/compare/`, `models/dino/gallery.npz` | `scripts/train/kaggle/launch_compare.py`, `scripts/tools/build_gallery.sh` |

## How to get it

```bash
.venv/bin/hf auth login                 # account in the cleany-ai organisation
scripts/dataset/sync.sh pull pick_v2    # episodes, items/YOLO frames, and held-out test images
scripts/dataset/sync.sh pull pick       # optional: frozen v1 episodes & YOLO frames
scripts/tools/check_split.sh            # verify zero train/test object leakage
```

## Train/test split discipline

- **Strict object-level split:** the object library ([objects/README.md](../objects/README.md))
  separates **71 training objects** (`objects/train/`) from **16 held-out test objects**
  (`objects/test/`). The recorder refuses to record episodes for `test/` objects, and
  `scripts/tools/check_split.sh` enforces zero overlap automatically.
- **Vision benchmarks (detectors & classifiers):** 5-fold `StratifiedGroupKFold` grouped by
  `object_id` on the 512 training frames (35 objects) so no object ever appears in both train
  and validation folds; final metrics are reported on the 318 held-out test images (8 unseen
  objects) scored once ([docs/training_pipeline.html](../docs/training_pipeline.html)).
- **Grasp policies (`ACT-DINO`, `Diffusion Policy`):** trained on all 376 `pick_v2` training
  episodes across 68 start positions; real evaluation is physical grasping on the arm.

## Personal data and scraping

- **No personal data:** cameras face inside the closed box; hands are out of the frame during
  recording and no faces, voices, or identifying details appear.
- **No scraping:** all box data is original; the external Kaggle *Garbage Classification*
  dataset is only pulled inside Kaggle's comparison notebook for an ablation study and is not
  used in production models.

## Known limitations and biases

- **Single item per cycle:** the tray expects one item at a time, not a tangled pile.
- **Metal shape diversity:** training metal objects are primarily drink cans (whole and
  crushed); unusual bare-metal shapes in the test set (e.g., `m-hex-key-m10` steel hex key)
  are conservatively routed to `other` rather than misclassified into plastic.
- **Fixed physical setup:** camera intrinsics/exposure are locked (`scripts/tools/tune_cameras.sh`)
  and models assume the `setupv3` box geometry and lighting; moving a camera requires new data.
- **Transparent plastic:** thin clear bottles barely alter the bright tray background, so YOLO
  detection supplements background differencing when waking the state machine.

## Ethical and safety risks

Low privacy risk (no personal data). The primary risk is **physical safety**: a 6-DoF robot arm
running a learned policy can collide with hands or box walls. Policies must only run with an
operator next to the arm and the emergency stop window active.

## Versioning and why data is not in git

Hugging Face dataset repos version every upload as a git/Xet commit (inspect current revisions
with `scripts/dataset/sync.sh status`, or pin one via `--revision <sha>`). Multiple gigabytes
of H.264 video and parquet tables do not belong in GitHub history, and LeRobot loads Hub
datasets natively (see [docs/cloud-storage.md](../docs/cloud-storage.md)).
