"""Build the one-class `item` YOLO dataset from the box frames of the pick recorder.

Usage:
    python prepare_pick_dataset.py [--frames data/pick/items/yolo] [--out yolo/dataset_pick] [--val-every 5]

Every recorded class becomes class 0 (`item`): the box pipeline uses YOLO's boxes only. Every
--val-every-th frame with an item, and every --val-every-th empty tray, goes to val. The val
frames show objects that are also in train, so val scores are optimistic: the real test is the
held-out objects on the arm.
"""

import argparse
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--frames", default="data/pick/items/yolo")
    parser.add_argument("--out", default="yolo/dataset_pick")
    parser.add_argument("--val-every", type=int, default=5)
    args = parser.parse_args()

    frames, out = PROJECT_ROOT / args.frames, PROJECT_ROOT / args.out
    labels = sorted((frames / "labels").glob("*.txt"))
    if not labels:
        raise SystemExit(f"Error: no labels in {frames}. Run: scripts/dataset/sync.sh pull pick")
    if out.exists():
        shutil.rmtree(out)

    seen = {False: 0, True: 0}  # frames so far, with an item and empty
    counts = {"train": [0, 0], "val": [0, 0]}  # frames, boxes
    for label in labels:
        boxes = ["0 " + line.split(maxsplit=1)[1] for line in label.read_text().splitlines() if line.strip()]
        empty = not boxes
        split = "val" if seen[empty] % args.val_every == args.val_every - 1 else "train"
        seen[empty] += 1
        for kind in ("images", "labels"):
            (out / kind / split).mkdir(parents=True, exist_ok=True)
        shutil.copy(frames / "images" / f"{label.stem}.jpg", out / "images" / split / f"{label.stem}.jpg")
        (out / "labels" / split / label.name).write_text("".join(f"{box}\n" for box in boxes))
        counts[split][0] += 1
        counts[split][1] += len(boxes)

    (out / "dataset.yaml").write_text(f"path: {out}\ntrain: images/train\nval: images/val\nnames:\n  0: item\n")
    for split, (n, boxes) in counts.items():
        print(f"{split}: {n} frames, {boxes} boxes")
    print(f"-> {out / 'dataset.yaml'}")


if __name__ == "__main__":
    main()
