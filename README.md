# 🤖 Cleany: AI trash sorting robot

An SO-101 robot arm in a closed box that takes an item from a tray, decides whether it is **metal**,
**plastic** or something else, and puts it into the matching bin (or lets the trap doors drop it into a
mixed bin). Models only say *what an item is* (YOLO26n boxes + DINOv3 CLS linear probe) and *grasp it* (one pick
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

Pick model on a Kaggle T4 (`pick_v2` with `--dataset pick_v2 --policy act_dino`, or `pick` v1 by default), then download the result into `outputs/train/`

```bash
.venv/bin/python scripts/train/kaggle/launch.py --dataset pick_v2 --policy act_dino
```

```bash
.venv/bin/python scripts/train/kaggle/fetch.py cleany-pick-v2-act-dino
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
> **Full system complete & evaluated on hardware (2026-12-15):** 376 pick episodes (64 650 frames, 12 training
> items, 281 lifted) + 318 fully labelled held-out test pictures (8 unseen objects including `other`) are synced
> on the [Hub](https://huggingface.co/cleany-ai). The latest models are trained and published:
> **YOLO26n** (`setupv3_yolo_20261215_0700`, test `mAP50 = 0.945` at `3.6 ms`), **DINOv3 ViT-B CLS + L2
> Linear Probe** (`setupv3_dino_gallery_20261215`, test `83.3%` accuracy, `0.0–0.6%` wrong bin, `98.1–100%`
> `other` kept out), **ACT-DINO** on all 376 v2 episodes (`setupv3_act_dino_pick_v2_20261215_0706`, 50k steps),
> and **Diffusion Policy** (`setupv3_diffusion_resized_pick_v2_20261204_2213`, 14k steps).
> On the physical SO-101 arm, **ACT-DINO** beat **Diffusion Policy** (which moved jerkily due to 100 DDPM steps
> per chunk without temporal ensembling, ResNet18 from scratch, no item-box conditioning, and 14k steps). Across
> **5 live runs (57 items/scenes, 64 ACT cycles)**, the full pipeline achieved **98% safe decisions (56/57)**,
> **9/10 (90%)** end-to-end on the clean baseline run (6/6 grasps, 0 wrong bin), and **61% (35/57)** end-to-end
> overall including multi-item stress tests ([full report](run_reports/analysis_2026-12-15_act_runs/analysis.md)).
> The earlier open-table setup (setup v2) remains on the Hub and in git history.

![lint](https://github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot/actions/workflows/lint.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-blue.svg)

## Demo

- **Promo video (first cut, live runs + 3D box renders):** [docs/videos/build/export/promo_nomusic.mp4](docs/videos/build/export/promo_nomusic.mp4) (scripts, Remotion project & narration: [docs/videos/README.md](docs/videos/README.md))
- **Live on-arm stills:** [grasping a can](docs/videos/stills/run1_grasp_can.jpg) · [carrying to the metal bin](docs/videos/stills/run1_carry_can.jpg) · [trap doors dropping an `other` item](docs/videos/stills/run1_doors_drop_ball.jpg) · [full 5-run frame sheets](run_reports/analysis_2026-12-15_act_runs/analysis.md)

![The v3 box: top camera and light, trash entry and tray with the drop-down mechanism, metal and plastic bins, follower arm with its wrist camera](assets/setup_v3_workspace_labeled.png)

*The item enters at the top, the front camera looks down at the tray, the arm lifts it to a bin, and doors
under the tray drop what cannot be sorted into a mixed bin.*

## Team and contribution statement

| Name | GitHub | Role |
|---|---|---|
| Yelyzaveta Bugir | [@lizabugirr](https://github.com/lizabugirr) | YOLO detector (data audit, relabelling, training, evaluation), DINOv3 Linear Probe classifier upgrade, Kaggle training & Hub publishing (ACT-DINO, Diffusion Policy, YOLO, gallery), model comparison, repository |
| Nazar Pasichnyk | [@dark-neonus](https://github.com/dark-neonus) | Physical box, electronics (ESP32 doors) and cameras, recorder panel and dataset/Hub sync tooling, scripted motion & state machine, ACT training tools, interactive visualisations (`pipeline.html`, `training_pipeline.html`), poster & slides |

**Contribution statement:**
- **Yelyzaveta Bugir** owned the vision detection and classification benchmarks and cloud training loop: auditing and fixing 29 training YOLO bounding boxes, labelling all 151 previously unlabelled held-out test pictures (318/318 verified), running and fetching the 5-fold GroupCV + held-out Kaggle comparisons (`YOLO26n` vs `RT-DETR-L`, `YOLO-cls` vs `DINOv3` vs `ViT-B`), designing and implementing the `DINOv3 ViT-B CLS + L2 Linear Probe` upgrade (`dino_classifier.py`, `build_gallery.py`), adding Diffusion Policy training/upload support, and publishing the trained `ACT-DINO`, `Diffusion Policy`, `YOLO26n`, and `gallery.npz` artefacts to Hugging Face.
- **Nazar Pasichnyk** designed and built the v3 sorting box, lighting, dual-camera mount and ESP32 trap-door electronics; implemented the `pick_v2` recorder panel, start-position protocol, object library, incremental Hub sync, scripted trapezoidal motion and box state machine; set up the Kaggle comparison runner, carried out and documented the 5-run live hardware evaluation (`run_reports/`), and created the interactive pipeline explorer, A2 poster, final-defence slides, and Remotion promo/explainer video project (`docs/videos/`).
- **Joint work:** problem formulation, recording teleoperated pick demonstrations and test photos in the box, error analysis, midterm/final presentations, and code review.

## Problem and motivation

Sorting household trash by material is repetitive work that recycling depends on, and the
items are messy: crushed cans, transparent bottles, caps, odd plastic parts, each lying in a
different pose. A fixed, hand-programmed pick motion does not cope with that variety, but a
policy learned from a few dozen human demonstrations might. The project asks whether a cheap
6-DoF arm (SO-101) plus a laptop GPU can learn to pick one item at a time, with a vision model
deciding where it goes and everything else scripted, so that only two models have to be right.

## Data

Recorded by us on the arm, in the box (no external data in the deployed models; 2 234 photos from Kaggle
*Garbage Classification* are used only as a training-side ablation in the classifier comparison). Full data
card: [data/README.md](data/README.md).

| Repo | Local | Contents |
|---|---|---|
| [`cleany-ai/cleany_pick_v2`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2) (private) | `data/pick_v2/episodes/` | **376 pick episodes** (64 650 frames at 30 fps, 281 lifted; 2–15 Dec 2026) across 12 training items and 68 fixed start positions (+ freestyle): front & wrist cameras, joint positions, motor telemetry, DINO embedding, raw item box and drop centre |
| [`cleany-ai/cleany_pick_v2_items`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2_items) (private) | `data/pick_v2/items/` | 376 `records.jsonl` entries (85 metal, 168 plastic, 123 other), object registry snapshot, crops, **407 verified YOLO frames** (29 boxes audited & fixed), start frames |
| [`cleany-ai/cleany_pick_v2_test`](https://huggingface.co/datasets/cleany-ai/cleany_pick_v2_test) (private) | `data/pick_v2/test_images/` | **318 held-out test pictures** of **8 never-seen objects** (136 metal, 78 plastic, 104 other), all 318 box-labelled (`.txt`) and verified; never used in training |
| [`cleany-ai/cleany_pick`](https://huggingface.co/datasets/cleany-ai/cleany_pick) & [`cleany_pick_items`](https://huggingface.co/datasets/cleany-ai/cleany_pick_items) (private, frozen v1) | `data/pick/` | Earlier v1 box dataset (Nov 2026): **83 episodes** (20 items, 57 lifted) and **105 YOLO frames** — combined with v2 for 512 total detector frames (463 item + 49 empty) across 35 training objects |

The train/test split is strictly by item design ([objects/](objects/README.md): **71** objects in `train/`,
**16** held-out objects in `test/`): held-out items are refused by the recorder for episodes and checked by
`scripts/tools/check_split.sh`. What is recorded and what ACT trains on: [docs/pick-dataset.md](docs/pick-dataset.md).

## Approach

### Box pipeline

![The state machine of the box pipeline, split by the model that does the work](assets/box_pipeline_workflow.png)

- **See and decide.** The front camera is compared with a photo of the empty tray; when something
  changed and sits still, YOLO26n draws a box around every item (one class `item`; material is ignored)
  and frozen **DINOv3 ViT-B** extracts the CLS token of each tight crop (`crop_pad=0.05`). An
  **L2-regularised linear probe** trained on our box crops predicts `metal` / `plastic` / `other` in pure
  NumPy; any item with top-class probability below `min_confidence` (`0.60`) is routed to `other` (older
  galleries without probe weights fall back to k-NN). A wrong bin is worse than the mixed bin.
- **Pick.** One pick model (ACT with a frozen DINO encoder, `act_dino`, or Diffusion Policy for comparison)
  grasps the item from the `hover` pose using front/wrist images, arm state, and the item's offset to the
  drop centre. A grasp check (fingers blocked by the item, arm lifted) decides if it worked.
- **Place.** No model: scripted moves between poses captured by hand (`home`, `hover`, `transit`,
  `metal_bin`, `plastic_bin`) with a trapezoidal speed profile, a slip check while carrying, the
  ESP32 doors for `other` items (and after 3 failed grasps), and a red emergency stop that releases torque.

## Results

All vision benchmarks use **5-fold `StratifiedGroupKFold` by object** (an object never appears in both train
and validation folds; fixed seed 0; last-epoch weights) and a **318-image held-out test set of 8 never-seen
objects** (136 metal, 78 plastic, 104 other). Interactive report: [docs/training_pipeline.html](docs/training_pipeline.html),
summary sheet: [outputs/results/results_overview.png](outputs/results/results_overview.png), raw numbers:
`outputs/compare/results.json`.

### Item detector (1 class: `item`, 512 train frames + 318 held-out test images)

| Model | 5-fold CV mAP50 | Test mAP50 | Test Precision / Recall | Latency (T4) | Params |
|---|---|---|---|---|---|
| **YOLO26n** (deployed) | **0.982 ± 0.013** | **0.945** | 0.955 / 0.940 | **3.6 ms** | **2.5 M** |
| RT-DETR-L | 0.974 ± 0.017 | 0.943 | 0.964 / 0.947 | 43.9 ms | 32.8 M |

YOLO26n matches or beats RT-DETR-L on both CV and held-out test while running **12× faster** with **13× fewer
parameters**, leaving GPU memory free for the grasp policy on a 4 GB laptop GPU.

### Material classifier (463 train crops / 35 objects in 5-fold CV; 318 held-out test images / 8 objects)

Our key safety metric is **wrong bin** (putting metal into plastic, plastic into metal, or `other` into a
recycling bin) alongside **other kept out** (routing non-recyclables to the mixed bin).

| Model | Data | CV Acc | CV Wrong bin | Test Acc | Test Sorted right | Test Wrong bin | Test `other` kept out |
|---|---|---|---|---|---|---|---|
| **DINOv3 ViT-B CLS + Linear Probe** (`C=3.0`, `p≥0.55`) | own only | **86.8%** | **1.1%** | **83.3%** | **76.2%** | **0.6%** | **98.1%** |
| **DINOv3 ViT-B CLS + Linear Probe** (conservative `p≥0.65`) | own only | 82.7% | **0.6%** | 82.4% | 73.8% | **0.0%** | **100.0%** |
| DINOv3 ViT-B + k-NN (previous baseline) | own only | 71.9% | 5.4% | 80.2% | 72.4% | 1.9% | 96.2% |
| Fine-tuned ViT-B | own only | 82.9% | 12.1% | 70.8% | 65.9% | 11.3% | 80.8% |
| Fine-tuned ViT-B | + 2.2k Kaggle | 92.4% | 3.0% | 80.8% | 82.7% | 9.1% | 76.9% |
| YOLO26n-cls | own only | 74.9% | 18.4% | 61.9% | 59.8% | 17.3% | 66.3% |
| YOLO26n-cls | + 2.2k Kaggle | 66.7% | 21.8% | 71.7% | 72.4% | 15.7% | 70.2% |

In leave-one-object-out evaluation across 33 object groups (463 crops), the deployed probe
(`min_confidence=0.60`, `crop_pad=0.05`) achieves **72.4% sorted right, 0.0% wrong bin, and 144/155 (92.9%)
`other` kept out**. The main held-out recall gap is a bare steel hex key (`m-hex-key-m10`), which differs
visually from painted drink cans in training and is safely sent to `other` rather than plastic.

### Published models (`cleany-ai` on Hugging Face) and on-arm status

| Role | Hub repo | Training summary |
|---|---|---|
| Item detector | [`cleany-ai/setupv3_yolo_20261215_0700`](https://huggingface.co/cleany-ai/setupv3_yolo_20261215_0700) | YOLO26n, 512 clean frames (`pick` + `pick_v2`), 60 epochs |
| Material classifier | [`cleany-ai/setupv3_dino_gallery_20261215`](https://huggingface.co/cleany-ai/setupv3_dino_gallery_20261215) | DINOv3 ViT-B CLS gallery (463 crops) + L2 Linear Probe (`C=3.0`) |
| Grasp policy (primary) | [`cleany-ai/setupv3_act_dino_pick_v2_20261215_0706`](https://huggingface.co/cleany-ai/setupv3_act_dino_pick_v2_20261215_0706) | ACT + frozen DINOv3, 376 v2 episodes, 50 000 steps (Kaggle T4) |
| Grasp policy (comparison) | [`cleany-ai/setupv3_diffusion_resized_pick_v2_20261204_2213`](https://huggingface.co/cleany-ai/setupv3_diffusion_resized_pick_v2_20261204_2213) | Diffusion Policy (`diffusion_resized`), `pick_v2`, 14 000 steps |

### Live on-arm evaluation (2026-12-15, 5 runs, 57 items/scenes, 64 ACT cycles)

Full frame-by-frame review, per-item S/F tables, and failure analysis:
[run_reports/analysis_2026-12-15_act_runs/analysis.md](run_reports/analysis_2026-12-15_act_runs/analysis.md).

| Metric | Result | Rate | Notes |
|---|---|---|---|
| **Classification right** | 47 / 57 | **82%** | 15/15 (100%) on seen objects; 32/42 (76%) on unseen |
| **Classification right or safe** (`→ mixed`) | 56 / 57 | **98%** | Only 1 wrong class (never reached a bin) |
| **Clean baseline run (Run 1)** | 9 / 10 right bin | **90%** | 6/6 (100%) ACT grasps, 0 wrong bin |
| **Single item end-to-end right bin** | 30 / 40 | **75%** | Single-item non-cap grasp success: **19/27 (70%)** |
| **All 5 runs end-to-end right bin** | 35 / 57 | **61%** | 19/57 (33%) safe miss → mixed; 2 multi-item scenes (4%) wrong bin (sock carried with can) |
| **ACT grasps by scene difficulty** | 27 / 64 | **42%** | One item (non-cap): **18/19 (95%)** · two apart: 6/9 · pile/stacked: 3/14 · bottle caps: 0/16 |

**ACT-DINO vs Diffusion Policy on the physical arm:** on the v3 arm, **Diffusion Policy (`diffusion_resized`)**
moved jerkily and grasped noticeably worse than **ACT-DINO** — 100 sequential DDPM denoising steps per 32-action
chunk without temporal ensembling cause visible pauses and jumps on a 4 GB laptop GPU, compounded by training
ResNet18 from scratch without item-position conditioning and stopping at 14k steps. **ACT-DINO** (single-pass
transformer with temporal ensembling, frozen DINOv3, and `item_box` offset, 50k steps on 376 episodes) is
therefore our deployed pick policy. Earlier open-table midterm ACT achieved 9/10 (plastic) and 8/10 (metal).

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
| [run_reports/analysis_2026-12-15_act_runs/analysis.md](run_reports/analysis_2026-12-15_act_runs/analysis.md) | 5-run live on-arm ACT evaluation (57 items, 64 cycles, S/F tables, failure sheets) |
| [docs/videos/README.md](docs/videos/README.md) | Promo and explainer video scripts, Remotion motion project, 3D renders |
| [electronics/ELECTRONICS.md](electronics/ELECTRONICS.md) | Hardware and power supply |

## Repository structure

```
.
├── scripts/              # all code, by task: setup/ calibration/ teleop/ dataset/ train/ run/ yolo/ tools/,
│                         #   shared config/ (ports, cameras, datasets) and common/ (helpers)
├── config/               # default.yaml (models, datasets), box_pipeline.yaml (trigger, classifier, motion, doors),
│                         #   pick_recording.yaml (recorder), poses.yaml (captured poses), item_labels.yaml
├── tests/                # pytest: state machine, recorder, classifier, poses, motion, config
├── data/                 # datasets NOT committed; data/pick_v2/{episodes,items,test_images} & data/pick/; data/README.md IS committed
├── models/               # weights NOT committed; models/README.md (Hub instructions) IS
├── objects/              # the object library: train/<id>/ and test/<id>/ (picture + item.yaml), objects/README.md
├── docs/                 # guides, CONTRIBUTING.md, proposal/, poster/, slides/, videos/
├── run_reports/          # live on-arm run evaluations (analysis_2026-12-15_act_runs/)
├── outputs/results/      # committed evaluation summary sheets & per-object YOLO result plots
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
- **Seeds**: LeRobot ACT and Diffusion training use seed 1000 (recorded in each model's `train_config.json`);
  YOLO and the 5-fold Kaggle comparison (`scripts/train/kaggle/launch_compare.py`) use fixed seed 0 in
  deterministic mode; the DINOv3 linear probe (`fit_probe`) solves a strictly convex L2-regularised objective
  with deterministic L-BFGS.
- **Offline verification**: `.venv/bin/python -m pytest -q` runs 65+ unit tests covering the state machine,
  classifier (both linear probe and k-NN), recorder, poses, motion, config, and dataset sync without hardware.
- **Hardware tested on**: Ubuntu 26.04, NVIDIA RTX 2050 (4 GB) for local inference/recording; Kaggle T4 GPU
  (16 GB) for `ACT-DINO`, `Diffusion Policy`, and 5-fold detector/classifier comparisons.
- **What cannot be re-run from git alone**: anything on the arm. It depends on the physical setup (box, camera
  positions, lighting, calibration, captured poses), which is why every model name carries the setup name
  (`setupv3_…`).

## AI usage

In line with the course policy and [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md):

- **Tools used:** Claude Code and Antigravity (Gemini) coding assistants were used during development.
- **What was AI-assisted:** scaffolding and refactoring utility scripts (Kaggle launch/fetch helpers, dataset
  sync, gallery/probe evaluation scripts, YOLO box-audit grid generator), writing unit tests, debugging
  dependency/environment issues, and drafting documentation and HTML visualisations/slides.
- **What remained human-owned:** problem formulation, mechanical/electrical build of the v3 sorting box,
  recording all 459 teleoperated demonstrations and 318 held-out test pictures, manual visual audit and
  verification of YOLO bounding boxes, experimental protocol and object-level split discipline, model/metric
  selection, error analysis, and line-by-line review of all code before committing. All team members can
  explain every architectural decision and component in the repository.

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
scripts/tools/build_gallery.sh --yolo-frames data/pick/items/yolo --yolo-frames data/pick_v2/items/yolo --augment 0  # DINO gallery + linear probe; prints held-out eval per min_confidence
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

YOLO26n draws a box around every item on the tray in the front-camera image; the box pipeline uses the boxes
only (DINOv3 decides the material). The deployed weights
([`cleany-ai/setupv3_yolo_20261215_0700`](https://huggingface.co/cleany-ai/setupv3_yolo_20261215_0700),
loaded automatically via `yolo: latest`) were trained for 60 epochs on 512 clean box frames
(`data/pick/items/yolo` + `data/pick_v2/items/yolo`, 463 item + 49 empty frames) and achieve `mAP50 = 0.982`
(5-fold CV) and `0.945` on 318 held-out test pictures at `3.6 ms`. Using it, retraining it, and labelling new
frames: [docs/yolo.md](docs/yolo.md).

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
