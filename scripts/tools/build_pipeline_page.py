"""Build pipeline.html: the explorable picture of how our pipeline works, from real data.

Usage:
    python scripts/tools/build_pipeline_page.py [--out pipeline.html] [--device cpu]

Every block of the page shows what it does to the data of a recorded v2 example (Hell Classic at three of the
start positions): the tray-change mask, YOLO's boxes, the crop DINO gets and what DINO sees in it, the item's
position relative to the drop mechanism, and the 45 steps ACT plans, drawn over the front camera. The pictures and
numbers are produced here by running our own models and code (pipeline_page_data.py) and embedded in the page, which
is one self-contained file. The page itself is scripts/tools/pipeline_page.template.html.
"""

from __future__ import annotations

import argparse
import base64
import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline_page_data as d  # noqa: E402

ROOT = d.ROOT
HF = Path.home() / ".cache" / "huggingface" / "hub"
GREEN, ORANGE, CYAN, WHITE = (60, 220, 60), (255, 171, 0), (0, 200, 255), (255, 255, 255)


def uri(image: np.ndarray, quality: int = 88, rgb: bool = True) -> str:
    bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR) if rgb else image
    ok, data = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return "data:image/jpeg;base64," + base64.b64encode(data.tobytes()).decode()


def png_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def text(img, s, org, scale=0.6, color=WHITE, thick=2, back=True):
    (w, h), base = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
    x, y = int(org[0]), int(org[1])
    if back:
        cv2.rectangle(img, (x - 3, y - h - 5), (x + w + 3, y + base), (16, 16, 16), -1)
    cv2.putText(img, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


def overlay_change(home, tc):
    out = home.copy()
    mask = tc["mask"].astype(bool)
    out[mask] = (0.45 * out[mask] + 0.55 * np.array(ORANGE)).astype(np.uint8)
    x0, y0, x1, y1 = tc["region"]
    cv2.rectangle(out, (x0, y0), (x1, y1), (150, 150, 150), 1)
    text(out, "tray region", (x0 + 6, y0 + 20), 0.5, (200, 200, 200), 1)
    if tc["box"]:
        b = [int(v) for v in tc["box"]]
        cv2.rectangle(out, (b[0], b[1]), (b[2], b[3]), ORANGE, 2)
        text(out, "changed", (b[0], max(b[1] - 6, 16)), 0.55, ORANGE)
    return out


def overlay_yolo(home, y):
    out = home.copy()
    for det in y["boxes"]:
        b = [int(v) for v in det["box"]]
        cv2.rectangle(out, (b[0], b[1]), (b[2], b[3]), GREEN, 3)
        text(out, f"{det['class']} {det['conf']:.2f}", (b[0], max(b[1] - 8, 18)), 0.65, GREEN)
    return out


def overlay_relative(home, box, drop):
    out = home.copy()
    x0, y0, x1, y1 = [int(v) for v in box]
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    cv2.rectangle(out, (x0, y0), (x1, y1), GREEN, 2)
    dc = (int(drop[0]), int(drop[1]))
    cv2.drawMarker(out, dc, CYAN, cv2.MARKER_CROSS, 44, 3)
    cv2.circle(out, dc, 7, CYAN, -1)
    cv2.arrowedLine(out, dc, (int(cx), int(cy)), ORANGE, 4, tipLength=0.12)
    cv2.circle(out, (int(cx), int(cy)), 6, ORANGE, -1)
    text(out, "drop centre", (dc[0] - 45, dc[1] - 26), 0.55, CYAN)
    text(out, "item centre", (int(cx) - 45, int(cy) + 34), 0.55, ORANGE)
    cv2.line(out, (x0, y1 + 14), (x1, y1 + 14), WHITE, 1)
    cv2.line(out, (x1 + 14, y0), (x1 + 14, y1), WHITE, 1)
    text(out, f"w {x1 - x0}px", (x0, min(y1 + 34, 470)), 0.5, WHITE, 1)
    text(out, f"h {y1 - y0}px", (min(x1 + 20, 560), (y0 + y1) // 2), 0.5, WHITE, 1)
    return out


def overlay_plan(front, px, heights, gripper):
    """The plan's fingertip path over the camera: bright now, fading with time."""
    out = front.copy()
    layer = out.copy()
    n = len(px)
    for i in range(n - 1):
        a = (int(px[i][0]), int(px[i][1])), (int(px[i + 1][0]), int(px[i + 1][1]))
        fade = 1 - i / n
        color = (int(255 * fade), int(200 * fade + 40 * (1 - fade)), int(60 + 195 * (1 - fade)))
        cv2.line(layer, a[0], a[1], color, 3, cv2.LINE_AA)
    out = cv2.addWeighted(layer, 0.85, out, 0.15, 0)
    for i in range(n):
        fade = 1 - i / n
        r = int(3 + 6 * fade)
        c = (int(255 * fade), int(210 * fade), int(60))
        cv2.circle(out, (int(px[i][0]), int(px[i][1])), r, c, -1, cv2.LINE_AA)
    text(out, "now", (int(px[0][0]) - 20, int(px[0][1]) - 14), 0.55, (255, 255, 255))
    text(out, "+1.5 s", (int(px[-1][0]) + 10, int(px[-1][1]) + 22), 0.55, (200, 200, 255))
    return out


def per_example(position, cfg, yolo_path, policy, gm, facts):
    ex = d.example(position)
    empty = d.empty_tray()
    tc = d.tray_change(cfg, empty, ex["home"])
    y = d.yolo_run(yolo_path, ex["home"], cfg["detector"]["conf"])
    from box_logic import crop_box

    box = y["boxes"][0]["box"]
    crop = crop_box(ex["home"], box, cfg["classifier"]["crop_pad"])
    dn = d.dino_run(cfg, crop)
    drop = cfg["trigger"]["drop_center"]
    from item_box import item_features

    rel = item_features(np.array(box, np.float32), np.array(drop, np.float32))
    state = d.state_of(ex["episode"])
    plan = d.act_plan(policy, state, ex["front"], ex["wrist"])
    pi = d.plan_to_image(plan, gm)
    recorded = np.array(ex["record"]["item_box"])
    pca = cv2.resize(dn["pca"], (224, 224), interpolation=cv2.INTER_NEAREST)
    return {
        "_yolo": y, "_dino": dn,
        "position": position, "episode": ex["episode"], "recorded_box": recorded.round(1).tolist(),
        "images": {"home": uri(ex["home"]), "change": uri(overlay_change(ex["home"], tc)),
                   "yolo": uri(overlay_yolo(ex["home"], y)), "crop": uri(crop), "dinoin": uri(dn["input"]),
                   "pca": uri(pca), "rel": uri(overlay_relative(ex["home"], box, drop)),
                   "front": uri(ex["front"]), "wrist": uri(ex["wrist"]),
                   "plan": uri(overlay_plan(ex["front"], pi["px"], pi["height"], pi["gripper"]))},
        "tray_change": {"box": tc["box"], "cells": tc["cells"]},
        "yolo": {"boxes": y["boxes"]},
        "crop_size": [int(crop.shape[1]), int(crop.shape[0])],
        "dino": {"decision": dn["decision"], "neighbours": dn["neighbours"]},
        "relative": {"drop": drop, "box": [round(float(v), 1) for v in box], "features": [round(float(v), 4) for v in rel]},
        "state": [round(float(v), 4) for v in state],
        "plan": {"px": pi["px"].round(1).tolist(), "height": pi["height"].round(2).tolist(),
                 "gripper": pi["gripper"].round(1).tolist(), "joints": pi["joints"]},
        "item_px": ((recorded[:2] + recorded[2:]) / 2).round(1).tolist(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "pipeline.html")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    cfg = d.config()
    yolo_path = sorted(glob.glob(str(HF / "models--cleany-ai--setupv3_yolo_*" / "snapshots" / "*" / "best.pt")))[-1]
    act_path = sorted(glob.glob(str(HF / "models--cleany-ai--setupv3_act_dino_pick_*" / "snapshots" / "*")))[-1]
    yolo_name = Path(yolo_path).parents[2].name.removeprefix("models--").replace("--", "/")
    act_name = Path(act_path).parents[1].name.removeprefix("models--").replace("--", "/")
    print("YOLO", yolo_name, "| ACT", act_name)

    policy = d.act_load(act_path, args.device)
    facts = d.act_facts(policy)
    gm = d.ground_map()
    examples = {p: per_example(p, cfg, yolo_path, policy, gm, facts) for p in d.EXAMPLES}
    first = examples[d.EXAMPLES[0]]
    yolo, dino = first["_yolo"], first["_dino"]
    for e in examples.values():
        e.pop("_yolo"), e.pop("_dino")

    records = d.records()
    import pandas as pd

    frames = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(d.V2 / "episodes/data/**/*.parquet"), recursive=True))])
    v1_yolo = len(list((ROOT / "data/pick/items/yolo/images").glob("pick_*.jpg")))
    v2_yolo = len(list((d.V2 / "items/yolo/images").glob("pick_*.jpg")))
    data = {
        "examples": examples, "order": list(d.EXAMPLES), "item": d.EXAMPLE_ITEM,
        "shared": {"empty": uri(d.empty_tray()), "workspace": png_uri(ROOT / "assets" / "poses_workspace.png"),
                   "positions": png_uri(ROOT / "assets" / "start_positions.png"),
                   "workspace_labeled": uri(cv2.imread(str(ROOT / "assets" / "setup_v3_workspace_labeled.png")), 82, rgb=False)},
        "config": {k: cfg[k] for k in ("trigger", "detector", "classifier", "grasp", "motion", "door")},
        "poses": {k: {j: round(v, 1) for j, v in p.items()} for k, p in
                  __import__("yaml").safe_load((ROOT / "config" / "poses.yaml").read_text())["poses"].items()},
        "yolo": {"name": yolo_name, "params": yolo["params"], "layers": yolo["layers"], "gflops": round(yolo["gflops"], 2),
                 "shapes": yolo["shapes"], "classes": yolo["names"]},
        "dino": {k: v for k, v in dino.items() if k not in ("pca", "input", "neighbours", "decision")},
        "act": {**facts, "name": act_name, "fresh_name": "v2 (not trained yet)"},
        "ground": {"n": gm["n"], "median_px": round(gm["median_px"], 1)},
        "dataset": {"episodes": int(frames.episode_index.nunique()), "frames": int(len(frames)),
                    "per_episode": frames.groupby("episode_index").size().tolist(),
                    "positions": sorted({r["position"] for r in records if r.get("position")}),
                    "yolo_frames_v1": v1_yolo, "yolo_frames_v2": v2_yolo, "records": len(records)},
    }
    template = (Path(__file__).parent / "pipeline_page.template.html").read_text()
    html = template.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    args.out.write_text(html)
    print(f"wrote {args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
