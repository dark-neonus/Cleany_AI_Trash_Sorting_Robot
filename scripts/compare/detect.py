"""YOLO against a transformer detector (RT-DETR) on the item's box: one class, `item`.

Both are Ultralytics models trained the same way (same frames, same epochs, same augmentation: hue/saturation/
brightness, rotation, flips, mosaic). Scores are taken from the LAST epoch's weights, not the best: picking the best
epoch on the validation fold would let the fold choose the model. Boxes: mAP50, mAP50-95, precision, recall,
inference time per image and parameters.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import cv2
import numpy as np

from data import Sample

MODELS = {"yolo": ["yolo26n.pt", "yolo11n.pt"], "rtdetr": ["rtdetr-l.pt"]}  # first one that downloads


def write_split(samples: list[Sample], folder: Path, split: str):
    (folder / "images" / split).mkdir(parents=True, exist_ok=True)
    (folder / "labels" / split).mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(samples):
        image = cv2.imread(s.path)
        h, w = image.shape[:2]
        name = f"{s.source}_{i:05d}"
        cv2.imwrite(str(folder / "images" / split / f"{name}.jpg"), image)
        lines = []
        if s.box is not None:
            x0, y0, x1, y1 = s.box
            lines.append(f"0 {(x0 + x1) / 2 / w:.6f} {(y0 + y1) / 2 / h:.6f} {(x1 - x0) / w:.6f} {(y1 - y0) / h:.6f}")
        (folder / "labels" / split / f"{name}.txt").write_text("\n".join(lines))


def build(train: list[Sample], val: list[Sample], test: list[Sample], folder: Path) -> Path:
    if folder.exists():
        shutil.rmtree(folder)
    write_split(train, folder, "train")
    write_split(val, folder, "val")
    if test:
        write_split(test, folder, "test")
    (folder / "dataset.yaml").write_text(
        f"path: {folder}\ntrain: images/train\nval: images/val\n" + ("test: images/test\n" if test else "")
        + "names:\n  0: item\n")
    return folder / "dataset.yaml"


def load(kind: str, weights: str | None = None):
    from ultralytics import RTDETR, YOLO

    cls = RTDETR if kind == "rtdetr" else YOLO
    errors = []
    for name in MODELS[kind]:
        try:
            return cls(weights or name), name
        except Exception as e:  # noqa: BLE001 - a missing weight name in this Ultralytics version
            errors.append(f"{name}: {e}")
    raise RuntimeError("no weights for " + kind + ": " + "; ".join(errors))


def fit(kind: str, data_yaml: Path, workdir: Path, epochs: int, batch: int = 8) -> tuple:
    model, name = load(kind)
    model.train(data=str(data_yaml), epochs=epochs, imgsz=640, batch=batch, project=str(workdir), name=f"{kind}",
                hsv_h=0.1, hsv_s=0.7, hsv_v=0.5, degrees=10, fliplr=0.5, flipud=0.0, mosaic=1.0, patience=0,
                workers=2, plots=False, verbose=False, exist_ok=True, val=False)
    last = workdir / kind / "weights" / "last.pt"
    trained, _ = load(kind, str(last))
    return trained, name


def score(model, data_yaml: Path, split: str) -> dict:
    r = model.val(data=str(data_yaml), split=split, imgsz=640, batch=8, conf=0.001, plots=False, verbose=False)
    params = sum(p.numel() for p in model.model.parameters()) / 1e6
    return {"map50": float(r.box.map50), "map50_95": float(r.box.map), "precision": float(r.box.mp),
            "recall": float(r.box.mr), "ms_per_image": float(r.speed["inference"]), "params_m": round(params, 1)}


def run(kind: str, train, val, test, workdir: Path, epochs: int) -> dict:
    """Train on `train`, score on `val` (a fold) and, if given, `test`."""
    data = build(train, val, test, workdir / f"data_{kind}")
    model, name = fit(kind, data, workdir, epochs)
    out = {"weights": name, "val": score(model, data, "val")}
    if test:
        out["test"] = score(model, data, "test")
    out["train_frames"] = len(train)
    return out


def mean_std(rows: list[dict]) -> dict:
    out = {}
    for key in rows[0]:
        vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
        if vals:  # a metric that does not exist in a fold (e.g. no `other` in it) is skipped there
            out[key] = {"mean": float(np.mean(vals)), "std": float(np.std(vals))}
    return out
