"""One image with the state of the data and the models: train and test objects (with a picture each and how
much was recorded of them), the size of every dataset (ACT episodes, YOLO frames, DINO gallery, object library),
how the DINO classifier sorts the held-out TEST pictures, and the YOLO detector's metrics.

Usage:
    python scripts/tools/build_results_figure.py [--dataset pick_v2] [--yolo PATH|latest] [--out PATH]
                                                 [--device cuda] [--skip-yolo-val] [--max-test N]

Everything is read from the local files (pull first: scripts/dataset/sync.sh pull pick_v2, then
scripts/tools/build_gallery.sh --crops data/pick_v2/items/crops):
  objects/{train,test}/<id>/item.yaml  the library; the picture of an object is its record at position l17 (lying
                                       in the centre, top toward the top of the picture) or else its first record,
                                       cut from the front frame; test objects: their l17 test picture, or thumb.jpg
  <dataset>/items/records.jsonl        episodes per object
  <dataset>/test_images/               the TEST pictures (front camera, arm at home): every one is classified
  <dataset>/items/yolo/                labelled front frames: the detector is validated on them
  models/dino/gallery.npz              the DINO gallery

Classifier: the pipeline's own steps on each test picture: YOLO boxes -> the box that really changed against the
empty tray (as the trigger does) -> crop (pad from config/box_pipeline.yaml) -> DINO embedding -> gallery rule.
It is counted as `right bin`, `sent to other` (safe: a person sorts it) or `wrong bin`. How to grade it is not
decided, so no single score is made up: the three counts are shown per object and overall.
YOLO: one-class detector; the boxes of every label class are scored as one class `item`. Its own validation
numbers (stored in the weights by Ultralytics) are shown too. A detector trained before the frames were
recorded has not seen them, so its score on them is a fair one (the figure says which weights, and when).
"""

import argparse
import json
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "common"))

PICTURE_POSITION = "l17"  # centre arm up: lying in the centre, top toward the top of the picture
CLASS_COLOR = {"metal": "#3c8dde", "plastic": "#3fae49", "other": "#8a8a8a"}
RIGHT, OTHER, WRONG = "#2e9d57", "#e0a526", "#d64545"
TILES_PER_ROW = 6  # object pictures per row on each side (train, test); more objects start a new row


# ---------------------------------------------------------------- data
def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def load_objects() -> dict[str, dict]:
    """id -> item.yaml plus its `split` (the folder it is in)."""
    objects = {}
    for split in ("train", "test"):
        for path in sorted((PROJECT_ROOT / "objects" / split).glob("*/item.yaml")):
            item = yaml.safe_load(path.read_text())
            item["split"], item["dir"] = split, path.parent
            objects[item["id"]] = item
    return objects


def crop_box(frame: np.ndarray, box, pad: float = 0.15):
    from box_logic import crop_box as cut

    return cut(frame, box, pad)


def load_rgb(path: Path) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.open(path).convert("RGB"))


# ---------------------------------------------------------------- detector
def changed_share(frame: np.ndarray, reference: np.ndarray, box) -> float:
    """Share of the box whose colour differs from the empty tray (a stand-in for the pipeline's trigger rule)."""
    import cv2

    x0, y0, x1, y1 = (int(v) for v in box)
    diff = np.abs(cv2.GaussianBlur(frame, (9, 9), 0).astype(int) - cv2.GaussianBlur(reference, (9, 9), 0).astype(int))
    region = diff[max(y0, 0):y1, max(x0, 0):x1]
    return float((region.max(axis=2) > 40).mean()) if region.size else 0.0


def empty_reference(dataset: Path) -> np.ndarray | None:
    frames = sorted((dataset / "items" / "yolo" / "images").glob("empty_*.jpg"))
    if not frames:
        return None
    return np.median(np.stack([load_rgb(path) for path in frames[:15]]), axis=0).astype(np.uint8)


