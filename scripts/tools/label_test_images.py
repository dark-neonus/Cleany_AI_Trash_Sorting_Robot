"""Draft YOLO boxes for the held-out TEST pictures, from the tray change alone (no detector involved), and
contact sheets to check them by eye.

Usage:
    python scripts/tools/label_test_images.py draft [--dataset pick_v2] [--sheets DIR]
    python scripts/tools/label_test_images.py set <object>/<position> x0 y0 x1 y1 [...]   # fix a box (640x480 pixels)
    python scripts/tools/label_test_images.py grid <object>/<position> ... --sheets DIR   # gridded sheets to read boxes
    python scripts/tools/label_test_images.py write [--dataset pick_v2]                    # drafts + fixes -> .txt

Every test picture holds exactly one object on the empty tray, so its box is where the picture differs from the
empty-tray frames (the median of the recorded `empty_*` frames: the arm hangs into the view at home and is in
them too). The result of `draft` goes to <dataset>/test_images/labels_draft.json; `set` overrides single boxes in
labels_fixed.json; `write` saves <object>/<position>_front.txt next to each picture, YOLO format (class 0 = item,
normalised centre x, y, width, height). The boxes are not hand drawn: sheets are for checking them.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
W, H = 640, 480
ARM_Y = 160  # pixels: the tray starts below the arm's cables
ARM_GROW = 41  # px: the arm mask grows this much to take its cables with it


def reference(dataset: Path) -> np.ndarray:
    frames = sorted((dataset / "items" / "yolo" / "images").glob("empty_*.jpg"))
    if not frames:
        sys.exit(f"Error: no empty_* frames in {dataset / 'items' / 'yolo' / 'images'}")
    return np.median(np.stack([cv2.imread(str(f)) for f in frames]), axis=0).astype(np.uint8)


def draft_box(frame: np.ndarray, ref: np.ndarray, sensitive: bool = False) -> list[float] | None:
    """The largest changed region against the empty tray as [x0, y0, x1, y1], or None.

    The arm (teal) is cut out of the mask: it hangs into the view and moves a little between pictures.
    sensitive (clear plastic, which differs from the tray only slightly): the camera's exposure changes with what
    is on the tray, so the empty-tray frame is first scaled per colour channel by the median gain over parts that
    never change (the strip above the tray and its sides), then a low threshold is used."""
    f, r = frame.astype(np.float32), ref.astype(np.float32)
    if sensitive:
        static = np.zeros(frame.shape[:2], bool)
        static[:90, :], static[:, :60], static[:, 580:] = True, True, True
        gain = np.array([np.median(f[..., c][static] / np.maximum(r[..., c][static], 1)) for c in range(3)])
        diff = np.abs(cv2.GaussianBlur(f, (9, 9), 0) - cv2.GaussianBlur(r * gain, (9, 9), 0)).max(axis=2)
        mask, close = (diff > 14).astype(np.uint8), 25
    else:
        diff = np.abs(cv2.GaussianBlur(f, (11, 11), 0) - cv2.GaussianBlur(r, (11, 11), 0)).max(axis=2)
        mask, close = (diff > 38).astype(np.uint8), 21
    teal = cv2.inRange(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV), (80, 90, 60), (110, 255, 255))
    mask[cv2.dilate(teal, np.ones((ARM_GROW, ARM_GROW), np.uint8)) > 0] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((close, close), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return None
    # a cable of the arm that moved sits above the tray's edge: a region wholly above y=ARM_Y is not an item
    areas = np.where(stats[:, cv2.CC_STAT_TOP] + stats[:, cv2.CC_STAT_HEIGHT] > ARM_Y, stats[:, cv2.CC_STAT_AREA], 0)
    areas[0] = 0
    best = int(np.argmax(areas))
    x, y, w, h, area = stats[best]
    return [float(x), float(y), float(x + w), float(y + h)] if area > 600 else None


def is_clear(dataset: Path, item_id: str) -> bool:
    """Clear plastic bottles need the sensitive mask (the item.yaml kind is `bottle` and its class `plastic`)."""
    import yaml

    for split in ("test", "train"):
        path = PROJECT_ROOT / "objects" / split / item_id / "item.yaml"
        if path.exists():
            item = yaml.safe_load(path.read_text())
            return item.get("kind") == "bottle" and item.get("class") == "plastic"
    return False


def pictures(dataset: Path) -> list[Path]:
    return sorted((dataset / "test_images").glob("*/*_front.jpg"))


def key(path: Path) -> str:
    return f"{path.parent.name}/{path.name.removesuffix('_front.jpg')}"


def draft(dataset: Path, sheets: Path | None):
    ref = reference(dataset)
    boxes = {}
    for path in pictures(dataset):
        boxes[key(path)] = draft_box(cv2.imread(str(path)), ref, is_clear(dataset, path.parent.name))
    (dataset / "test_images" / "labels_draft.json").write_text(json.dumps(boxes, indent=1) + "\n")
    print(f"{len(boxes)} pictures, {sum(b is None for b in boxes.values())} without a box")
    if sheets:
        make_sheets(dataset, boxes, sheets)


def current_boxes(dataset: Path) -> dict:
    root = dataset / "test_images"
    boxes = json.loads((root / "labels_draft.json").read_text())
    if (root / "labels_fixed.json").exists():
        boxes.update(json.loads((root / "labels_fixed.json").read_text()))
    return boxes


def make_sheets(dataset: Path, boxes: dict, out: Path, per_sheet: int = 24, columns: int = 6):
    out.mkdir(parents=True, exist_ok=True)
    keys = sorted(boxes)
    for sheet, start in enumerate(range(0, len(keys), per_sheet)):
        tiles = []
        for k in keys[start:start + per_sheet]:
            obj, position = k.split("/")
            image = cv2.imread(str(dataset / "test_images" / obj / f"{position}_front.jpg"))
            if boxes[k]:
                x0, y0, x1, y1 = (int(v) for v in boxes[k])
                cv2.rectangle(image, (x0, y0), (x1, y1), (0, 0, 255), 3)
            image = cv2.resize(image, (400, 300))
            cv2.rectangle(image, (0, 0), (400, 26), (0, 0, 0), -1)
            cv2.putText(image, k, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(image)
        while len(tiles) % columns:
            tiles.append(np.zeros_like(tiles[0]))
        rows = [np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)]
        cv2.imwrite(str(out / f"sheet_{sheet:02d}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"Sheets in {out}")


def grid_sheets(dataset: Path, keys: list[str], out: Path, per_sheet: int = 12, columns: int = 4, step: int = 40):
    """Sheets with a labelled pixel grid (640x480 coordinates, a line every `step` px) to read boxes off by eye;
    the current box is drawn thin in red."""
    out.mkdir(parents=True, exist_ok=True)
    boxes = current_boxes(dataset)
    scale = 1.0
    for sheet, start in enumerate(range(0, len(keys), per_sheet)):
        tiles = []
        for k in keys[start:start + per_sheet]:
            obj, position = k.split("/")
            image = cv2.imread(str(dataset / "test_images" / obj / f"{position}_front.jpg"))
            image = cv2.resize(image, (int(W * scale), int(H * scale)))
            for v in range(step, W, step):
                strong = v % (2 * step) == 0
                cv2.line(image, (v, 0), (v, H), (0, 255, 255) if strong else (255, 200, 0), 1)
                if strong:
                    cv2.putText(image, str(v), (v + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1, cv2.LINE_AA)
            for v in range(step, H, step):
                strong = v % (2 * step) == 0
                cv2.line(image, (0, v), (W, v), (0, 255, 255) if strong else (255, 200, 0), 1)
                if strong:
                    cv2.putText(image, str(v), (2, v - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1, cv2.LINE_AA)
            if boxes.get(k):
                x0, y0, x1, y1 = (int(v) for v in boxes[k])
                cv2.rectangle(image, (x0, y0), (x1, y1), (0, 0, 255), 2)
            cv2.rectangle(image, (W - 150, H - 24), (W, H), (0, 0, 0), -1)
            cv2.putText(image, k, (W - 146, H - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(image)
        while len(tiles) % columns:
            tiles.append(np.zeros_like(tiles[0]))
        rows = [np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)]
        cv2.imwrite(str(out / f"grid_{sheet:02d}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Grid sheets in {out}")


def write(dataset: Path):
    boxes = current_boxes(dataset)
    written = 0
    for path in pictures(dataset):
        box = boxes.get(key(path))
        if not box:
            print(f"no box: {key(path)} (no label file)")
            continue
        x0, y0, x1, y1 = box
        line = f"0 {(x0 + x1) / 2 / W:.6f} {(y0 + y1) / 2 / H:.6f} {(x1 - x0) / W:.6f} {(y1 - y0) / H:.6f}\n"
        path.with_suffix(".txt").write_text(line)
        written += 1
    print(f"Wrote {written} label files next to the pictures")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["draft", "set", "write", "sheets", "grid"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--dataset", default="pick_v2")
    parser.add_argument("--sheets", type=Path)
    options = parser.parse_args()
    dataset = PROJECT_ROOT / "data" / options.dataset
    if options.command == "draft":
        draft(dataset, options.sheets)
    elif options.command == "sheets":
        make_sheets(dataset, current_boxes(dataset), options.sheets or PROJECT_ROOT / "outputs" / "test_labels_sheets")
    elif options.command == "grid":
        grid_sheets(dataset, options.args, options.sheets or PROJECT_ROOT / "outputs" / "test_labels_sheets")
    elif options.command == "set":
        fixed_path = dataset / "test_images" / "labels_fixed.json"
        fixed = json.loads(fixed_path.read_text()) if fixed_path.exists() else {}
        values = options.args
        for i in range(0, len(values), 5):
            fixed[values[i]] = [float(v) for v in values[i + 1:i + 5]]
        fixed_path.write_text(json.dumps(fixed, indent=1) + "\n")
        print(f"{len(fixed)} fixed boxes")
    else:
        write(dataset)


if __name__ == "__main__":
    main()
