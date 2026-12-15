"""One image per object with what the latest YOLO detector does on ALL the data: the labelled training frames
(<dataset>/items/yolo) and the held-out TEST pictures (<dataset>/test_images).

Usage:
    python scripts/tools/build_yolo_results.py [--dataset pick_v2] [--yolo latest|PATH] [--out DIR] [--device cuda]
                                               [--conf 0.25] [--columns 6]

Every picture is drawn with its label box (green) and the detector's boxes (red, with confidence); the caption
shows IoU of the best box with the label. Per object: pictures, found (IoU >= 0.5), mean IoU. Pictures of the
empty tray are one more sheet (every box there is a false alarm). Frames of a training object were seen by older
detectors, test pictures never: the sheet says which split each object belongs to. Writes <out>/yolo_<object>.png,
yolo_empty_tray.png, yolo_index.png (one row per object) and yolo_results.json.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "common"))
W, H = 640, 480
TILE = (400, 300)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def read_label(path: Path):
    if not path.exists() or not path.read_text().strip():
        return None
    _, cx, cy, w, h = (float(v) for v in path.read_text().split()[:5])
    return [(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H]


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def collect(dataset: Path):
    """[(object or 'empty_tray', split, image path, label box or None)]"""
    items = []
    root = dataset / "items" / "yolo"
    for line in (root / "frames.jsonl").read_text().splitlines():
        row = json.loads(line)
        stem = Path(row["image"]).stem
        label = read_label(root / "labels" / f"{stem}.txt")
        if row.get("kind") == "empty_tray" or not row.get("item"):
            items.append(("empty_tray", "train", root / "images" / row["image"], None))
        else:
            items.append((row["item"], "train", root / "images" / row["image"], label))
    for path in sorted((dataset / "test_images").glob("*/*_front.jpg")):
        items.append((path.parent.name, "test", path, read_label(path.with_suffix(".txt"))))
    return items


def draw_tile(image, label, boxes, caption):
    for box in ([label] if label else []):
        cv2.rectangle(image, tuple(int(v) for v in box[:2]), tuple(int(v) for v in box[2:]), (0, 200, 0), 3)
    for x0, y0, x1, y1, conf in boxes:
        cv2.rectangle(image, (int(x0), int(y0)), (int(x1), int(y1)), (0, 0, 255), 2)
        cv2.putText(image, f"{conf:.2f}", (int(x0) + 3, max(int(y0) + 22, 22)), FONT, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
    image = cv2.resize(image, TILE)
    cv2.rectangle(image, (0, TILE[1] - 26), (TILE[0], TILE[1]), (0, 0, 0), -1)
    cv2.putText(image, caption, (5, TILE[1] - 8), FONT, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return image


def sheet(title, subtitle, tiles, columns):
    if not tiles:
        tiles = [np.zeros((TILE[1], TILE[0], 3), np.uint8)]
    while len(tiles) % columns:
        tiles.append(np.full_like(tiles[0], 255))
    grid = np.vstack([np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)])
    head = np.full((90, grid.shape[1], 3), 255, np.uint8)
    cv2.putText(head, title, (16, 40), FONT, 1.2, (20, 20, 20), 2, cv2.LINE_AA)
    cv2.putText(head, subtitle, (16, 76), FONT, 0.7, (80, 80, 80), 1, cv2.LINE_AA)
    cv2.putText(head, "green = label, red = detector", (grid.shape[1] - 330, 40), FONT, 0.6, (80, 80, 80), 1, cv2.LINE_AA)
    return np.vstack([head, grid])


def fmt_iou(value: float | None) -> str:
    """Mean IoU for a caption; '-' for an object without label boxes (nothing to score)."""
    return "-" if value is None else f"{value:.2f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default="pick_v2")
    parser.add_argument("--yolo", default="latest")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "outputs" / "results")
    parser.add_argument("--device", default=None)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--columns", type=int, default=6)
    args = parser.parse_args()

    import torch
    from models import latest, resolve
    from ultralytics import YOLO

    if args.yolo == "latest":
        from huggingface_hub import hf_hub_download
        name = latest("yolo")
        weights = hf_hub_download(name, "best.pt")
    else:
        name, weights = args.yolo, resolve(args.yolo)
    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"detector {name} on {device}")
    model = YOLO(weights)
    data = collect(PROJECT_ROOT / "data" / args.dataset)
    args.out.mkdir(parents=True, exist_ok=True)

    per_object = defaultdict(list)
    for obj, split, path, label in data:
        image = cv2.imread(str(path))
        result = model.predict(image, conf=args.conf, device=device, verbose=False)[0]
        boxes = [[*b.xyxy[0].tolist(), float(b.conf[0])] for b in result.boxes]
        best = max((iou(label, b[:4]) for b in boxes), default=0.0) if label else None
        if label:
            caption = f"{path.stem[:22]} IoU {best:.2f}"
        else:
            caption = f"{path.stem[:22]} {len(boxes)} box(es)"
        per_object[(obj, split)].append((draw_tile(image, label, boxes, caption), best, len(boxes)))

    summary = {}
    for (obj, split), rows in sorted(per_object.items()):
        scores = [r[1] for r in rows if r[1] is not None]
        if obj == "empty_tray":
            false_alarm = sum(r[2] > 0 for r in rows)
            stats = {"pictures": len(rows), "with_false_boxes": false_alarm}
            subtitle = f"{len(rows)} empty-tray frames, {false_alarm} with a box (false alarm)"
        else:
            found = sum(s >= 0.5 for s in scores)
            stats = {"pictures": len(rows), "found_iou50": found, "mean_iou": float(np.mean(scores)) if scores else None,
                     "missed": sum(s < 0.1 for s in scores), "split": split}
            subtitle = (f"{split} object, {len(rows)} pictures, found (IoU>=0.5) {found}/{len(scores)} "
                        f"= {100 * found / max(len(scores), 1):.0f}%, mean IoU {fmt_iou(stats['mean_iou'])}, "
                        f"detector {name.split('/')[-1]}")
        summary[f"{obj}[{split}]"] = stats
        cv2.imwrite(str(args.out / f"yolo_{obj}.png"), sheet(f"{obj}", subtitle, [r[0] for r in rows], args.columns))
        print(f"{obj:24s} {subtitle}")
    (args.out / "yolo_results.json").write_text(json.dumps({"detector": name, "conf": args.conf, "objects": summary}, indent=1))

    index = np.full((90 + 44 * len(summary), 1500, 3), 255, np.uint8)
    cv2.putText(index, f"YOLO {name.split('/')[-1]} on all data (conf {args.conf})", (16, 42), FONT, 1.1, (20, 20, 20), 2, cv2.LINE_AA)
    for i, (key, s) in enumerate(summary.items()):
        y = 100 + 44 * i
        text = (f"{key:34s} {s['pictures']:3d} pictures   " +
                (f"{s['with_false_boxes']} with false boxes" if "with_false_boxes" in s else
                 f"found {s['found_iou50']}/{s['pictures']}   mean IoU {fmt_iou(s['mean_iou'])}   missed {s['missed']}"))
        cv2.putText(index, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (30, 30, 30), 1, cv2.LINE_AA)
    cv2.imwrite(str(args.out / "yolo_index.png"), index)
    print(f"Wrote sheets to {args.out}")


if __name__ == "__main__":
    main()
