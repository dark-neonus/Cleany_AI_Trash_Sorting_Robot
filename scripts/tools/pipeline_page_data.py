"""The real material of the pipeline page (scripts/tools/build_pipeline_page.py): every picture and number on it
comes from running our own models and code on a recorded v2 example, not from drawings.

  tray change   box_logic.change_mask on the empty-tray photo and the item's photo
  YOLO          the detector's weights (parameters, layers) and its boxes on that photo
  DINO          crop -> ViT-B/16 patch tokens (PCA picture) -> mean embedding -> k nearest in the gallery
  item position the YOLO box relative to the drop mechanism's centre (item_box.py)
  ACT           the newest trained pick model on the example's first frame: the 45 planned joint positions,
                drawn over the front camera with the arm's forward kinematics and a ground-plane calibration

Everything is returned as plain data (numbers, text, RGB arrays); the page builder turns arrays into pictures.
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
for sub in ("common", "run", "policies"):
    sys.path.insert(0, str(ROOT / "scripts" / sub))

V2 = ROOT / "data" / "pick_v2"
EXAMPLE_ITEM = "m-hell-classic"
EXAMPLES = ("s06", "s03", "s01")  # start positions shown, the first is the main one


def rgb(path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)


def records() -> list[dict]:
    return [json.loads(line) for line in (V2 / "items" / "records.jsonl").read_text().splitlines() if line.strip()]


def example(position: str) -> dict:
    """The record of the example item at this position, with its photos: the item on the tray at home (what YOLO
    and DINO see), and the first frame of its episode at hover (what ACT starts from)."""
    record = next(r for r in records() if r.get("item_id") == EXAMPLE_ITEM and r.get("position") == position)
    starts = V2 / "items" / "starts" / EXAMPLE_ITEM
    return {"record": record, "position": position, "episode": record["episode"],
            "home": rgb(V2 / "items" / "yolo" / "images" / f"pick_{record['time']}.jpg"),
            "front": rgb(starts / f"{position}_front.jpg"), "wrist": rgb(starts / f"{position}_wrist.jpg")}


def empty_tray() -> np.ndarray:
    return rgb(sorted((V2 / "items" / "yolo" / "images").glob("empty_*.jpg"))[-1])


# --- perception ---------------------------------------------------------------------------------------------

def tray_change(config: dict, empty: np.ndarray, home: np.ndarray) -> dict:
    from box_logic import change_mask, changed_box

    t = config["trigger"]
    mask = change_mask(empty, home, t["tray_region"], t["item_diff"])  # one cell per 4x4 pixels of the region
    box = changed_box(empty, home, t["tray_region"], t["item_diff"])
    x0, y0, x1, y1 = t["tray_region"]
    full = np.zeros(home.shape[:2], np.uint8)
    big = cv2.resize(mask.astype(np.uint8), (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    full[y0:y1, x0:x1] = big[: y1 - y0, : x1 - x0]
    return {"mask": full, "box": box, "region": t["tray_region"], "cells": int(mask.sum())}


def yolo_run(weights: str, home: np.ndarray, conf: float) -> dict:
    from ultralytics import YOLO

    model = YOLO(weights)
    from ultralytics.utils.torch_utils import get_flops

    net = model.model
    params = sum(p.numel() for p in net.parameters())
    layers = len(list(net.modules()))
    gflops = get_flops(net, 640)
    stages = [type(m).__name__ for m in net.model]  # the network's stages, input to output
    result = model.predict(cv2.cvtColor(home, cv2.COLOR_RGB2BGR), conf=conf, device="cpu", verbose=False)[0]
    boxes = [{"box": b, "conf": round(p, 3), "class": model.names[int(c)]}
             for c, p, b in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist())]
    task = getattr(model, "task", "detect")
    return {"shapes": yolo_shapes(net), "boxes": boxes, "layers": layers, "params": params, "gflops": gflops, "names": model.names, "task": task, "stages": stages,
            "yaml": str(getattr(model.model, "yaml_file", "")), "imgsz": 640}


def yolo_shapes(net) -> list[dict]:
    """Each stage of the network on a 640x640 input: its type, output size and channels (a forward pass with hooks)."""
    import torch

    shapes, hooks = [], []
    for i, module in enumerate(net.model):
        def hook(m, _, out, i=i):
            first = out[0] if isinstance(out, (list, tuple)) else out
            source = m.f if isinstance(m.f, list) else [m.f]  # which stages feed it (-1: the previous one)
            shapes.append({"i": i, "from": source, "type": type(m).__name__, "c": int(first.shape[1]) if first.ndim == 4 else 0,
                           "h": int(first.shape[2]) if first.ndim == 4 else 0,
                           "w": int(first.shape[3]) if first.ndim == 4 else 0})
        hooks.append(module.register_forward_hook(hook))
    net.eval()
    with torch.inference_mode():
        net(torch.zeros(1, 3, 640, 640))
    for h in hooks:
        h.remove()
    return sorted(shapes, key=lambda s: s["i"])


def dino_run(config: dict, crop: np.ndarray, device: str = "cpu") -> dict:
    from dino_classifier import Embedder, Gallery, decide

    c = config["classifier"]
    embedder = Embedder.from_config(c, device)
    gallery = Gallery.load(ROOT / c["gallery"])
    inputs = embedder.processor(images=[crop], return_tensors="pt")
    import torch

    with torch.inference_mode():
        out = embedder.model(**inputs.to(device))
    tokens = out.last_hidden_state[0]
    registers = getattr(embedder.model.config, "num_register_tokens", 0)
    patches = tokens[1 + registers:].float().numpy()
    side = int(round(len(patches) ** 0.5))
    centred = patches - patches.mean(0)
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    pca = centred @ vt[:3].T
    pca = (pca - pca.min(0)) / (np.ptp(pca, axis=0) + 1e-9)
    embedding = embedder([crop])[0]
    sims = gallery.embeddings @ embedding
    order = np.argsort(-sims)[: c.get("k", 3) * 3]
    decision = decide(embedding, gallery, c.get("k", 3), c["max_distance"], c["min_margin"])
    pixel = (inputs["pixel_values"][0].numpy().transpose(1, 2, 0) * np.array([0.229, 0.224, 0.225])
             + np.array([0.485, 0.456, 0.406])).clip(0, 1)
    classes, counts = np.unique(gallery.labels, return_counts=True)
    return {"decision": {"cls": decision.cls, "reason": decision.reason, "distances": decision.distances},
            "neighbours": [{"label": str(gallery.labels[i]), "group": str(gallery.groups[i]), "distance": round(float(1 - sims[i]), 4)}
                           for i in order],
            "pca": (pca.reshape(side, side, 3) * 255).astype(np.uint8), "input": (pixel * 255).astype(np.uint8),
            "grid": side, "tokens": int(len(tokens)), "registers": registers, "hidden": int(embedder.model.config.hidden_size),
            "layers": int(embedder.model.config.num_hidden_layers), "heads": int(embedder.model.config.num_attention_heads),
            "patch": int(embedder.model.config.patch_size), "params": int(sum(p.numel() for p in embedder.model.parameters())),
            "backbone": embedder.backbone, "gallery_size": int(len(gallery.labels)),
            "gallery_classes": {str(k): int(v) for k, v in zip(classes, counts)},
            "gallery_groups": int(len(set(gallery.groups.tolist())))}


# --- ACT ----------------------------------------------------------------------------------------------------

def state_of(episode: int) -> np.ndarray:
    import pandas as pd

    frames = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(V2 / "episodes/data/**/*.parquet"), recursive=True))])
    return np.asarray(frames[(frames.episode_index == episode) & (frames.frame_index == 0)]["observation.state"].iloc[0], np.float32)


def act_load(path: str, device: str = "cpu"):
    from pipeline_support import Policy

    return Policy(path, "Pick up the item", device)


def act_plan(policy, state: np.ndarray, front: np.ndarray, wrist: np.ndarray) -> np.ndarray:
    """The model's whole 45-step plan (normalised leader units) from one observation: (45, 6)."""
    import torch

    from lerobot.policies.utils import prepare_observation_for_inference

    frame = {"observation.state": state, "observation.images.front": front, "observation.images.wrist": wrist}
    with torch.inference_mode():
        batch = prepare_observation_for_inference(dict(frame), torch.device(policy.device), policy.task, "so101_follower")
        chunk = policy.policy.predict_action_chunk(policy.preprocessor(batch))
        chunk = policy.postprocessor(chunk)
    return chunk[0].cpu().numpy()