def evaluate_classifier(dataset: Path, objects: dict, yolo_path: str, device: str, max_test: int | None) -> dict:
    """Classify every TEST picture. Returns per-object counts and each picture's decision and crop box."""
    from dino_classifier import Classifier
    from yolo_boxes import YoloBoxes

    config = yaml.safe_load((PROJECT_ROOT / "config" / "box_pipeline.yaml").read_text())
    detector = YoloBoxes(yolo_path, config["detector"]["conf"], device)
    classifier = Classifier(config["classifier"], device, PROJECT_ROOT)
    pad = config["classifier"].get("crop_pad", 0.15)
    reference = empty_reference(dataset)
    share_min = config.get("trigger", {}).get("min_changed_share", 0.2)

    # a position retaken overwrites the file: one picture per object and position (the last manifest line)
    pictures = list({(e["item_id"], e["position"]): e for e in read_jsonl(dataset / "test_images" / "manifest.jsonl")}.values())
    if max_test:
        pictures = pictures[:max_test]
    results, no_box = [], Counter()
    for n, entry in enumerate(pictures):
        item = objects.get(entry["item_id"])
        path = dataset / "test_images" / entry["item_id"] / f"{entry['position']}_front.jpg"
        if item is None or not path.exists():
            continue
        frame = load_rgb(path)
        boxes = detector(frame)
        if reference is not None:  # the arm hangs into the view and is in the reference too: keep what changed
            boxes = [b for b in boxes if changed_share(frame, reference, b["box"]) >= share_min]
        truth = item["class"]
        record = {"item": entry["item_id"], "position": entry["position"], "truth": truth, "box": None}
        if not boxes:
            no_box[entry["item_id"]] += 1
            record["predicted"] = "other"
            record["why"] = "no box"
        else:
            best = max(boxes, key=lambda b: b["conf"])
            crop = crop_box(frame, best["box"], pad)
            decision = classifier.classify([crop]) if crop is not None else None
            record["box"] = best["box"]
            record["predicted"] = decision.cls if decision else "other"
            record["why"] = decision.reason if decision else "tiny box"
        results.append(record)
        if n % 25 == 0:
            print(f"  classified {n + 1}/{len(pictures)}", flush=True)
    per_object = defaultdict(lambda: {"right": 0, "other": 0, "wrong": 0})
    for r in results:
        kind = "right" if r["predicted"] == r["truth"] else "other" if r["predicted"] == "other" else "wrong"
        if r["truth"] == "other":  # an unknown item must stay out of both bins
            kind = "right" if r["predicted"] == "other" else "wrong"
        r["kind"] = kind
        per_object[r["item"]][kind] += 1
    return {"pictures": results, "per_object": dict(per_object), "no_box": dict(no_box),
            "max_distance": config["classifier"]["max_distance"], "backbone": classifier.embedder.backbone,
            "probe": classifier.gallery.probe_weights is not None,
            "min_confidence": classifier.min_confidence or classifier.gallery.probe_threshold or 0.60}


def validate_detector(dataset: Path, weights: str, device: str, single_cls: bool = False) -> dict | None:
    """Ultralytics validation of the weights on the labelled TEST pictures (front camera, one `item` box each).
    single_cls: a detector with its own classes (the stock COCO model) is scored class-agnostic."""
    import os

    from ultralytics import YOLO

    root_dir = dataset / "test_images"
    labels = sorted(root_dir.glob("*/*_front.txt"))
    if not labels:
        return None
    with tempfile.TemporaryDirectory(prefix="yolo_val_") as tmp:
        root = Path(tmp)
        (root / "images" / "val").mkdir(parents=True)
        (root / "labels" / "val").mkdir(parents=True)
        for label in labels:
            name = f"{label.parent.name}_{label.stem}"
            (root / "images" / "val" / f"{name}.jpg").symlink_to(label.with_suffix(".jpg"))
            (root / "labels" / "val" / f"{name}.txt").write_text(label.read_text())
        (root / "data.yaml").write_text(f"path: {root}\ntrain: images/val\nval: images/val\nnames:\n  0: item\n")
        cwd = os.getcwd()
        os.chdir(root)  # a stock model name is downloaded into the working directory
        try:
            model = YOLO(weights)
        finally:
            os.chdir(cwd)
        metrics = model.val(data=str(root / "data.yaml"), device=device, verbose=False, plots=False,
                            single_cls=single_cls, project=str(root / "runs"), name="val")
    box = metrics.box
    return {"images": len(labels), "boxes": len(labels), "precision": float(box.mp), "recall": float(box.mr),
            "mAP50": float(box.map50), "mAP75": float(box.map75), "mAP50-95": float(box.map)}


def checkpoint_metrics(yolo_path: str) -> tuple[dict | None, dict]:
    """The numbers Ultralytics stored in the weights (its own val split) and the training settings."""
    import torch

    checkpoint = torch.load(yolo_path, weights_only=False, map_location="cpu")
    return checkpoint.get("train_metrics"), checkpoint.get("train_args", {})


