"""Measure the centre of the drop mechanism from an empty-tray photo and print the config line.

Usage:
    python scripts/tools/drop_center.py [image or video]      # default: assets/empty_tray.jpg
        [--region X0 Y0 X1 Y1] [--out centre.jpg]

A video is read at its 60th frame. Put the printed `drop_center` under `trigger:` in config/box_pipeline.yaml
(it is not written for you: the file's comments stay). --out saves the photo with the slits and the centre drawn.
Run it again if the camera or the mechanism is moved, and record a new dataset: the pick model learns positions
relative to this point.
"""

import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "common"))
import yaml  # noqa: E402
from drop_center import DropCenterError, find_drop_center, find_slits  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", default=str(ROOT / "assets" / "empty_tray.jpg"))
    parser.add_argument("--region", type=int, nargs=4, help="the tray region (default: trigger.tray_region)")
    parser.add_argument("--out")
    args = parser.parse_args()
    region = args.region or yaml.safe_load((ROOT / "config" / "box_pipeline.yaml").read_text())["trigger"]["tray_region"]
    if Path(args.source).suffix.lower() in (".mp4", ".avi", ".mkv", ".mov"):
        cap = cv2.VideoCapture(args.source)
        for _ in range(60):
            ok, frame = cap.read()
    else:
        frame = cv2.imread(args.source)
    if frame is None:
        sys.exit(f"Cannot read {args.source}")
    try:
        x, y = find_drop_center(frame, region)
    except DropCenterError as error:
        sys.exit(f"Error: {error}")
    print(f"slits (x, y, w, h): {find_slits(frame, region)}")
    print(f"\ntrigger:\n  drop_center: [{x}, {y}]")
    if args.out:
        for sx, sy, w, h in find_slits(frame, region):
            cv2.rectangle(frame, (sx, sy), (sx + w, sy + h), (0, 255, 255), 1)
        cv2.drawMarker(frame, (round(x), round(y)), (0, 0, 255), cv2.MARKER_CROSS, 30, 2)
        cv2.imwrite(args.out, frame)


if __name__ == "__main__":
    main()
