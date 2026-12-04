"""The data of the comparison: our own frames, the extra Kaggle photos and the held-out test set.

Three kinds of samples, never mixed up:

  pick   the recorder's front frames of dataset v1 and v2 (data/pick/items, data/pick_v2/items): one item
         per frame, a hand-checked box, class metal / plastic / other. This is the pool the cross-validation
         splits, always by *object* (a whole object is in train or in validation, never both).
  extra  Kaggle "Garbage Classification" photos (mostafaabla/garbage-classification: metal and plastic,
         everything else is `other`). More variety for the classifiers; they only ever go to the TRAIN side
         of a fold, so the validation scores say how the models do on our camera.
  test   the held-out objects (data/pick_v2/test_images, boxes.json from the tray change): no model sees them
         in training or in the folds; they are scored once, by the models trained on all of the rest.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

CLASSES = ["metal", "plastic", "other"]
CROP_PAD = 0.15  # config/box_pipeline.yaml classifier.crop_pad: the pipeline's crop is the box plus 15 %
GENERIC = {None, "", "item"}  # v1 records that did not name the object


@dataclass
class Sample:
    path: str
    label: int  # index in CLASSES; -1 = empty tray
    box: tuple | None  # x0 y0 x1 y1 in pixels, None = whole image (extra) or no item (empty tray)
    group: str  # object: all samples of a group go to the same side of a fold
    source: str  # pick | extra | test


def read_box(label_file: Path, shape) -> tuple | None:
    lines = [ln.split() for ln in label_file.read_text().splitlines() if ln.strip()]
    if not lines:
        return None
    _, cx, cy, w, h = (float(v) for v in lines[0][:5])
    height, width = shape[:2]
    return ((cx - w / 2) * width, (cy - h / 2) * height, (cx + w / 2) * width, (cy + h / 2) * height)


def load_pick(root: Path, versions=("pick", "pick_v2")) -> list[Sample]:
    """The recorder's frames. Group = the object; v1 frames that do not name theirs are grouped by hour."""
    samples = []
    for version in versions:
        folder = root / "data" / version / "items" / "yolo"
        if not (folder / "frames.jsonl").exists():
            continue
        for line in (folder / "frames.jsonl").read_text().splitlines():
            frame = json.loads(line)
            path = folder / "images" / frame["image"]
            if frame.get("kind") == "empty_tray" or frame.get("material") is None:
                samples.append(Sample(str(path), -1, None, f"{version}-empty", "pick"))
                continue
            shape = cv2.imread(str(path)).shape
            box = read_box(folder / "labels" / (path.stem + ".txt"), shape)
            item = frame.get("item")
            hour = path.stem.split("_", 1)[1][:11]
            group = f"{version}-{item}" if item not in GENERIC else f"{version}-{hour}"
            samples.append(Sample(str(path), CLASSES.index(frame["material"]), box, group, "pick"))
    return samples


def load_extra(root: Path, per_other: int = 600, seed: int = 0) -> list[Sample]:
    """Kaggle Garbage Classification: on Kaggle it is attached as an input dataset, else the 1634 metal and
    plastic photos in yolo/kaggle_garbage are used. Every photo is its own group, the whole image is the crop."""
    found = [p for p in Path("/kaggle/input").glob("**/metal") if p.is_dir()] if Path("/kaggle/input").exists() else []
    samples = []
    if found:
        base = found[0].parent
        others = []
        for folder in sorted(p for p in base.iterdir() if p.is_dir()):
            files = sorted(f for f in folder.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
            if folder.name in ("metal", "plastic"):
                samples += [Sample(str(f), CLASSES.index(folder.name), None, f"kg-{f.stem}", "extra") for f in files]
            else:
                others += [Sample(str(f), 2, None, f"kg-{folder.name}-{f.stem}", "extra") for f in files]
        random.Random(seed).shuffle(others)
        samples += others[:per_other]
    else:
        for f in sorted((root / "yolo/kaggle_garbage/images").glob("*.jpg")):
            kind = "metal" if "metal" in f.name else "plastic"
            samples.append(Sample(str(f), CLASSES.index(kind), None, f"kg-{f.stem}", "extra"))
    return samples


def load_test(root: Path) -> list[Sample]:
    base = root / "data/pick_v2/test_images"
    boxes = json.loads((base / "boxes.json").read_text())
    samples = []
    for rel, box in sorted(boxes.items()):
        obj = rel.split("/")[1]
        kind = {"m": "metal", "p": "plastic", "c": "plastic", "o": "other"}[obj[0]]
        samples.append(Sample(str(base / rel), CLASSES.index(kind), tuple(box), f"test-{obj}", "test"))
    return samples


def crop(sample: Sample, pad: float = CROP_PAD) -> np.ndarray:
    """RGB crop of the item as the pipeline cuts it for the classifier."""
    image = cv2.cvtColor(cv2.imread(sample.path), cv2.COLOR_BGR2RGB)
    if sample.box is None:
        return image
    x0, y0, x1, y1 = sample.box
    px, py = (x1 - x0) * pad, (y1 - y0) * pad
    h, w = image.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0 - px)), max(0, int(y0 - py)), min(w, int(x1 + px)), min(h, int(y1 + py))
    return image[y0:y1, x0:x1]


def folds(samples: list[Sample], n_splits: int, seed: int = 0):
    """Yield (train_idx, val_idx) over `samples`, grouped by object and stratified by class."""
    from sklearn.model_selection import StratifiedGroupKFold

    y = np.array([s.label for s in samples])
    groups = np.array([s.group for s in samples])
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    yield from splitter.split(np.zeros(len(y)), y, groups)


def describe(samples: list[Sample]) -> dict:
    out = {"samples": len(samples), "objects": len({s.group for s in samples})}
    for i, name in enumerate(CLASSES):
        out[name] = sum(s.label == i for s in samples)
    return out


def project_root() -> Path:
    return Path(os.environ.get("CLEANY_ROOT", Path(__file__).resolve().parents[2]))
