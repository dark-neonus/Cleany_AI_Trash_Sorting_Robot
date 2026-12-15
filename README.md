# 🤖 Cleany: AI trash sorting robot

An SO-101 robot arm in a closed box that takes an item from a tray, decides whether it is **metal**,
**plastic** or something else, and puts it into the matching bin (or lets the trap doors drop it into a
mixed bin). Models only say *what an item is* (YOLO boxes + DINOv3 embeddings) and *grasp it* (one pick
model); every other move is a scripted motion between named poses, driven by a state machine and the ESP32
doors. Built with [LeRobot](https://github.com/huggingface/lerobot) from
[`ucu-ai-course/project-template`](https://github.com/ucu-ai-course/project-template).

## Cheatsheet

From the repository root, after `make setup` and `.venv/bin/hf auth login`. Each block has a copy button.
Stop anything that moves the arm with `exit` + Enter or Ctrl+C (the arm goes home first); the red
emergency stop window releases the torque. Details: [docs/scripts.md](docs/scripts.md).

### Before a session

Run these in order. `git pull` brings only code and configs; the data and models come from Hugging Face.
The DINO classifier also needs the licence of its [gated model](https://huggingface.co/facebook/dinov3-vitb16-pretrain-lvd1689m)
accepted once per account (without it, a weaker DINOv2 is used with only a warning).

Latest code and configs

```bash
git pull --ff-only
```

Pull the dataset (dataset v2): replaces `data/pick_v2/episodes/` and `data/pick_v2/items/` with the Hub's copy
(`cleany_pick_v2`, `cleany_pick_v2_items`). The old folders are kept as `*.before_pull` until the next pull; refused
if you have more episodes or records than the Hub (push first). One person records at a time. (`pick` is the v1
dataset of 2026-11: it stays as it is, nothing new is recorded there.)

```bash
scripts/dataset/sync.sh pull pick_v2
```

Rebuild the DINO material gallery and linear probe from the pulled frames (not in git; needed after new recordings or a
change in `classifier.*`). It prints held-out leave-one-object-out accuracy per `min_confidence`

```bash
scripts/tools/build_gallery.sh --yolo-frames data/pick/items/yolo --yolo-frames data/pick_v2/items/yolo --augment 0
```

Download the newest models. The configs say `latest`, so the pipeline and the recorder use the newest
detector and pick model of this setup, **even if nobody has tested it on the arm**. They print the names at
start; without internet they use the newest downloaded ones. The pick model is the newest of the v1 and v2
(`<setup>_act_dino_pick_v2_...`) ones

```bash
.venv/bin/python scripts/common/models.py latest
```

### Record the pick dataset

Recorder panel (dataset v2): the leader arm teleoperates, an episode ends by itself once the item is lifted.
Pick an object (train objects record episodes, **TEST** objects only pictures), then a **start position**
(s01-s13 standing, l01-l24 lying, c01-c21 caps, f01-f10 freestyle: click it, Prev/Next, or Slideshow) and put the object there

```bash
scripts/dataset/record_pick.sh
```

Pictures of a held-out TEST object at a position (arm at home, no episode): choose it and a position, then
**Record image** (key I) in the panel. They go to `data/pick_v2/test_images/` and stay out of training

Same, without the drop doors (empty the tray by hand)

```bash
scripts/dataset/record_pick.sh --door none
```

Upload what was recorded: **Publish [U]** in the recorder panel (READY only; it keeps the last record first, and
nothing can be recorded until the upload is done). Beside the button: episodes, records and TEST pictures, local
vs on the Hub (orange: something is not uploaded yet). Or from a terminal, after the session. Either way it uploads
**only new and changed files** and deletes on the Hub what was deleted locally (e.g. a discarded episode); nothing
changed: no commit. Each repo prints `N to upload (X MB), M to delete, K unchanged` first. The repos:
`cleany_pick_v2` (episodes), `cleany_pick_v2_items` (records, registry, crops, YOLO frames, start frames) and the
TEST pictures' own `cleany_pick_v2_test` (whoever evaluates pulls that one)

```bash
scripts/dataset/sync.sh push pick_v2
```

Episode counts, local and on the Hub

```bash
scripts/dataset/sync.sh status
```

No held-out object in the data, and a report of what is recorded

```bash
scripts/tools/check_split.sh && scripts/tools/data_report.sh
```

Watch an episode (here 9)

```bash
scripts/dataset/view.sh pick_v2 9
```

### Run the sorting pipeline

Full pipeline on the arm: pick model, doors, video in `recordings/`, live view window (detections over the front camera, F11 fullscreen, emergency stop, screenshot, end session)

```bash
scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```

Same without the drop doors (items that cannot be sorted wait for your hand)

```bash
scripts/run/run_box_pipeline.sh --recording true --grasp policy --door none --display
```

The newest detector and pick model are used by default (a v2 pick model is told where the item is).

Diffusion Policy (the comparison pick model trained on `pick_v2`; if `.venv` was set up before `diffusion` was added, run `.venv/bin/pip install diffusers` or `make setup` first)

```bash
env GRASP_MODEL=cleany-ai/setupv3_diffusion_resized_pick_v2_20261204_2213 scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```

A different pick model than the newest, for one run (a Hub repo or a `pretrained_model` folder; here the
pilot of 2026-11-30)

```bash
env GRASP_MODEL=cleany-ai/setupv3_act_dino_pick_20261130_0210 scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```

A different detector, for one run (put the path of its `best.pt`)

```bash
env YOLO_MODEL=outputs/yolo/<job>/weights/best.pt scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```

No arm: simulated arm and doors on the front camera

```bash
scripts/run/run_box_pipeline.sh --recording false --dry-run --display
```

### Train and publish

Pick model on a Kaggle T4 (**v1 only**: it bundles `data/pick/episodes`; for v2 train on this machine), then download the result into `outputs/train/`

```bash
.venv/bin/python scripts/train/kaggle/launch.py
```

```bash
.venv/bin/python scripts/train/kaggle/fetch.py
```

Pick model on this machine (50k steps; `exit` + Enter saves and stops, `--resume` continues). `pick_v2` also gives ACT
the item's position relative to the drop centre (box and centre are stored raw, the difference is computed here)

```bash
scripts/train/train_act_dino.sh pick_v2
```

Upload the latest run to the Hub (`<setup>_act_dino_pick_v2_<time>`; `latest` finds it)

```bash
env POLICY=act_dino scripts/train/upload_model.sh pick_v2
```

Diffusion Policy comparison model on `pick_v2` (local, Kaggle T4, fetch and upload as `<setup>_diffusion_resized_pick_v2_<time>`)

```bash
scripts/train/train_diffusion.sh pick_v2
```

```bash
.venv/bin/python scripts/train/kaggle/launch.py --dataset pick_v2 --policy diffusion
.venv/bin/python scripts/train/kaggle/fetch.py cleany-pick-v2-diffusion
env POLICY=diffusion_resized scripts/train/upload_model.sh pick_v2
```

Retrain the item detector on the v2 box frames (result in `outputs/yolo/<job>/weights/best.pt`; upload it as
`<setup>_yolo_<time>`, [docs/yolo.md](docs/yolo.md))

```bash
env DATASET=pick_v2 scripts/yolo/train.sh
```

### Check the code

Tests (no arm needed)

```bash
.venv/bin/python -m pytest -q
```

### Arm, poses and cameras

Captured poses and whether they look right (no arm needed)

```bash
scripts/tools/capture_poses.sh --list
```

Capture the poses again (the follower follows the leader; Enter stores a pose)

```bash
scripts/tools/capture_poses.sh
```

Move the arm through every pose and back home (box empty)

```bash
scripts/tools/show_poses.sh walk
```

Teleoperate the follower with the leader arm

```bash
scripts/teleop/run_teleop.sh
```

Fix camera exposure and white balance after the light or a camera moved

```bash
scripts/tools/tune_cameras.sh
```

> [!note] Status
> The whole pipeline runs on the arm: on 2026-11-30 the pilot pick model
> (`setupv3_act_dino_pick_20261130_0210`, 32 episodes) grasped and sorted plastic bottles; it still misses on
> crushed cans. The pick dataset is being recorded towards the pilot's 60 episodes ([plan](docs/collection-plan.md)). The earlier open-table setup (setup v2, two ACT policies, one per
> material) is not part of this repository any more; its datasets and models stay on the
> [Hub](https://huggingface.co/cleany-ai) and in git history.

![lint](https://github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot/actions/workflows/lint.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-blue.svg)

## Demo

> [!note]
> The demo GIF of the full pipeline on the arm is not recorded yet: see
> [docs/recording-a-demo.md](docs/recording-a-demo.md). Until then, the setup:

![The v3 box: top camera and light, trash entry and tray with the drop-down mechanism, metal and plastic bins, follower arm with its wrist camera](assets/setup_v3_workspace_labeled.png)

*The item enters at the top, the front camera looks down at the tray, the arm lifts it to a bin, and doors
under the tray drop what cannot be sorted into a mixed bin.*

## Team

| Name | GitHub | Role |
|---|---|---|
| Yelyzaveta Bugir | [@lizabugirr](https://github.com/lizabugirr) | YOLO (data, labelling, training, evaluation), ACT training and publishing, sorting pipeline, repository |
| Nazar Pasichnyk | [@dark-neonus](https://github.com/dark-neonus) | Setup and electronics, cameras, dataset recording tools, ACT training tools, pipeline visualisation |

## Problem and motivation

Sorting household trash by material is repetitive work that recycling depends on, and the
items are messy: crushed cans, transparent bottles, caps, odd plastic parts, each lying in a
different pose. A fixed, hand-programmed pick motion does not cope with that variety, but a
policy learned from a few dozen human demonstrations might. The project asks whether a cheap
6-DoF arm (SO-101) plus a laptop GPU can learn to pick one item at a time, with a vision model
deciding where it goes and everything else scripted, so that only two models have to be right.

## Data

Recorded by us on the arm, in the box (no external data in the final models). The **pick dataset**
(hover pose to item lifted, all materials) is recorded with `scripts/dataset/record_pick.sh` and kept as two
private Hub repos, laid out the same way locally under `data/pick/`:

| Repo | Local | Contents |
|---|---|---|
| [`cleany-ai/cleany_pick`](https://huggingface.co/datasets/cleany-ai/cleany_pick) (private) | `data/pick/episodes/` | LeRobot episodes: front and wrist camera, normalised joint positions, velocity / current / load / temperature / voltage, the item's DINO embedding and box; task = material. **6 test episodes so far**; the real collection ([plan](docs/collection-plan.md): 23 / 22 / 15 episodes for the pilot, then 90 / 90 / 60 metal / plastic / other) has not started |
| [`cleany-ai/cleany_pick_items`](https://huggingface.co/datasets/cleany-ai/cleany_pick_items) (private) | `data/pick/items/` | `records.jsonl` (each record's `item_id`), `registry/` (the [object library](objects/README.md) and its train/test split), `crops/` for the DINO gallery, `yolo/` labelled frames |

The train/test split is by item design ([objects/](objects/README.md): `train/` is shown in the recorder's object library and must be chosen for every record, `test/` is held out): held-out items are refused by the recorder and checked by `scripts/tools/check_split.sh`.
What is recorded and what ACT trains on: [docs/pick-dataset.md](docs/pick-dataset.md).

## Approach

### Box pipeline

![The state machine of the box pipeline, split by the model that does the work](assets/box_pipeline_workflow.png)

- **See and decide.** The front camera is compared with a photo of the empty tray; when something
  changed and sits still, YOLO26n draws a box around every item (its class is ignored) and DINOv3
  embeds each crop. The material is the class of the nearest crops in a gallery built in the box;
  an item that is not clearly one of them is `other`. A wrong bin is worse than the mixed bin.
- **Pick.** One pick model (ACT with a frozen DINO encoder, `act_dino`) grasps the item from the
  `hover` pose. A grasp check (fingers blocked by the item, arm lifted) decides if it worked.
- **Place.** No model: scripted moves between poses captured by hand (`home`, `hover`, `transit`,
  `metal_bin`, `plastic_bin`) with a trapezoidal speed profile, a slip check while carrying, the
  ESP32 doors for `other` items, and a red emergency stop that releases the torque.

## Quick start

```bash
git clone https://github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot && cd Cleany_AI_Trash_Sorting_Robot
make setup                    # system packages, .venv (Python 3.12, LeRobot, YOLO, DINO), dev tools; needs sudo
.venv/bin/hf auth login       # account in the cleany-ai organization (the pick datasets are private)
```

No arm needed (a simulated arm and door, the front camera or a recorded video):

```bash
scripts/run/run_box_pipeline.sh --recording false --dry-run --display
scripts/tools/capture_poses.sh --list      # which poses are captured and whether they look right
scripts/tools/check_split.sh               # no held-out item in the pick data
```

With the hardware plugged in (follower and leader arms, front and wrist cameras, ESP32 doors for the drop):

```bash
scripts/tools/capture_poses.sh             # once per setup: the arm's named poses
scripts/dataset/record_pick.sh             # record the pick dataset (v2), with a panel
scripts/run/run_box_pipeline.sh --recording true --grasp policy --display   # the box pipeline with the pick model
```

Everything is in [Commands](#commands) below.

## Documentation

| Guide | What it covers |
|---|---|
| [docs/scripts.md](docs/scripts.md) | Every script in `scripts/` |
| [docs/cameras.md](docs/cameras.md) | Camera settings and recording performance |
| [docs/training.md](docs/training.md) | Training the pick model, resuming, sharing models |
| [docs/box-pipeline.md](docs/box-pipeline.md) | The final box pipeline: DINO classifier, one grasp model, scripted moves, doors; poses, gallery, running |
| [docs/pick-dataset.md](docs/pick-dataset.md) | The pick dataset: what is recorded, the recorder panel step by step, labelling, Hub layout |
| [docs/collection-plan.md](docs/collection-plan.md) | How much data of which items, the train/test split by item design, the tools |
| [docs/motion.md](docs/motion.md) | Scripted arm moves: acceleration ramps, approach paths, what was measured |
| [docs/yolo.md](docs/yolo.md) | Using and retraining the detector, labelling new frames |
| [docs/cloud-storage.md](docs/cloud-storage.md) | Hugging Face Hub setup, dataset sync, team rules |
| [electronics/ELECTRONICS.md](electronics/ELECTRONICS.md) | Hardware and power supply |

## Repository structure

```
.
├── scripts/              # all code, by task: setup/ calibration/ teleop/ dataset/ train/ run/ yolo/ tools/,
│                         #   shared config/ (ports, cameras, datasets) and common/ (helpers)
├── config/               # default.yaml (models, datasets), box_pipeline.yaml (trigger, classifier, motion, doors),
│                         #   pick_recording.yaml (recorder), poses.yaml (captured poses), item_labels.yaml
├── tests/                # pytest: state machine, recorder, classifier, poses, motion, config
├── data/                 # datasets NOT committed; data/pick/{episodes,items,sheets}: the pick dataset; data/archive/: older setups
├── models/               # weights NOT committed; models/README.md (Hub instructions) IS
├── objects/              # the object library: train/<id>/ and test/<id>/ (picture + item.yaml), objects/README.md
├── docs/                 # guides, CONTRIBUTING.md, proposal/, poster/, slides/
├── calibration/          # arm calibration, shared by everyone using the same arms
├── electronics/          # wiring and power
├── assets/               # photos of the setup
└── .github/workflows/    # lint.yml
```

Generated and git-ignored: `outputs/` (training runs), `recordings/` (runs on the arm),
`logs/` (pipeline events), `yolo/` (frames, YOLO datasets, Label Studio).

## Reproducibility

- **Models and data**: `config/default.yaml` names the datasets and models. The detector and pick model are
  `latest`; to reproduce a run, write the repo ids it printed into the configs.
- **Versions**: Python 3.12; `requirements.txt` pins the packages (LeRobot 0.6.1, PyTorch 2.11 + CUDA 12.8,
  Ultralytics 8.4.178, transformers for DINO).
- **Seeds**: LeRobot ACT training uses seed 1000 (recorded in each model's `train_config.json`); YOLO trains
  with Ultralytics' default seed 0 in deterministic mode.
- **Hardware tested on**: Ubuntu 26.04, NVIDIA RTX 2050 (4 GB); the DINO pick model trains at about 0.8 s per
  step there.
- **What cannot be re-run from git alone**: anything on the arm. It depends on the physical setup (box, camera
  positions, lighting, calibration, captured poses), which is why every model name carries the setup name
  (`setupv3_…`).

## Commands

All scripts can be run from any directory. Details of each: [docs/scripts.md](docs/scripts.md).

### Set up the box (once per setup)

```bash
make setup                                 # system packages, .venv, LeRobot, YOLO, transformers (DINO)
scripts/calibration/calibrate_follower.sh  # and calibrate_leader.sh
scripts/tools/tune_cameras.sh              # lock exposure / white balance to the box light
scripts/tools/capture_poses.sh             # a live panel; --hand: torque off, move the follower by hand; --list: check them
scripts/tools/show_poses.sh walk           # the arm visits every pose: the first real test (--dry-run without the arm)
```

DINOv3 is a gated model: accept its licence on the Hub and run `hf auth login`, otherwise DINOv2 is used with a warning.

### Record the pick dataset

```bash
scripts/dataset/sync.sh pull pick_v2       # the shared copy (skip for the first session)
scripts/dataset/record_pick.sh             # panel: both cameras live, item picker, progress against the targets
scripts/tools/contact_sheet.sh             # after a session: one image of every record's crop, to check them
scripts/tools/check_split.sh               # fails if a held-out item got into the data
scripts/tools/data_report.sh               # docs/reports/data_<date>.md: records per object, to commit next to a model
scripts/dataset/sync.sh push pick_v2       # cleany_pick_v2 (episodes) + cleany_pick_v2_items (records, registry, crops, YOLO frames, start frames)
                                           # + cleany_pick_v2_test (the TEST objects' pictures, data/pick_v2/test_images)
                                           # (pick: the v1 dataset of 2026-11, frozen)
```

Options: `--door none` (no drop mechanism: empty the tray by hand), `--max-velocity`, `--acceleration`,
`--max-step`. Each episode starts at a chosen **start position** (the panel's drawing; slideshow walks through them; its first frame is
kept as the object's picture there) and stores the item's raw YOLO box and the drop centre. **Record image** (I) takes a TEST object's pictures. The panel's buttons are Metal (M), Plastic (P), **Pick other** (G, a pick episode) and Save other (O, picture only);
Space / Esc / Backspace start, cancel and discard; the red button is the emergency stop; **S** takes a
screenshot of both cameras. The script drives the leader's gripper too (`start.drive_leader_gripper: true`, needs a 7.4 V servo there): every episode
starts with the gripper about closed, as the pipeline starts the pick model (`grasp.policy_start_gripper`). Step by step and what the panel shows: [docs/pick-dataset.md](docs/pick-dataset.md).

### How the training and comparison pipeline works: docs/training_pipeline.html

[docs/training_pipeline.html](docs/training_pipeline.html) (open it in a browser) explains the next training round, all on Kaggle: dataset v2 with
augmentation, YOLO vs a transformer detector (RT-DETR), YOLO vs DINO vs a fine-tuned ViT as the material classifier, 5-fold cross-validation
by object, and the held-out test objects that no model sees in training. Commands: [docs/training.md](docs/training.md).

### How the pipeline works: pipeline.html

[pipeline.html](pipeline.html) (open it in a browser, one self-contained file) is the explorable picture of the whole pipeline: every
block (cameras, tray-change detector, YOLO, DINO + gallery, state machine, ACT, arm, grasp check, doors, and how the models are
trained) with its parameters, its input and output, and what it does to a real v2 example: YOLO's boxes, the crop DINO gets
and what it sees in it, the item's position relative to the drop mechanism, and ACT's 45-step plan drawn over the camera.
Zoom and drag, click a picture to see it full size, unfold architectures with the buttons under a block. Rebuild it after new
data or models: `python scripts/tools/build_pipeline_page.py` (it runs the cached models on the recorded examples).

### Run the box pipeline

```bash
scripts/tools/build_gallery.sh --crops data/pick_v2/items/crops   # DINO gallery from the recorded crops; prints how far to set max_distance
scripts/run/run_box_pipeline.sh --recording false --dry-run --display             # simulated arm and door
scripts/run/run_box_pipeline.sh --recording true --display                        # on the arm, scripted grasp (needs the tray_low pose)
GRASP_MODEL=cleany-ai/<pick model> scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
scripts/train/train_act_dino.sh pick_v2 --steps=2000                             # the pick model, smoke test (needs the v2 dataset)
```

`--recording true|false` is required; `--door none` without the doors. Stop with `exit` + Enter or Ctrl+C: the arm goes
home first. Every event is logged to `logs/pipeline/box_<timestamp>.jsonl`. Tuning (tray region, gallery thresholds,
speeds, `motion.ramp_s`): [docs/box-pipeline.md](docs/box-pipeline.md), [docs/motion.md](docs/motion.md).

### Tools

| Command | What it does |
|---|---|
| `scripts/tools/capture_poses.sh [--hand \| --list \| --migrate]` | Capture, check and list the arm's named poses |
| `scripts/tools/show_poses.sh walk \| slideshow \| go <pose>` | Move the arm through the poses |
| `scripts/tools/contact_sheet.sh [--session S] [--items]` | Contact sheets of a session's crops, to check items |
| `python scripts/tools/draw_objects.py` | Draw the object library's boxes on the setup photos (train green, test red) |
| `scripts/tools/check_split.sh` | Verify the train/test split by item design |
| `scripts/tools/data_report.sh [--name N]` | Markdown report of the data collected (`docs/reports/`), with places for the model and its test results |
| `scripts/tools/build_gallery.sh --crops DIR` | Build the DINO gallery and print the held-out evaluation |
| `scripts/dataset/view.sh <dataset dir> [episode]` | Browse an episode (both cameras, joints, actions) in Rerun |
| `scripts/dataset/sync.sh status \| push \| pull [pick_v2]` | Sync datasets with the Hub (`pick_v2` = its episodes, items and TEST pictures repos; `pick` = the v1 pair) |
| `scripts/tools/tune_cameras.sh`, `preview_augmentation.sh` | Cameras and augmentation helpers |

To look at the parquet files of a dataset, a desktop viewer such as [Tad](https://github.com/antonycourtney/tad)
works well; `scripts/dataset/view.sh` shows an episode with its videos.

## YOLO detector

YOLO draws a box around every item on the tray in the front-camera image; the box pipeline uses the boxes only
(DINO decides the material). The current weights (`cleany-ai/setupv2_yolo_20261020_2008`) were trained on the old
setup and are to be retrained on the box's own frames (`data/pick_v2/items/yolo`, `DATASET=pick_v2 scripts/yolo/train.sh`). Using it, retraining it and labelling
new frames: [docs/yolo.md](docs/yolo.md).

## Training the pick model

```bash
scripts/dataset/sync.sh pull pick_v2
scripts/train/train_act_dino.sh pick_v2 --steps=2000  # smoke test
scripts/train/train_act_dino.sh pick_v2               # 50k steps: start positions, the model is told where the item is
POLICY=act_dino scripts/train/upload_model.sh pick_v2 # to cleany-ai/setupv3_act_dino_pick_v2_<time>
```

(`pick` is the v1 dataset, `scripts/train/train_act_dino.sh pick` trains the v1 model on it.)

Resuming, augmentation and sharing: [docs/training.md](docs/training.md). What the model sees and why:
[docs/box-pipeline.md](docs/box-pipeline.md#pick-model-act-with-a-dino-encoder).

## Storing datasets in the cloud

### Recommended: private Hugging Face Hub dataset repos

| Option                      | Fit for LeRobot data | Versioning           | Cost / limits          |
| --------------------------- | -------------------- | -------------------- | ---------------------- |
| **Hugging Face Hub**        | Native: training and the dataset viewer load it directly by repo id | Every push is a commit; roll back to any revision | Free private storage up to a quota per account/org |
| Google Drive (via `rclone`) | Plain files only     | None, files are overwritten | Free 15 GB per account |
| S3 / Cloudflare R2          | Plain files only     | Optional bucket versioning | Pay per GB          |
| DVC on top of git           | Plain files only     | Full, tied to git commits | Needs a storage backend anyway |

The Hub is the format LeRobot already uses, so nothing has to be converted: the same repo
can be pulled on any machine (for example a bigger GPU for training) or opened in the
online LeRobot dataset visualizer. Each `push` is a git commit, so a bad upload can be
undone. A LeRobot dataset is a few hundred files (parquet tables + MP4 videos), which suits
the Hub's git/Xet storage much better than Drive.

### One-time setup

1. Create a Hugging Face organization (default name `cleany-ai`; set another in
   `scripts/config/datasets.sh` or via `HF_NAMESPACE=...`) and add the team members.
2. Create an access token with **write** permission at
   https://huggingface.co/settings/tokens and log in on every machine:

   ```bash
   .venv/bin/hf auth login
   ```

Repos are created on the first push, always **private**.

### Sync commands

```bash
scripts/dataset/sync.sh status              # episode and record counts, local vs Hub
scripts/dataset/sync.sh push pick_v2        # upload local → Hub, only new and changed files (cleany_pick_v2 + _items + _test; or Publish in the recorder)
scripts/dataset/sync.sh pull pick_v2        # download Hub → local
```

- `push` uploads the local dataset and makes the Hub copy match it exactly, including
  episodes deleted locally. It refuses if the Hub has more episodes than the local copy.
- `pull` replaces the local copy with the Hub one, keeping the old one in
  `data/pick/episodes.before_pull/`. It refuses if the local copy has more episodes.
- Add `--force` to skip the episode-count check, e.g. to push after deleting episodes:
  `scripts/dataset/sync.sh push pick_v2 --force`.

### Team rules

- **Pull before you record, push right after.** The Hub copy is the shared truth.
- **One person records a given model at a time.** LeRobot datasets cannot be merged by
  syncing; two people appending to the same dataset in parallel would overwrite each
  other's episodes. To record the same model on two machines in parallel, the second
  machine pushes to a personal namespace instead
  (`HF_NAMESPACE=<your-user> scripts/dataset/sync.sh push pick`), and the two datasets
  are merged afterwards with `lerobot-edit-dataset --operation.type=merge`.
- Trained models are shared as Hub **model** repos, see
  [docs/training.md](docs/training.md#sharing-trained-models).