def act_facts(policy) -> dict:
    c, model = policy.config, policy.policy
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    frozen_dino = sum(p.numel() for p in model.model.backbone.parameters())
    return {"total": int(total), "trainable": int(trainable), "dino": int(frozen_dino), "dim_model": c.dim_model,
            "heads": c.n_heads, "encoder_layers": c.n_encoder_layers, "decoder_layers": c.n_decoder_layers,
            "vae_layers": c.n_vae_encoder_layers, "latent": c.latent_dim, "chunk": c.chunk_size, "ffn": c.dim_feedforward,
            "ensemble": c.temporal_ensemble_coeff, "dino_backbone": c.dino_backbone, "dino_h": c.dino_height,
            "dino_w": c.dino_width, "inputs": {k: list(v.shape) for k, v in c.input_features.items()},
            "outputs": {k: list(v.shape) for k, v in c.output_features.items()}, "item_box": getattr(c, "item_box", False)}


def ground_map() -> dict:
    """Fingertip position (forward kinematics, cm) <-> pixel in the front image, from the demos of both datasets:
    at the lowest point of an episode the fingertips are at the item, whose box centre is known. A total least
    squares affine fit (the demonstrator's offsets are noise on both sides). Used only to DRAW the plan on the
    image: it is the ground plane, so points high above the tray are off by the camera's parallax."""
    import pandas as pd
    from arm_kinematics import forward
    from motor_state import JOINTS, Normaliser

    follower = Normaliser.from_calibration(json.loads((ROOT / "calibration" / "follower_arm.json").read_text()))
    xy, uv = [], []
    for root, box_key in ((ROOT / "data" / "pick" / "episodes", "item.box"), (V2 / "episodes", "observation.item_box")):
        files = sorted(glob.glob(str(root / "data/**/*.parquet"), recursive=True))
        if not files:
            continue
        df = pd.concat([pd.read_parquet(f) for f in files])
        for _, g in df.groupby("episode_index"):
            states = np.stack(g["observation.state"].values)[::2, :6]
            tips = np.array([forward({j: follower.to_degrees(j, float(u)) for j, u in zip(JOINTS[:5], s[:5])})["tcp"]
                             for s in states])
            low = tips[tips[:, 2].argmin()]
            box = np.asarray(g[box_key].iloc[0], float)
            if box_key == "item.box":
                box = box * [640, 480, 640, 480]
            xy.append(low[:2])
            uv.append([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2])
    xy, uv = np.array(xy), np.array(uv)
    cx, cu = xy.mean(0), uv.mean(0)
    sx, su = xy.std(), uv.std()
    z = np.hstack([(xy - cx) / sx, (uv - cu) / su])
    _, _, vt = np.linalg.svd(z, full_matrices=False)
    v1, v2 = vt[2:, :2].T, vt[2:, 2:].T  # the null space: z @ [v1; v2] ~ 0  ->  uv_n = -xy_n v1 v2^-1
    m = -v1 @ np.linalg.inv(v2)
    pred = ((xy - cx) / sx) @ m * su + cu
    return {"cx": cx, "cu": cu, "sx": float(sx), "su": float(su), "m": m, "n": len(xy),
            "median_px": float(np.median(np.linalg.norm(pred - uv, axis=1))), "xy": xy, "uv": uv}


def to_pixels(gm: dict, xy) -> np.ndarray:
    return ((np.asarray(xy) - gm["cx"]) / gm["sx"]) @ gm["m"] * gm["su"] + gm["cu"]


def plan_to_image(plan: np.ndarray, gm: dict) -> dict:
    """The plan's fingertip path in pixels, its height (cm) and the gripper's opening, per step."""
    from arm_kinematics import forward
    from motor_state import JOINTS, Normaliser

    leader = Normaliser.from_calibration(json.loads((ROOT / "calibration" / "leader_arm.json").read_text()))
    degrees = [leader.degrees(u) for u in plan]
    tips = np.array([forward({j: d[f"{j}.pos"] for j in JOINTS[:5]})["tcp"] for d in degrees])
    return {"px": to_pixels(gm, tips[:, :2]), "height": tips[:, 2], "gripper": plan[:, 5] * 100,
            "joints": {j: [round(d[f"{j}.pos"], 2) for d in degrees] for j in JOINTS}}


def config() -> dict:
    return yaml.safe_load((ROOT / "config" / "box_pipeline.yaml").read_text())
