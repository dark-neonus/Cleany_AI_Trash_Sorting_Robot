"""Build the DINO gallery of the box pipeline's classifier and check it on held-out items.

Usage (through scripts/tools/build_gallery.sh):
    python build_gallery.py [--yolo-dataset DIR] [--crops DIR] [--augment N] [--output models/dino/gallery.npz]

Sources (any mix):
  --yolo-dataset DIR  a YOLO dataset (images/<split>, labels/<split>, dataset.yaml): every
                      labelled box is cropped. Group: the episode in the file name
                      (cleany_metal_ep003_t1.0.jpg -> metal_ep003).
  --crops DIR         DIR/<class>/<item>_<n>.jpg crops, class metal, plastic or other. Group: the
                      part of the file name before the last "_", so name the files by item
                      (cola_can_01.jpg, cola_can_02.jpg, ...) to evaluate on unseen items.
                      Crops of held-out test items (objects/test, item_labels.yaml) are
                      skipped (docs/collection-plan.md); a labelled crop is grouped by its item id.

Evaluation: every group is held out in turn and its crops are classified against the rest, at
several max_distance values. Only the original crops are classified; the augmented copies
(--augment) of the held-out group leave with it, so they never leak into the answer. With
--yolo-dataset only, the same cans appear in several episodes, so the numbers are optimistic
(docs/pipeline-proposal.md); use --crops with item names and `other` items from the box for real
numbers.

Augmentation (--augment N, default 4): N changed copies of every crop also go into the gallery, so a
new photo of a known item is still close to it: left/right flip, rotation up to 15 degrees, a
crop shifted and scaled by up to 10%, brightness/contrast 0.75-1.25, saturation 0.7-1.3, slight
blur. Hue is left alone: unlike the ACT, the classifier may use an item's colour. --augment 0 turns
it off.
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "common"))
from box_logic import crop_box, load_yaml  # noqa: E402
from dino_classifier import Embedder, Gallery, decide, fit_probe  # noqa: E402
from item_registry import Registry  # noqa: E402

CLASSES = ("metal", "plastic", "other")


def augment(crop: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """One randomly changed copy of an RGB crop (the module docstring lists the changes)."""
    h, w = crop.shape[:2]
    if rng.random() < 0.5:
        crop = crop[:, ::-1]
    scale = rng.uniform(0.9, 1.1)
    shift = rng.uniform(-0.1, 0.1, size=2) * (w, h)
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-15, 15), scale)
    matrix[:, 2] += shift
    crop = cv2.warpAffine(np.ascontiguousarray(crop), matrix, (w, h), borderMode=cv2.BORDER_REFLECT_101)
    image = crop.astype(np.float32)
    mean = image.mean()
    image = (image - mean) * rng.uniform(0.75, 1.25) + mean  # contrast
    image *= rng.uniform(0.75, 1.25)  # brightness
    gray = image.mean(axis=2, keepdims=True)
    image = gray + (image - gray) * rng.uniform(0.7, 1.3)  # saturation
    image = np.clip(image, 0, 255).astype(np.uint8)
    if rng.random() < 0.3:
        image = cv2.GaussianBlur(image, (3, 3), 0)
    return image


def yolo_crops(root: Path, pad: float):
    names = yaml.safe_load((root / "dataset.yaml").read_text())["names"]
    for label in sorted(root.glob("labels/*/*.txt")):
        image_path = next(root.glob(f"images/{label.parent.name}/{label.stem}.*"), None)
        if image_path is None:
            continue
        image = cv2.cvtColor(cv2.imread(str(image_path)), cv2.COLOR_BGR2RGB)
        h, w = image.shape[:2]
        image = cv2.resize(image, (640, 480)) if (w, h) != (640, 480) else image
        parts = label.stem.split("_")  # cleany_metal_ep000_t1.0
        group = "_".join(parts[1:3]) if len(parts) >= 3 else label.stem
        for line in label.read_text().split("\n"):
            if not line.strip():
                continue
            cls, cx, cy, bw, bh = line.split()[:5]
            cx, cy, bw, bh = float(cx) * 640, float(cy) * 480, float(bw) * 640, float(bh) * 480
            crop = crop_box(image, [cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], pad)
            if crop is not None and names[int(cls)] in CLASSES:
                yield crop, names[int(cls)], group


def folder_crops(root: Path, registry: Registry | None = None, skipped: list | None = None):
    registry = registry or Registry()
    for cls in CLASSES:
        for path in sorted((root / cls).glob("*")):
            if path.suffix.lower() in (".jpg", ".jpeg", ".png"):
                group, _, time = path.stem.rpartition("_")
                group = group or path.stem
                item = registry.resolve(time, group) or registry.held_out(group)
                if item is not None and item.split == "test":
                    if skipped is not None:
                        skipped.append(path)
                    continue
                if item is not None:
                    group = item.id
                yield cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB), cls, f"{cls}/{group}"


def yolo_frames_crops(root: Path, pad: float, registry: Registry | None = None, skipped: list | None = None):
    """Cut crops from a pick recorder's yolo/ folder (frames.jsonl + images/ + labels/) with exact `pad`."""
    import json

    registry = registry or Registry()
    frames_path = root / "frames.jsonl"
    if not frames_path.exists():
        return
    for line in frames_path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        cls = row.get("material")
        if row.get("kind") == "empty_tray" or cls not in CLASSES:
            continue
        img_path = root / "images" / row["image"]
        lbl_path = root / "labels" / f"{img_path.stem}.txt"
        if not img_path.exists() or not lbl_path.exists() or not lbl_path.read_text().strip():
            continue
        item_name = row.get("item") or img_path.stem
        item = registry.held_out(item_name)
        if item is not None and item.split == "test":
            if skipped is not None:
                skipped.append(img_path)
            continue
        image = cv2.cvtColor(cv2.imread(str(img_path)), cv2.COLOR_BGR2RGB)
        h, w = image.shape[:2]
        _, cx, cy, bw, bh = (float(v) for v in lbl_path.read_text().splitlines()[0].split()[:5])
        box = [(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h]
        crop = crop_box(image, box, pad)
        if crop is not None:
            yield crop, cls, f"{cls}/{item_name}"


def evaluate_probe(gallery: Gallery, original: np.ndarray, c: float = 3.0,
                   thresholds=(0.50, 0.55, 0.60, 0.65, 0.70, 0.80)):
    """Held-out evaluation of the linear probe: each object group held out in turn."""
    groups = np.unique(gallery.groups)
    print(f"\nHeld-out linear probe evaluation: each of {len(groups)} groups against the others (C={c})")
    print(f"{'min_conf':>12}  {'correct':>8}  {'wrong bin':>9}  {'-> other':>8}  {'other kept out':>14}")
    # Fit one probe per held-out group once, then sweep thresholds
    per_group = []
    for group in groups:
        held = gallery.groups == group
        rest = gallery.subset(~held)
        w, b, classes = fit_probe(rest.embeddings, rest.labels, c=c)
        rest.probe_weights, rest.probe_bias, rest.probe_classes = w, b, classes
        query = held & original
        per_group.append((rest, gallery.embeddings[query], gallery.labels[query]))
    for thr in thresholds:
        counts = Counter()
        for rest, embs, truths in per_group:
            for emb, truth in zip(embs, truths):
                got = decide(emb, rest, 3, 0.4, 0.03, min_confidence=thr).cls
                if truth == "other":
                    counts["other_total"] += 1
                    counts["other_ok"] += got == "other"
                else:
                    counts["sortable"] += 1
                    counts["correct"] += got == truth
                    counts["wrong"] += got not in (truth, "other")
                    counts["rejected"] += got == "other"
        n = max(counts["sortable"], 1)
        other = (f"{counts['other_ok']}/{counts['other_total']}" if counts["other_total"] else "no examples")
        print(f"{thr:>12.2f}  {counts['correct'] / n:>8.1%}  {counts['wrong'] / n:>9.1%}  "
              f"{counts['rejected'] / n:>8.1%}  {other:>14}")
    print("Pick the min_confidence with an acceptable wrong-bin rate and set it in config/box_pipeline.yaml.")


def evaluate(gallery: Gallery, k: int, margin: float, original: np.ndarray | None = None,
             distances=(0.2, 0.25, 0.3, 0.35, 0.4, 0.5)):
    """original: which gallery entries are real crops (the rest are augmented copies, not queried)."""
    original = np.ones(len(gallery.labels), bool) if original is None else original
    groups = np.unique(gallery.groups)
    print(f"\nHeld-out evaluation: each of {len(groups)} groups against the others (k={k}, min_margin={margin})")
    print(f"{'max_distance':>12}  {'correct':>8}  {'wrong bin':>9}  {'-> other':>8}  {'other kept out':>14}")
    for max_distance in distances:
        counts = Counter()
        for group in groups:
            held = gallery.groups == group
            rest = gallery.subset(~held)
            query = held & original
            for emb, truth in zip(gallery.embeddings[query], gallery.labels[query]):
                got = decide(emb, rest, k, max_distance, margin).cls
                if truth == "other":
                    counts["other_total"] += 1
                    counts["other_ok"] += got == "other"
                else:
                    counts["sortable"] += 1
                    counts["correct"] += got == truth
                    counts["wrong"] += got not in (truth, "other")
                    counts["rejected"] += got == "other"
        n = max(counts["sortable"], 1)
        other = (f"{counts['other_ok']}/{counts['other_total']}" if counts["other_total"] else "no examples")
        print(f"{max_distance:>12.2f}  {counts['correct'] / n:>8.1%}  {counts['wrong'] / n:>9.1%}  "
              f"{counts['rejected'] / n:>8.1%}  {other:>14}")
    print("Pick the largest max_distance with an acceptable wrong-bin rate and set it in config/box_pipeline.yaml.")


def main():
    config = load_yaml(PROJECT_ROOT / "config" / "box_pipeline.yaml")["classifier"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--yolo-dataset", type=Path)
    parser.add_argument("--yolo-frames", type=Path, action="append", default=[],
                        help="pick recorder yolo/ folder(s) (re-cuts crops using classifier.crop_pad)")
    parser.add_argument("--crops", type=Path, action="append", default=[],
                        help="crops folder(s) DIR/<class>/*.jpg (may be given multiple times)")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / config["gallery"])
    parser.add_argument("--device", default=None)
    parser.add_argument("--augment", type=int, default=4, help="augmented copies per crop (0: none)")
    parser.add_argument("--no-probe", action="store_true", help="skip fitting the linear probe (use k-NN only)")
    parser.add_argument("--probe-c", type=float, default=3.0, help="L2 inverse regularisation C for the linear probe")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--items", type=Path, default=PROJECT_ROOT / "objects",
                        help="object library (or an items.yaml): held-out test items are skipped")
    parser.add_argument("--labels", type=Path, default=PROJECT_ROOT / "config" / "item_labels.yaml")
    args = parser.parse_args()
    if not args.yolo_dataset and not args.crops and not args.yolo_frames:
        sys.exit("Give --yolo-dataset, --yolo-frames and/or --crops")

    import torch

    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    samples = []
    pad = config.get("crop_pad", 0.15)
    registry = Registry.load(args.items, args.labels) if (args.crops or args.yolo_frames) else None
    skipped = []
    if args.yolo_dataset:
        samples += list(yolo_crops(args.yolo_dataset, pad))
    for frames_dir in args.yolo_frames:
        samples += list(yolo_frames_crops(frames_dir, pad, registry, skipped))
    for crops_dir in args.crops:
        samples += list(folder_crops(crops_dir, registry, skipped))
    if skipped:
        print(f"Skipped {len(skipped)} crops of held-out test items")
    if not samples:
        sys.exit("No crops found")
    crops, labels, groups = zip(*samples)
    print(f"{len(crops)} crops: " + ", ".join(f"{c} {n}" for c, n in sorted(Counter(labels).items())))

    original = [True] * len(crops)
    if args.augment > 0:
        rng = np.random.default_rng(args.seed)
        copies = [(augment(c, rng), l, g) for c, l, g in samples for _ in range(args.augment)]
        crops, labels, groups = crops + tuple(c[0] for c in copies), labels + tuple(c[1] for c in copies), \
            groups + tuple(c[2] for c in copies)
        original += [False] * len(copies)
        print(f"+ {len(copies)} augmented copies ({args.augment} per crop)")

    embedder = Embedder.from_config(config, device)
    print(f"Backbone: {embedder.backbone}")
    embeddings = embedder(list(crops))
    labels_arr, groups_arr = np.array(labels), np.array(groups)
    gallery = Gallery(embeddings, labels_arr, groups_arr, embedder.backbone)
    if not args.no_probe and len(set(labels)) >= 2:
        w, b, classes = fit_probe(embeddings, labels_arr, c=args.probe_c)
        gallery.probe_weights, gallery.probe_bias, gallery.probe_classes = w, b, classes
        gallery.probe_threshold = float(config.get("min_confidence", 0.60))
        print(f"Fitted linear probe ({len(classes)} classes, C={args.probe_c}, min_confidence={gallery.probe_threshold})")
    gallery.save(args.output)
    print(f"Saved {args.output}")
    if gallery.probe_weights is not None:
        evaluate_probe(gallery, np.array(original), c=args.probe_c)
    else:
        evaluate(gallery, config.get("k", 5), config["min_margin"], np.array(original))


if __name__ == "__main__":
    main()
