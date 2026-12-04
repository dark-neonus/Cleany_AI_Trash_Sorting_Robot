#!/usr/bin/env bash
# Per-model dataset config. Source it after hardware.sh:
#   source "$PROJECT_ROOT/scripts/config/datasets.sh"
#   resolve_dataset pick

# Hugging Face namespace (user or org) the datasets are pushed to.
HF_NAMESPACE="${HF_NAMESPACE:-cleany-ai}"

# Prefix of uploaded model names. Models only work with the physical setup (box, cameras,
# lighting, arm calibration) they were trained on: change it whenever that setup changes.
# setupv2 was the open table with two ACT policies (its datasets and models stay on the Hub).
SETUP_NAME="${SETUP_NAME:-setupv3}"

# The box pipeline's pick dataset for all materials (recorded with scripts/dataset/record_pick.sh, docs/pick-dataset.md).
# pick_v2 (2026-12-02): hardcoded start positions, the item's raw box and the drop mechanism's centre in every frame;
# its models are named <setup>_act_dino_pick_v2_... and <setup>_yolo_v2_... (the v1 ones stay as they are).
MODELS=(pick pick_v2)
MODELS_USAGE="$(IFS="|"; echo "${MODELS[*]}")"

declare -A MODEL_TASKS=(
    [pick]="Pick up the item"
    [pick_v2]="Pick up the item"
)

# The pick dataset is two repos: the episodes (cleany_pick, data/pick/episodes) and the items side
# (cleany_pick_items, data/pick/items: records, registry, crops, YOLO frames), synced together. Same for pick_v2
# (cleany_pick_v2, cleany_pick_v2_items). The held-out objects' pictures (data/pick_v2/test_images) go to a third,
# separate repo, cleany_pick_v2_test (scripts/common/test_sync.py), so evaluation never touches training data.
PICK_ITEMS_REPO="$HF_NAMESPACE/cleany_pick_items"
PICK_ITEMS_ROOT="$PROJECT_ROOT/data/pick/items"

# Datasets whose positions are normalised (docs/pick-dataset.md), not in degrees: lerobot's
# record and replay would mix them up with degrees. Usage: refuse_normalised_dataset "<what>"
refuse_normalised_dataset() {
    if [ "$MODEL" = "pick" ] || [ "$MODEL" = "pick_v2" ]; then
        echo "Error: the pick dataset stores normalised positions, not degrees: $1 cannot use it."
        echo "Record it with scripts/dataset/record_pick.sh (see docs/pick-dataset.md)."
        exit 1
    fi
}

# Usage: resolve_dataset <model>
# Sets MODEL, DATASET_REPO_ID, DATASET_ROOT, ITEMS_REPO and ITEMS_ROOT (the pick datasets' items side, else empty),
# TEST_REPO and TEST_ROOT (pick_v2's held-out pictures, else empty)
# and TASK (env TASK overrides the default).
resolve_dataset() {
    MODEL="$1"
    if [ -z "$MODEL" ] || [ -z "${MODEL_TASKS[$MODEL]}" ]; then
        echo "Error: model must be one of: $MODELS_USAGE (got '$MODEL')"
        exit 1
    fi
    DATASET_REPO_ID="$HF_NAMESPACE/cleany_$MODEL"
    DATASET_ROOT="$PROJECT_ROOT/data/cleany_$MODEL"
    ITEMS_REPO="" ITEMS_ROOT="" TEST_REPO="" TEST_ROOT=""
    if [ "$MODEL" = "pick" ]; then
        DATASET_ROOT="$PROJECT_ROOT/data/pick/episodes"
        ITEMS_REPO="$PICK_ITEMS_REPO" ITEMS_ROOT="$PICK_ITEMS_ROOT"
    elif [ "$MODEL" = "pick_v2" ]; then
        DATASET_ROOT="$PROJECT_ROOT/data/pick_v2/episodes"
        ITEMS_REPO="$HF_NAMESPACE/cleany_pick_v2_items" ITEMS_ROOT="$PROJECT_ROOT/data/pick_v2/items"
        # the held-out objects' pictures go to a repo of their own (never mixed with training data)
        TEST_REPO="$HF_NAMESPACE/cleany_pick_v2_test" TEST_ROOT="$PROJECT_ROOT/data/pick_v2/test_images"
    fi
    TASK="${TASK:-${MODEL_TASKS[$MODEL]}}"
}
