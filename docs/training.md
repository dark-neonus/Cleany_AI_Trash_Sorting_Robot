# Training and sharing models

Part of the [Cleany README](../README.md).

## Training the pick model

The box pipeline's pick model is ACT with a frozen DINO image encoder (`act_dino`,
[box-pipeline.md](box-pipeline.md#pick-model-act-with-a-dino-encoder)), trained on the pick dataset
(`cleany-ai/cleany_pick`, what it holds: [pick-dataset.md](pick-dataset.md)):

```bash
scripts/dataset/sync.sh pull pick                 # the shared copy
scripts/train/train_act_dino.sh pick --steps=2000 # smoke test
scripts/train/train_act_dino.sh pick              # full run (50k steps)
scripts/train/train_act.sh pick                   # the same with ACT's ResNet-18 (100k steps)
```

Checkpoints go to `outputs/train/<policy>_pick_<timestamp>/checkpoints/`, every 5000 steps
(`SAVE_FREQ=2500` to save more often; each checkpoint is ~0.6 GB).

**To stop early, type `exit` and press Enter** in the training terminal: the step in progress
finishes, a checkpoint of exactly that step is saved (e.g. `checkpoints/054321`) and training
ends. Ctrl+C instead stops immediately and loses everything since the last checkpoint.

Every run starts from scratch in a new folder. To **continue** a stopped or finished run from
its last checkpoint (same folder, same settings, step counter continues):

```bash
scripts/train/train_act_dino.sh pick --resume                    # latest act_dino_pick_* run
scripts/train/train_act_dino.sh pick --resume outputs/train/act_dino_pick_20261201_1400
STEPS=150000 scripts/train/train_act_dino.sh pick --resume       # train longer than planned
```

**Image augmentation is on by default**, so the model learns the item's position and shape
rather than its colour. Each training frame gets 3 random changes out of: brightness and
contrast (±25%), saturation (0.5–1.5×), hue (±0.15, which really changes object colours),
sharpness, and grayscale (about 11% of frames). LeRobot's random image shift/rotation is left
out, because ACT needs exact pixel positions and our cameras are fixed. The recorded dataset is
not changed. The settings are in [scripts/config/augmentation.json](../scripts/config/augmentation.json);
to see each one on a recorded episode (written to `outputs/augmentation_preview/`):

```bash
scripts/tools/preview_augmentation.sh pick 3
```

To check that augmentation helps, train a second model without it and compare both on the arm
with objects in colours that are not in the dataset:

```bash
AUGMENT=false JOB_NAME=act_dino_pick_noaug scripts/train/train_act_dino.sh pick
```

### On Kaggle (T4)

The same training as above, on a Kaggle GPU. It needs the pulled dataset, a Kaggle token in
`~/.kaggle/`, the `kaggle` CLI and access to the gated DINOv3 on the Hub. The scripts, episodes and
encoder weights go to the private Kaggle dataset `<user>/cleany-pick-train`:

```bash
export KAGGLE_USER=<your kaggle username>
scripts/dataset/sync.sh pull pick
.venv/bin/python scripts/train/kaggle/launch.py --steps 200 --slug cleany-pick-smoke   # smoke test
.venv/bin/python scripts/train/kaggle/launch.py                                        # 50k steps
kaggle kernels status <user>/cleany-pick-act-dino
.venv/bin/python scripts/train/kaggle/fetch.py                                         # -> outputs/train/
```

### Dataset v2 and the comparison (everything on Kaggle)

The whole next round runs on Kaggle, so it does not depend on the power at home. The page
[training_pipeline.html](training_pipeline.html) (open in a browser) shows it with the results once they are in.

```bash
export KAGGLE_USER=<your kaggle username>
scripts/dataset/sync.sh pull pick_v2
.venv/bin/python scripts/train/kaggle/launch.py --dataset pick_v2                 # ACT-DINO on dataset v2, 50k steps
.venv/bin/python scripts/train/kaggle/launch.py --dataset pick_v2 --policy diffusion  # Diffusion Policy comparison model
.venv/bin/python scripts/train/kaggle/launch_compare.py --smoke                   # minutes: checks the comparison runs
.venv/bin/python scripts/train/kaggle/launch_compare.py                           # 5-fold comparison
.venv/bin/python scripts/train/kaggle/fetch_compare.py && .venv/bin/python scripts/tools/build_training_page.py
.venv/bin/python scripts/train/kaggle/fetch.py cleany-pick-v2-act-dino            # ACT checkpoints -> outputs/train/
.venv/bin/python scripts/train/kaggle/fetch.py cleany-pick-v2-diffusion           # Diffusion checkpoints -> outputs/train/
```

[scripts/compare/](../scripts/compare/) compares detectors (YOLO vs RT-DETR, a transformer) and material classifiers
(YOLO-cls vs the pipeline's DINOv3 gallery vs a fine-tuned ViT-B). All use the same augmentation. The Kaggle
*Garbage Classification* photos are extra training data for the classifiers, never in validation. The held-out test
objects (`cleany_pick_v2_test`, boxes in `boxes.json`) are never trained on: the rest is cross-validated 5-fold by
object, then every model is trained once on all of it and scored once on the test objects. ACT is not cross-validated
(one run is hours of GPU); it is judged on the arm. Details and the reasoning: the page above and
[scripts/compare/data.py](../scripts/compare/data.py).

## Sharing trained models

Upload a checkpoint to a private model repo on the Hugging Face Hub, e.g. to run it on the
other laptop. Repos are named `cleany-ai/<setup>_<policy>_<model>_<YYYYmmdd_HHMM>`, for example
`cleany-ai/setupv3_act_dino_pick_20261201_1432`:

- `<setup>` (`SETUP_NAME` in [scripts/config/datasets.sh](../scripts/config/datasets.sh), now
  `setupv3`): a model only works with the box, cameras, lighting and arm calibration it was
  trained with. Change it whenever the physical setup changes.
- the timestamp is when the checkpoint's last training step finished.

```bash
POLICY=act_dino scripts/train/upload_model.sh pick --dry-run     # show what would be uploaded
POLICY=act_dino scripts/train/upload_model.sh pick               # last checkpoint of the latest run
POLICY=act_dino scripts/train/upload_model.sh pick outputs/train/act_dino_pick_20261201_1400 --checkpoint 50000
POLICY=diffusion_resized scripts/train/upload_model.sh pick_v2   # Diffusion Policy comparison model
```

Only the model itself is uploaded (`pretrained_model/` plus a model card with the dataset,
step and settings), not the optimizer state, so an uploaded model can be run but not resumed.
Uploading the same checkpoint twice is refused. All uploaded models: https://huggingface.co/cleany-ai.

Download one on another machine, or pass the repo id directly as `GRASP_MODEL`:

```bash
.venv/bin/hf download cleany-ai/setupv3_act_dino_pick_20261201_1432 --local-dir outputs/models/setupv3_act_dino_pick_20261201_1432
GRASP_MODEL=outputs/models/setupv3_act_dino_pick_20261201_1432 scripts/run/run_box_pipeline.sh --recording true --grasp policy --display
```