# ---------------------------------------------------------------- counts
def dataset_counts(dataset: Path, records: list[dict]) -> dict:
    import pandas as pd

    info = json.loads((dataset / "episodes" / "meta" / "info.json").read_text())
    episodes = pd.concat([pd.read_parquet(f) for f in (dataset / "episodes" / "meta" / "episodes").rglob("*.parquet")])
    yolo_frames = read_jsonl(dataset / "items" / "yolo" / "frames.jsonl")
    labels = list((dataset / "items" / "yolo" / "labels").glob("*.txt"))
    boxes = sum(1 for p in labels for line in p.read_text().splitlines() if line.strip())
    crops = {c.name: len(list(c.glob("*.jpg"))) for c in (dataset / "items" / "crops").glob("*") if c.is_dir()}
    gallery = np.load(PROJECT_ROOT / "models" / "dino" / "gallery.npz", allow_pickle=True)
    test_pictures = read_jsonl(dataset / "test_images" / "manifest.jsonl")
    return {
        "episodes": len(episodes), "frames": int(episodes["length"].sum()), "fps": info.get("fps", 30),
        "episodes_by_material": dict(Counter(r["material"] for r in records if r.get("kind") == "episode")),
        "yolo_images": len(yolo_frames), "yolo_empty": sum(1 for f in yolo_frames if f.get("kind") == "empty_tray"),
        "yolo_boxes": boxes, "crops": crops, "gallery_embeddings": int(len(gallery["labels"])),
        "gallery_objects": len(set(gallery["groups"].tolist())),
        "test_pictures": len({(p["item_id"], p["position"]) for p in test_pictures}),
        "test_objects_pictured": len({p["item_id"] for p in test_pictures}),
    }


