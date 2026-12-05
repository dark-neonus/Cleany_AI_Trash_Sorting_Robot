#!/usr/bin/env bash
set -e

# Train the ACT model of one material on its local dataset.
#
# Usage: scripts/train/train_act.sh <pick|pick_v2> [extra lerobot-train args...]
#        scripts/train/train_act.sh <pick> --resume [run_dir] [extra lerobot-train args...]
#   scripts/train/train_act.sh pick --steps=2000     # quick smoke test
#   scripts/train/train_act.sh pick --resume         # continue the latest act_pick_* run
#   STEPS=150000 scripts/train/train_act.sh pick --resume outputs/train/act_pick_20261020_1400
#
# While training, type `exit` + Enter to save a checkpoint at the current step and stop.
#
# Every run without --resume starts from scratch in a new outputs/train/<JOB_NAME>/ folder.
# --resume continues a run from its last checkpoint (weights, optimizer, step counter) in the same
# folder, with the settings it was started with; only STEPS (if set) and extra args change them.
#
# Env overrides: JOB_NAME, BATCH_SIZE, STEPS, SAVE_FREQ, AUGMENT=false (no image augmentation),
#   POLICY=act_dino (ACT with a frozen DINO encoder instead of ResNet-18; scripts/train/train_act_dino.sh)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

source "$PROJECT_ROOT/scripts/config/hardware.sh"
source "$PROJECT_ROOT/scripts/config/datasets.sh"
resolve_dataset "$1"
shift
require_venv
POLICY="${POLICY:-act}"

# pick_v2 records where the item is (raw box and the drop mechanism's centre): act_dino turns it into the
# item's position relative to the mechanism and gives it to the model (scripts/common/item_box.py)
POLICY_ARGS=()
if [ "$MODEL" = "pick_v2" ] && [ "$POLICY" != "diffusion_resized" ]; then
    if [ "$POLICY" != "act_dino" ]; then
        echo "Error: the item position input of pick_v2 needs act_dino: scripts/train/train_act_dino.sh pick_v2"
        exit 1
    fi
    POLICY_ARGS+=(--policy.item_box=true)
fi
# diffusion (scripts/train/train_diffusion.sh) is the comparison model: it does not get the item position

if [ "$1" = "--resume" ]; then
    shift
    if [ -n "$1" ] && [ "${1#--}" = "$1" ]; then
        RUN_DIR="$1"
        shift
    else
        # Most recently modified run of this model that has a checkpoint
        RUN_DIR=""
        for dir in $(ls -dt "$PROJECT_ROOT"/outputs/train/"${POLICY}"_"${MODEL}"_* 2>/dev/null); do
            if [ -e "$dir/checkpoints/last" ]; then RUN_DIR="$dir"; break; fi
        done
    fi
    CONFIG="$RUN_DIR/checkpoints/last/pretrained_model/train_config.json"
    if [ -z "$RUN_DIR" ] || [ ! -f "$CONFIG" ]; then
        echo "Error: no checkpoint to resume (looked for ${RUN_DIR:-outputs/train/${POLICY}_${MODEL}_*}/checkpoints/last)"
        exit 1
    fi
    echo "Resuming $RUN_DIR from step $(readlink "$RUN_DIR/checkpoints/last" | xargs basename)"
    # Only --resume and --config_path: all other settings come from the checkpoint's train_config.json.
    exec python "$PROJECT_ROOT/scripts/common/train_with_controls.py" --resume=true --config_path="$CONFIG" \
        ${STEPS:+--steps="$STEPS"} "$@"
fi

JOB_NAME="${JOB_NAME:-${POLICY}_${MODEL}_$(date +%Y%m%d_%H%M)}"
BATCH_SIZE="${BATCH_SIZE:-8}"
STEPS="${STEPS:-100000}"
# ACT trains fast, so save often enough to pick a good intermediate checkpoint. Each checkpoint
# (weights + optimizer state) is ~0.6 GB: 20 per 100k-step run with the default.
SAVE_FREQ="${SAVE_FREQ:-10000}"

# Keep outputs/ out of git without touching the root .gitignore
mkdir -p "$PROJECT_ROOT/outputs"
echo "*" > "$PROJECT_ROOT/outputs/.gitignore"

# Image augmentation, so the models ignore colour and lighting: YOLO already picks the
# material, the ACT only needs the item's position and shape. The transforms live in
# scripts/config/augmentation.json (preview them with scripts/tools/preview_augmentation.sh).
# Each training frame gets 3 of them, picked by weight; the recorded dataset is not changed:
#   brightness/contrast 0.75-1.25, saturation 0.5-1.5, sharpness 0.5-1.5
#   hue +-0.15: the one that actually changes an object's colour (LeRobot's default is +-0.05)
#   grayscale: weight 0.15, about 11% of frames
# LeRobot's default random shift/rotation ("affine") is left out on purpose: ACT maps pixel
# positions to arm motions and our cameras are fixed, so shifted images teach wrong positions.
AUGMENT="${AUGMENT:-true}"
AUGMENTATIONS="$(cat "$PROJECT_ROOT/scripts/config/augmentation.json")"
AUGMENT_ARGS=(--dataset.image_transforms.enable="$AUGMENT")
if [ "$AUGMENT" = true ]; then
    AUGMENT_ARGS+=(--dataset.image_transforms.tfs="$AUGMENTATIONS")
fi

if [ ! -f "$DATASET_ROOT/meta/info.json" ]; then
    echo "Error: dataset not found at $DATASET_ROOT. Record it or run: scripts/dataset/sync.sh pull $MODEL"
    exit 1
fi

# train_with_controls.py = lerobot-train + typing `exit` saves the current step and stops.
python "$PROJECT_ROOT/scripts/common/train_with_controls.py" \
  --policy.type="$POLICY" \
  --policy.device=cuda \
  --policy.push_to_hub=false \
  "${POLICY_ARGS[@]}" \
  --dataset.repo_id="$DATASET_REPO_ID" \
  --dataset.root="$DATASET_ROOT" \
  "${AUGMENT_ARGS[@]}" \
  --batch_size="$BATCH_SIZE" \
  --steps="$STEPS" \
  --save_freq="$SAVE_FREQ" \
  --num_workers=4 \
  --output_dir="outputs/train/$JOB_NAME" \
  --job_name="$JOB_NAME" \
  "$@"
