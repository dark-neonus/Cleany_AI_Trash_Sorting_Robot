#!/usr/bin/env bash
set -e

# Train Diffusion Policy (LeRobot) on the same data and augmentation as ACT: the comparison of docs/pipeline-proposal.md.
# Same arguments as train_act.sh; the policy does not get the item position that pick_v2's ACT-DINO gets.
#
# Usage: scripts/train/train_diffusion.sh <pick|pick_v2> [extra lerobot-train args...]
#   scripts/train/train_diffusion.sh pick_v2 --steps=200      # quick smoke test
#   POLICY=diffusion_resized scripts/train/upload_model.sh pick_v2    # upload the latest run
#
# Policy type diffusion_resized (scripts/policies/lerobot_policy_act_dino): LeRobot's Diffusion Policy that first resizes
# both cameras to 240x320 (LeRobot needs equal camera sizes). Images are resized to 240x320 (the size ACT-DINO sees) and randomly cropped to 90 % of that while training
# (the centre crop when running); the rest are LeRobot's defaults: horizon 64, 32 actions per call, 100 DDPM steps.
# STEPS defaults to 50000 and BATCH_SIZE to 32.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export POLICY=diffusion_resized
if [ "$2" != "--resume" ]; then export STEPS="${STEPS:-50000}" BATCH_SIZE="${BATCH_SIZE:-32}"; fi
exec "$SCRIPT_DIR/train_act.sh" "$1" --policy.crop_ratio=0.9 "${@:2}"