def folder_size(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def count_images(path: Path) -> int:
    return len(list(path.rglob("*.jpg"))) if path.exists() else 0


def episode_stats(dataset: Path) -> tuple[int, float]:
    """Episodes and minutes of the LeRobot dataset."""
    import pandas as pd

    files = list((dataset / "episodes" / "meta" / "episodes").rglob("*.parquet"))
    if not files:
        return 0, 0.0
    fps = json.loads((dataset / "episodes" / "meta" / "info.json").read_text()).get("fps", 30)
    episodes = pd.concat([pd.read_parquet(f) for f in files])
    return len(episodes), float(episodes["length"].sum()) / fps / 60


def dataset_rows(dataset: Path, objects: dict) -> list[dict]:
    """Rows of the statistics table: recordings, pictures, minutes and size on disk of every part of the data."""
    rows = []
    for name in (dataset.name,):  # only the dataset the latest models are trained on
        root = dataset.parent / name
        episodes, minutes = episode_stats(root)
        if not episodes:
            continue
        pictures = count_images(root / "items" / "yolo" / "images") + count_images(root / "items" / "crops")
        size = folder_size(root / "episodes") + folder_size(root / "items")
        rows.append({"name": f"{name} train", "recordings": episodes,
                     "pictures": pictures, "minutes": minutes, "size": size, "note": "episodes + YOLO frames + crops"})
    test = dataset / "test_images"
    if test.exists():
        rows.append({"name": f"{dataset.name} test", "recordings": 0, "pictures": count_images(test), "minutes": 0.0,
                     "size": folder_size(test), "note": "front + wrist pictures of held-out objects"})
    folders = [item["dir"] for item in objects.values()]  # only objects that were recorded
    rows.append({"name": "object library (recorded objects)", "recordings": 0,
                 "pictures": sum(count_images(f) for f in folders), "minutes": 0.0,
                 "size": sum(folder_size(f) for f in folders), "note": f"{len(objects)} objects: item.yaml + photos",
                 "library": True})
    return rows


# ---------------------------------------------------------------- pictures of the objects
def object_pictures(objects: dict, records: list[dict], dataset: Path, eval_result: dict | None) -> dict:
    """id -> RGB picture: l17 (or first) record's crop for train, l17 test picture's box for test, else thumb."""
    pictures = {}
    frames = dataset / "items" / "yolo" / "images"
    first = {}
    for r in records:
        item = r.get("item_id")
        if item and r.get("item_box") and (frames / f"pick_{r['time']}.jpg").exists():
            if item not in first or (r.get("position") == PICTURE_POSITION and first[item].get("position") != PICTURE_POSITION):
                first[item] = r
    test_box = {}
    if eval_result:
        for p in eval_result["pictures"]:
            if p["box"] and (p["item"] not in test_box or p["position"] == PICTURE_POSITION):
                if p["item"] not in test_box or test_box[p["item"]][0] != PICTURE_POSITION:
                    test_box[p["item"]] = (p["position"], p["box"])
    for item_id, item in objects.items():
        image = None
        if item["split"] == "train" and item_id in first:
            r = first[item_id]
            image = crop_box(load_rgb(frames / f"pick_{r['time']}.jpg"), r["item_box"], 0.1)
        elif item["split"] == "test" and item_id in test_box:
            position, box = test_box[item_id]
            image = crop_box(load_rgb(dataset / "test_images" / item_id / f"{position}_front.jpg"), box, 0.1)
        if image is None:
            for name in ("tray.jpg", "thumb.jpg"):
                if (item["dir"] / name).exists():
                    image = load_rgb(item["dir"] / name)
                    break
        pictures[item_id] = image
    return pictures


# ---------------------------------------------------------------- drawing
def draw(figure_data: dict, out: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.gridspec import GridSpec

    d = figure_data
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#444", "text.color": "#1d1d1f"})
    rows = tile_rows(d)
    fig = plt.figure(figsize=(30, 29 + (rows - 1) * 3.4), dpi=100, facecolor="white")
    grid = GridSpec(5, 1, figure=fig, height_ratios=[1.6, 3.6, 3.9, 6.4 + (rows - 1) * 3.2, 11.5], hspace=0.12,
                    left=0.025, right=0.975, top=0.98, bottom=0.03)

    # --- title
    ax = fig.add_subplot(grid[0])
    ax.axis("off")
    ax.text(0, 0.78, "Cleany: data, objects and model results", fontsize=44, fontweight="bold", va="center")
    ax.text(0, 0.30, f"{d['when']}   |   dataset {d['dataset']}   |   detector {d['yolo_name']}   |   "
                     f"pick model {d['act_name']}   |   classifier {d['backbone']}", fontsize=17, color="#555", va="center")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    # --- the four datasets / models
    c = d["counts"]
    cards = [
        ("ACT pick model", f"{c['episodes']}", "episodes",
         [f"{c['frames']:,} frames at {c['fps']} fps ({c['frames'] / c['fps'] / 60:.0f} min)",
          "  ".join(f"{k} {v}" for k, v in sorted(c["episodes_by_material"].items())),
          f"{d['n_train']} train objects"]),
        ("YOLO detector", f"{c['yolo_images']}", "labelled frames",
         [f"{c['yolo_boxes']} boxes, {c['yolo_empty']} empty-tray frames", "one class: item",
          "val split: every 5th frame"]),
        ("DINO gallery", f"{c['gallery_embeddings']}", "embeddings",
         [f"{sum(c['crops'].values())} real crops x {c['gallery_embeddings'] // max(sum(c['crops'].values()), 1)}"
          f" (1 original + {c['gallery_embeddings'] // max(sum(c['crops'].values()), 1) - 1} augmented copies)",
          "  ".join(f"{k} {v}" for k, v in sorted(c["crops"].items())) + f"; {c['gallery_objects']} train objects",
          "only our own box crops, no external dataset; no TEST object"]),
        ("Recorded objects", f"{d['n_train'] + d['n_test']}", "objects",
         [f"{d['n_train']} train, {d['n_test']} test",
          "  ".join(f"{k} {v}" for k, v in sorted(d['class_counts'].items())),
          f"{c['test_pictures']} test pictures"]),
    ]
    sub = grid[1].subgridspec(1, 4, wspace=0.03)
    for i, (title, number, unit, lines) in enumerate(cards):
        ax = fig.add_subplot(sub[i])
        ax.set_facecolor("#f4f5f7")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.text(0.05, 0.88, title, fontsize=24, fontweight="bold", va="center", transform=ax.transAxes)
        ax.text(0.05, 0.64, number, fontsize=58, fontweight="bold", va="center", color="#1a56a0", transform=ax.transAxes)
        ax.text(0.05, 0.43, unit, fontsize=22, va="center", color="#444", transform=ax.transAxes)
        for j, line in enumerate(lines):
            ax.text(0.05, 0.28 - j * 0.095, line, fontsize=15, va="center", color="#333", transform=ax.transAxes)

    # --- objects
    draw_stats(fig, grid[2], d["stats"])
    objects_grid = grid[3].subgridspec(1, 2, wspace=0.08)
    for side, split in enumerate(("train", "test")):
        ids = d["ids"][split]
        cell = objects_grid[side].subgridspec(rows + 1, TILES_PER_ROW, height_ratios=[0.9] + [1] * rows,
                                              hspace=0.42, wspace=0.1)
        head = fig.add_subplot(cell[0, :])
        head.axis("off")
        label = "TRAIN objects" if split == "train" else "TEST objects (held out)"
        head.set_xlim(0, 1)
        head.set_ylim(0, 1)
        head.text(0, 0.72, f"{label}: {len(ids)}", fontsize=28, fontweight="bold", va="center")
        head.text(0, 0.38, "picture: the object lying in the centre, top up (l17), else its first record\n"
                           "number under the name: episodes (train) / test pictures (test)", fontsize=13,
                  color="#555", va="center", linespacing=1.5)
        for k, cls_name in enumerate(("metal", "plastic", "other")):
            head.add_patch(plt.Rectangle((0.0 + k * 0.17, 0.0), 0.02, 0.1, color=CLASS_COLOR[cls_name], clip_on=False))
            head.text(0.025 + k * 0.17, 0.05, cls_name, fontsize=13, va="center")
        for n, item_id in enumerate(ids):
            draw_tile(fig.add_subplot(cell[1 + n // TILES_PER_ROW, n % TILES_PER_ROW]), d, item_id, 15)
    # --- results
    results = grid[4].subgridspec(1, 2, width_ratios=[1.35, 1], wspace=0.12)
    draw_classifier(fig, results[0], d)
    draw_detector(fig, results[1], d)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100, facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


def tile_rows(d: dict) -> int:
    """Rows of object pictures: the side (train or test) with the most objects decides, so both sides share one
    tile size and their rows line up."""
    return max(1, *(-(-len(d["ids"][split]) // TILES_PER_ROW) for split in ("train", "test")))


def wrap_name(item_id: str, width: int = 13) -> str:
    """p-keratine-lpp-shampoo -> p-keratine-lpp-\nshampoo: long names in two lines (split at a hyphen), so the
    names of neighbouring tiles do not run into each other."""
    lines = [""]
    for part in item_id.split("-"):
        if lines[-1] and len(lines[-1]) + 1 + len(part) > width:
            lines[-1] += "-"
            lines.append(part)
        else:
            lines[-1] += ("-" if lines[-1] else "") + part
    return "\n".join(lines)


def draw_tile(ax, d, item_id: str, fontsize: int):
    """The picture of one object in a square tile with its class colour, its name and its record count."""
    item, image = d["objects"][item_id], d["pictures"].get(item_id)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_facecolor("#e9eaee")
    ax.set_box_aspect(1)  # square tiles; the picture keeps its own proportions inside
    for spine in ax.spines.values():
        spine.set_edgecolor(CLASS_COLOR[item["class"]])
        spine.set_linewidth(5)
    if image is not None:
        ax.imshow(image, aspect="equal")
    ax.set_title(f"{wrap_name(item_id)}\n{d['recorded'].get(item_id, 0)}", fontsize=fontsize, pad=4, fontweight="bold")


def draw_stats(fig, spec, rows):
    """The statistics table: one line per part of the data, and the totals."""
    ax = fig.add_subplot(spec)
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    columns = [("Data", 0.0, "left"), ("Recordings", 0.30, "right"), ("Pictures", 0.40, "right"),
               ("Recorded time", 0.53, "right"), ("Size on disk", 0.65, "right"), ("What", 0.68, "left")]
    top = 0.90
    ax.text(0, 1.0, "Statistics", fontsize=28, fontweight="bold", va="center")
    for name, x, align in columns:
        ax.text(x, top - 0.07, name, fontsize=16, fontweight="bold", ha=align, va="center", color="#555")
    ax.plot([0, 1], [top - 0.15] * 2, color="#bbb", lw=1.5)
    data = [r for r in rows if not r.get("library")]
    total = {"name": "TOTAL data (without library)", "recordings": sum(r["recordings"] for r in data),
             "pictures": sum(r["pictures"] for r in data), "minutes": sum(r["minutes"] for r in data),
             "size": sum(r["size"] for r in data), "note": ""}
    lines = [(r, False) for r in rows] + [(total, True)]
    step = (top - 0.22) / max(len(lines), 1)
    for k, (r, bold) in enumerate(lines):
        y = top - 0.24 - k * step
        weight = "bold" if bold else "normal"
        cells = [r["name"], f"{r['recordings']:,}" if r["recordings"] else "-", f"{r['pictures']:,}",
                 f"{r['minutes']:.1f} min" if r["minutes"] else "-", human(r["size"]), r["note"]]
        for (name, x, align), text in zip(columns, cells):
            ax.text(x, y, text, fontsize=17 if name != "What" else 14, fontweight=weight, ha=align, va="center",
                    color="#555" if name == "What" else "#1d1d1f")
        if bold:
            ax.plot([0, 1], [y + step * 0.5] * 2, color="#bbb", lw=1.5)


def shift(ax, share: float):
    """Leave `share` of the axes' width on the left for the labels, and keep the bottom for the notes."""
    pos = ax.get_position()
    ax.set_position([pos.x0 + pos.width * share, pos.y0 + pos.height * 0.14, pos.width * (1 - share),
                     pos.height * 0.72])


def draw_classifier(fig, spec, d):
    cls = d["classifier"]
    ax = fig.add_subplot(spec)
    shift(ax, 0.30)
    per = cls["per_object"] if cls else {}
    ids = [i for i in d["ids"]["test"] if i in per]
    ax.set_title("DINO classifier on the TEST pictures (front camera, arm at home)", fontsize=24,
                 fontweight="bold", loc="left", pad=62, x=-0.40)
    if not cls or not ids:
        ax.text(0.5, 0.5, "no test pictures recorded yet", ha="center", fontsize=22, transform=ax.transAxes)
        ax.axis("off")
        return
    total = {k: sum(per[i][k] for i in ids) for k in ("right", "other", "wrong")}
    n_all = sum(total.values())
    rows = ids + ["ALL TEST PICTURES"]
    values = [per[i] for i in ids] + [total]
    y = np.arange(len(rows))[::-1]
    left = np.zeros(len(rows))
    for key, colour, name in (("right", RIGHT, "right bin"), ("other", OTHER, "sent to other (a person sorts it)"),
                              ("wrong", WRONG, "wrong bin")):
        share = np.array([v[key] / max(sum(v.values()), 1) * 100 for v in values])
        ax.barh(y, share, left=left, color=colour, height=0.62, label=name)
        for yi, s, l, v in zip(y, share, left, values):
            if s >= 7:
                ax.text(l + s / 2, yi, f"{s:.0f}%\n{v[key]}", ha="center", va="center", color="white", fontsize=13,
                        fontweight="bold")
        left += share
    ax.set_yticks(y)
    labels = [f"{i}  ({d['objects'][i]['class']}, {sum(per[i].values())} pic.)" for i in ids]
    labels.append(f"ALL  ({n_all} pictures)")
    ax.set_yticklabels(labels, fontsize=14)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of the object's test pictures", fontsize=14)
    ax.tick_params(axis="x", labelsize=13)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=14, frameon=False)
    rule = (f"rule: DINO linear probe, other if the top class is below {cls['min_confidence']:.2f}" if cls.get("probe")
            else f"rule: nearest {3} gallery crops, other if farther than {cls['max_distance']}")
    notes = [rule,
             "how to grade it is not decided: the three shares are shown, no single score"]
    if cls["no_box"]:
        notes.append("no YOLO box found (counted as sent to other): " +
                     ", ".join(f"{k} {v}" for k, v in cls["no_box"].items()))
    ax.text(-0.40, -0.12, "\n".join(notes), transform=ax.transAxes, fontsize=13, color="#555", va="top")


def detector_rows(d: dict) -> list[tuple[str, str, str, list]]:
    """(long label, short label, colour, [precision, recall, mAP50, mAP75, mAP50-95]) of every detector score."""
    rows = []
    for key, long_label, short_label, colour in (
            ("stock", "stock Ultralytics yolo26n (COCO), TEST pictures", "stock yolo26n", "#8a8a8a"),
            ("ours", "our YOLO, TEST pictures", "our YOLO", "#1a56a0")):
        v = (d["yolo_val"] or {}).get(key)
        if v:
            rows.append((f"{long_label} ({v['images']})", short_label, colour,
                         [v["precision"], v["recall"], v["mAP50"], v["mAP75"], v["mAP50-95"]]))
    if d["yolo_checkpoint"]:
        m = d["yolo_checkpoint"]
        rows.append(("our YOLO, Ultralytics val of its training run", "training val", "#9db8d9",
                     [m["metrics/precision(B)"], m["metrics/recall(B)"], m["metrics/mAP50(B)"], None,
                      m["metrics/mAP50-95(B)"]]))
    return rows


def draw_detector(fig, spec, d):
    ax = fig.add_subplot(spec)
    shift(ax, 0.12)
    ax.set_title("YOLO detector metrics (box, one class `item`)", fontsize=24, fontweight="bold", loc="left", pad=120,
                 x=-0.12)
    series = [(long_label, colour, values) for long_label, _, colour, values in detector_rows(d)]
    names = ["precision", "recall", "mAP50", "mAP75", "mAP50-95"]
    height = 0.8 / max(len(series), 1)
    y = np.arange(len(names))[::-1]
    for k, (label, colour, values) in enumerate(series):
        offset = (k - (len(series) - 1) / 2) * height
        for yi, value in zip(y, values):
            if value is None:
                continue
            ax.barh(yi + offset, value, height=height * 0.92, color=colour, label=label if yi == y[0] else None)
            ax.text(value + 0.012, yi + offset, f"{value:.3f}", va="center", fontsize=15, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=17)
    ax.set_xlim(0, 1.12)
    ax.tick_params(axis="x", labelsize=13)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1, fontsize=14, frameon=False)
    notes = []
    notes.append("TEST boxes: drafted from the tray change (no detector), checked picture by picture")
    notes.append("mAP50 / mAP75: boxes counted right at IoU 0.5 / 0.75; mAP50-95: mean over IoU 0.5 ... 0.95")
    notes.append("the training run's own split holds objects that are also in train: optimistic")
    ax.text(-0.12, -0.12, "\n".join(notes), transform=ax.transAxes, fontsize=13, color="#555", va="top")


def draw_compact(d: dict, out: Path):
    """The same facts without the statistics table and without small text: numbers, labels and the pictures."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.gridspec import GridSpec

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": "#1d1d1f"})
    rows = tile_rows(d)
    # the classifier lists one line per test object below its totals: the section reaches down as far as the list
    listed = len([i for i in d["ids"]["test"] if d["classifier"] and i in d["classifier"]["per_object"]])
    bottom = min(0.0, 0.27 - (listed - 1) * 0.075 - 0.05)
    fig = plt.figure(figsize=(30, 18.5 + (rows - 1) * 3.6 - bottom * 4.2 * 1.52), dpi=100, facecolor="white")
    grid = GridSpec(4, 1, figure=fig, height_ratios=[1.1, 2.3, 4.6 + (rows - 1) * 2.4, 4.2 * (1 - bottom)], hspace=0.12,
                    left=0.025, right=0.975, top=0.975, bottom=0.03)
    c = d["counts"]
    ax = fig.add_subplot(grid[0])
    ax.axis("off")
    ax.text(0, 0.65, "Cleany: data and model results", fontsize=46, fontweight="bold", va="center")
    ax.text(0, 0.12, f"{d['when'][:10]}   {d['dataset']}   YOLO {d['yolo_name'][-13:]}   "
                     f"ACT {d['act_name'][-13:]}   DINOv3", fontsize=24, color="#555", va="center")

    # dataset size, entries and split
    train_size = sum(r["size"] for r in d["stats"] if "train" in r["name"])
    test_size = sum(r["size"] for r in d["stats"] if "test" in r["name"])
    tiles = [(f"{c['episodes']}", f"episodes, {sum(r['minutes'] for r in d['stats']):.0f} min"),
             (f"{c['yolo_images']}", "YOLO frames"),
             (f"{c['gallery_embeddings']}", f"DINO embeddings ({sum(c['crops'].values())} crops)"),
             (f"{d['n_train']} | {d['n_test']}", "train | test objects"),
             (f"{c['test_pictures']}", "test pictures"),
             (f"{train_size / 2**20:.0f} | {test_size / 2**20:.0f} MB", "train | test size")]
    sub = grid[1].subgridspec(1, len(tiles), wspace=0.04)
    for i, (number, label) in enumerate(tiles):
        ax = fig.add_subplot(sub[i])
        ax.set_facecolor("#f4f5f7")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.text(0.5, 0.60, number, fontsize=40 if len(number) > 9 else 54, fontweight="bold", color="#1a56a0",
                ha="center", va="center", transform=ax.transAxes)
        ax.text(0.5, 0.20, label, fontsize=21, ha="center", va="center", color="#333", transform=ax.transAxes,
                wrap=True)

    # objects
    objects = grid[2].subgridspec(1, 2, wspace=0.08)
    for side, split in enumerate(("train", "test")):
        cell = objects[side].subgridspec(rows + 1, TILES_PER_ROW, height_ratios=[0.22] + [1] * rows, hspace=0.25,
                                         wspace=0.1)
        head = fig.add_subplot(cell[0, :])
        head.axis("off")
        head.text(0, 0.4, f"{split.upper()} objects: {len(d['ids'][split])}", fontsize=32, fontweight="bold",
                  va="center")
        for n, item_id in enumerate(d["ids"][split]):
            draw_tile(fig.add_subplot(cell[1 + n // TILES_PER_ROW, n % TILES_PER_ROW]), d, item_id, 20)

    # performance
    perf = grid[3].subgridspec(1, 2, width_ratios=[1, 1], wspace=0.06)
    ax = fig.add_subplot(perf[0])
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(bottom, 1)
    ax.text(0, 0.95, "DINO classifier, test pictures", fontsize=30, fontweight="bold", va="center")
    cls = d["classifier"]
    if cls:
        per = cls["per_object"]
        total = {k: sum(v[k] for v in per.values()) for k in ("right", "other", "wrong")}
        n_all = max(sum(total.values()), 1)
        for i, (key, colour, label) in enumerate((("right", RIGHT, "right bin"), ("other", OTHER, "to other"),
                                                  ("wrong", WRONG, "wrong bin"))):
            x = i / 3
            ax.text(x, 0.68, f"{total[key] / n_all:.0%}", fontsize=62, fontweight="bold", color=colour, va="center")
            ax.text(x, 0.45, f"{label}  ({total[key]})", fontsize=23, va="center")
        for k, item_id in enumerate(i for i in d["ids"]["test"] if i in per):
            v = per[item_id]
            ax.text(0, 0.27 - k * 0.075, f"{item_id}", fontsize=22, va="center")
            ax.text(0.60, 0.27 - k * 0.075, f"{v['right'] / max(sum(v.values()), 1):.0%} right", fontsize=22,
                    fontweight="bold", va="center", ha="right")
            ax.text(0.99, 0.27 - k * 0.075, f"{sum(v.values())} pictures", fontsize=22, va="center", ha="right")
    ax = fig.add_subplot(perf[1])
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(bottom, 1)
    ax.text(0, 0.95, "YOLO detector", fontsize=30, fontweight="bold", va="center")
    names = ["precision", "recall", "mAP50", "mAP75", "mAP50-95"]
    xs = [0.43 + 0.13 * i for i in range(len(names))]
    for x, name in zip(xs, names):
        ax.text(x, 0.74, name, fontsize=19, fontweight="bold", ha="center", va="center", color="#555")
    rows = [(short, values, colour) for _, short, colour, values in detector_rows(d)]
    for r, (label, values, colour) in enumerate(rows):
        y = 0.56 - r * 0.19
        ax.text(0, y, label, fontsize=24, fontweight="bold", va="center", color=colour)
        for x, value in zip(xs, values):
            ax.text(x, y, "-" if value is None else f"{value:.3f}", fontsize=31, fontweight="bold", ha="center",
                    va="center", color=colour)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100, facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


# ---------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default="pick_v2")
    parser.add_argument("--yolo", default="latest", help="path of a best.pt, a Hub repo id, or `latest` (newest)")
    parser.add_argument("--act", default="latest", help="name shown for the pick model (latest or a repo id)")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "outputs" / "results" / "results_overview.png")
    parser.add_argument("--device", default=None)
    parser.add_argument("--skip-yolo-val", action="store_true")
    parser.add_argument("--skip-classifier", action="store_true")
    parser.add_argument("--max-test", type=int, default=None, help="classify only the first N test pictures")
    args = parser.parse_args()

    import torch

    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    dataset = PROJECT_ROOT / "data" / args.dataset
    from models import latest, resolve

    if args.yolo == "latest":
        from huggingface_hub import hf_hub_download

        yolo_name = latest("yolo")
        yolo_path = hf_hub_download(yolo_name, "best.pt")
    else:
        yolo_name, yolo_path = args.yolo, resolve(args.yolo) if args.yolo.count("/") != 2 else resolve(args.yolo)
    act_name = latest("pick") if args.act == "latest" else args.act
    print(f"device {device}; detector {yolo_name}; pick model {act_name}")

    objects = load_objects()
    records = read_jsonl(dataset / "items" / "records.jsonl")
    recorded = Counter(r["item_id"] for r in records if r.get("item_id") and r.get("kind") == "episode")
    recorded.update(Counter(item for item, _ in {(p["item_id"], p["position"]) for p in
                                                  read_jsonl(dataset / "test_images" / "manifest.jsonl")}))
    counts = dataset_counts(dataset, records)

    classifier = None if args.skip_classifier else evaluate_classifier(dataset, objects, yolo_path, device, args.max_test)
    yolo_val = None if args.skip_yolo_val else {
        "stock": validate_detector(dataset, "yolo26n.pt", device, single_cls=True),
        "ours": validate_detector(dataset, yolo_path, device)}
    checkpoint, _ = checkpoint_metrics(yolo_path)
    detect = None
    if classifier and classifier["pictures"]:
        detect = sum(1 for p in classifier["pictures"] if p["box"]) / len(classifier["pictures"])

    # only objects that were recorded (episodes for train, pictures for test): no tiles for empty library entries
    objects = {i: o for i, o in objects.items() if recorded.get(i)}
    ids = {split: sorted((i for i, o in objects.items() if o["split"] == split),
                         key=lambda i: (objects[i]["class"], i)) for split in ("train", "test")}
    figure_data = {
        "when": datetime.now().strftime("%Y-%m-%d %H:%M"), "dataset": args.dataset, "yolo_name": yolo_name.split("/")[-1],
        "act_name": act_name.split("/")[-1], "backbone": (classifier or {}).get("backbone", "facebook/dinov3-vitb16"),
        "objects": objects, "ids": ids, "recorded": dict(recorded), "counts": counts,
        "n_train": len(ids["train"]), "n_test": len(ids["test"]),
        "class_counts": dict(Counter(o["class"] for o in objects.values())),
        "pictures": object_pictures(objects, records, dataset, classifier), "stats": dataset_rows(dataset, objects),
        "classifier": classifier, "yolo_val": yolo_val, "yolo_checkpoint": checkpoint, "yolo_detect": detect,
    }
    draw(figure_data, args.out)
    draw_compact(figure_data, args.out.with_name(args.out.stem + "_compact.png"))
    summary = args.out.with_suffix(".json")
    summary.write_text(json.dumps({k: figure_data[k] for k in ("when", "dataset", "yolo_name", "act_name", "counts",
                                   "yolo_val", "yolo_checkpoint", "yolo_detect", "stats")} |
                                  {"classifier": classifier and {k: v for k, v in classifier.items() if k != "pictures"}},
                                  indent=2, default=str) + "\n")
    print(f"Saved {summary}")


if __name__ == "__main__":
    main()
