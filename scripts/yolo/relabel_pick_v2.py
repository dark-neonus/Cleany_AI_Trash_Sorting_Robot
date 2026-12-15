"""Set up and export Label Studio projects for re-labeling pick_v2 YOLO boxes (TEST + TRAIN).

Usage:
    yolo/.label_studio/venv/bin/python scripts/yolo/relabel_pick_v2.py setup
    yolo/.label_studio/venv/bin/python scripts/yolo/relabel_pick_v2.py export [--include-predictions] [--recrop]

Creates two projects in Label Studio (http://localhost:8080, token from yolo/.label_studio/credentials.env):
  1. "pick_v2 TEST (151 new)"   - the 151 newly recorded held-out test images without .txt labels,
                                  pre-labeled with auto-draft boxes, flagged/missing ones FIRST.
  2. "pick_v2 TRAIN (343)"      - all 343 non-empty data/pick_v2/items/yolo frames, pre-labeled
                                  with their current .txt boxes, flagged ones FIRST.

`export` pulls annotations from Label Studio back into:
  - data/pick_v2/test_images/<object>/<pos>_front.txt (class 0 = item; never touches the 167 older .txt files)
  - data/pick_v2/items/yolo/labels/<stem>.txt (class 0=metal, 1=plastic, 2=other)
  - with --recrop: re-cuts data/pick_v2/items/crops/<material>/... for every updated train frame.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "common"))
from box_logic import crop_box  # noqa: E402

W, H = 640, 480
YOLO_CLASSES = {"metal": 0, "plastic": 1, "other": 2}
TEST_PROJECT = "pick_v2 TEST (151 new)"
TRAIN_PROJECT = "pick_v2 TRAIN (343)"

LABEL_CONFIG_TEST = """<View>
  <Header value="$header"/>
  <Image name="image" value="$image" zoomControl="true"/>
  <RectangleLabels name="label" toName="image">
    <Label value="item" background="#2ea043"/>
  </RectangleLabels>
</View>"""

LABEL_CONFIG_TRAIN = """<View>
  <Header value="$header"/>
  <Image name="image" value="$image" zoomControl="true"/>
  <RectangleLabels name="label" toName="image">
    <Label value="metal" background="#1f6feb"/>
    <Label value="plastic" background="#2ea043"/>
    <Label value="other" background="#d29922"/>
  </RectangleLabels>
</View>"""


def load_credentials() -> dict[str, str]:
    cred_path = ROOT / "yolo" / ".label_studio" / "credentials.env"
    if not cred_path.exists():
        sys.exit(f"Error: {cred_path} not found. Start Label Studio first.")
    creds = {}
    for line in cred_path.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            creds[k.strip()] = v.strip()
    return creds


def connect(url: str, token: str) -> requests.Session:
    api = requests.Session()
    api.headers["Authorization"] = f"Token {token}"
    for _ in range(180):
        try:
            if api.get(f"{url}/api/projects", timeout=5).status_code == 200:
                return api
        except requests.ConnectionError:
            pass
        time.sleep(1)
    sys.exit(f"Error: Label Studio did not answer at {url}")


def box_to_result(box: list[float], label: str) -> list[dict]:
    if not box:
        return []
    x0, y0, x1, y1 = box
    return [{
        "type": "rectanglelabels",
        "from_name": "label",
        "to_name": "image",
        "original_width": W,
        "original_height": H,
        "value": {
            "x": max(0.0, min(100.0, x0 / W * 100.0)),
            "y": max(0.0, min(100.0, y0 / H * 100.0)),
            "width": max(0.0, min(100.0, (x1 - x0) / W * 100.0)),
            "height": max(0.0, min(100.0, (y1 - y0) / H * 100.0)),
            "rectanglelabels": [label],
        },
    }]


def result_to_boxes(results: list[dict]) -> list[tuple[str, list[float]]]:
    boxes = []
    for item in results:
        if item.get("type") != "rectanglelabels":
            continue
        v = item["value"]
        x0 = v["x"] / 100.0 * W
        y0 = v["y"] / 100.0 * H
        x1 = (v["x"] + v["width"]) / 100.0 * W
        y1 = (v["y"] + v["height"]) / 100.0 * H
        lbl = (v.get("rectanglelabels") or ["item"])[0]
        boxes.append((lbl, [x0, y0, x1, y1]))
    return boxes


def write_yolo_txt(path: Path, boxes: list[tuple[int, list[float]]]) -> None:
    lines = []
    for cls_id, (x0, y0, x1, y1) in boxes:
        cx = max(0.0, min(1.0, (x0 + x1) / 2.0 / W))
        cy = max(0.0, min(1.0, (y0 + y1) / 2.0 / H))
        bw = max(0.0, min(1.0, (x1 - x0) / W))
        bh = max(0.0, min(1.0, (y1 - y0) / H))
        lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}\n")
    path.write_text("".join(lines))


def ensure_project(api: requests.Session, url: str, title: str, label_config: str, storage_path: Path, tasks: list[dict]) -> int:
    projects = api.get(f"{url}/api/projects", params={"title": title}).json()["results"]
    for p in projects:
        if p["title"] == title:
            print(f"Project '{title}' already exists (id={p['id']})")
            return p["id"]
    resp = api.post(f"{url}/api/projects", json={
        "title": title,
        "label_config": label_config,
        "show_collab_predictions": True,
    })
    resp.raise_for_status()
    pid = resp.json()["id"]
    api.post(f"{url}/api/storages/localfiles", json={
        "project": pid,
        "title": "images",
        "path": str(storage_path),
        "use_blob_urls": False,
    }).raise_for_status()
    api.post(f"{url}/api/projects/{pid}/import", json=tasks).raise_for_status()
    model_version = next((t["predictions"][0]["model_version"] for t in tasks if t.get("predictions")), None)
    if model_version:
        patch = api.patch(f"{url}/api/projects/{pid}", json={"model_version": model_version})
        if not patch.ok:
            print(f"Note: could not pin model_version={model_version} ({patch.status_code}); predictions are still imported")
    print(f"Created '{title}' (id={pid}) with {len(tasks)} tasks")
    return pid


def build_test_tasks() -> list[dict]:
    audit = json.loads((ROOT / "outputs" / "yolo_audit" / "summary.json").read_text())
    flagged_map = {item["key"]: item["reason"] for item in audit["test_flagged"]}
    drafts = json.loads((ROOT / "data" / "pick_v2" / "test_images" / "labels_draft.json").read_text())
    test_root = ROOT / "data" / "pick_v2" / "test_images"
    tasks = []
    for img_path in sorted(test_root.glob("*/*_front.jpg")):
        if img_path.with_suffix(".txt").exists():
            continue  # already hand-verified (167 older test images)
        obj = img_path.parent.name
        pos = img_path.name.removesuffix("_front.jpg")
        k = f"{obj}/{pos}"
        box = drafts.get(k)
        is_flagged = k in flagged_map
        reason = flagged_map.get(k, "ok")
        rel = img_path.relative_to(ROOT).as_posix()
        task = {
            "data": {
                "image": f"/data/local-files/?d={rel}",
                "header": f"[TEST] {k} | {'FLAGGED: ' + reason if is_flagged else 'auto-draft ok'}",
                "key": k,
                "object": obj,
                "position": pos,
                "flagged": "YES" if is_flagged else "no",
                "reason": reason,
            },
        }
        if box:
            task["predictions"] = [{"model_version": "auto_draft", "result": box_to_result(box, "item")}]
        tasks.append((0 if is_flagged else 1, 0 if box else 1, k, task))
    tasks.sort(key=lambda t: (t[0], t[1], t[2]))
    return [t[3] for t in tasks]


def build_train_tasks() -> list[dict]:
    audit = json.loads((ROOT / "outputs" / "yolo_audit" / "summary.json").read_text())
    flagged_map = {item["image"]: " ".join(item["reasons"]) for item in audit["train_flagged"]}
    yolo_root = ROOT / "data" / "pick_v2" / "items" / "yolo"
    rows = [json.loads(ln) for ln in (yolo_root / "frames.jsonl").read_text().splitlines() if ln.strip()]
    tasks = []
    for row in rows:
        if row.get("kind") == "empty_tray" or not row.get("material"):
            continue
        img_name = row["image"]
        material = row["material"]
        obj = row.get("item") or "unknown"
        pos = row.get("position") or ""
        img_path = yolo_root / "images" / img_name
        lbl_path = yolo_root / "labels" / f"{Path(img_name).stem}.txt"
        box = None
        if lbl_path.exists() and lbl_path.read_text().strip():
            _, cx, cy, bw, bh = (float(v) for v in lbl_path.read_text().splitlines()[0].split()[:5])
            box = [(cx - bw / 2) * W, (cy - bh / 2) * H, (cx + bw / 2) * W, (cy + bh / 2) * H]
        is_flagged = img_name in flagged_map
        reason = flagged_map.get(img_name, "ok")
        rel = img_path.relative_to(ROOT).as_posix()
        task = {
            "data": {
                "image": f"/data/local-files/?d={rel}",
                "header": f"[TRAIN] {obj} ({material}) {pos} | {'FLAGGED: ' + reason if is_flagged else 'tray_change ok'}",
                "image_name": img_name,
                "object": obj,
                "material": material,
                "position": pos,
                "flagged": "YES" if is_flagged else "no",
                "reason": reason,
            },
            "predictions": [{"model_version": "tray_change", "result": box_to_result(box, material)}],
        }
        tasks.append((0 if is_flagged else 1, obj, img_name, task))
    tasks.sort(key=lambda t: (t[0], t[1], t[2]))
    return [t[3] for t in tasks]


def fetch_all_tasks(api: requests.Session, url: str, project_id: int) -> list[dict]:
    resp = api.get(f"{url}/api/projects/{project_id}/export", params={"exportType": "JSON", "download_all_tasks": "true"})
    resp.raise_for_status()
    return resp.json()


def cmd_setup(url: str) -> None:
    creds = load_credentials()
    api = connect(url, creds["LS_TOKEN"])
    ensure_project(api, url, TEST_PROJECT, LABEL_CONFIG_TEST, ROOT / "data" / "pick_v2" / "test_images", build_test_tasks())
    ensure_project(api, url, TRAIN_PROJECT, LABEL_CONFIG_TRAIN, ROOT / "data" / "pick_v2" / "items" / "yolo" / "images", build_train_tasks())


def cmd_export(url: str, include_predictions: bool, recrop: bool) -> None:
    creds = load_credentials()
    api = connect(url, creds["LS_TOKEN"])
    projects = {p["title"]: p["id"] for p in api.get(f"{url}/api/projects", params={"page_size": 50}).json()["results"]}

    # 1. Export TEST
    if TEST_PROJECT in projects:
        tasks = fetch_all_tasks(api, url, projects[TEST_PROJECT])
        written_ann, written_pred, skipped = 0, 0, 0
        test_root = ROOT / "data" / "pick_v2" / "test_images"
        for task in tasks:
            k = task["data"]["key"]
            obj, pos = k.split("/")
            txt_path = test_root / obj / f"{pos}_front.txt"
            anns = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
            if anns:
                boxes = [(0, b) for _, b in result_to_boxes(anns[-1].get("result", []))]
                write_yolo_txt(txt_path, boxes)
                written_ann += 1
            elif include_predictions and task.get("predictions"):
                boxes = [(0, b) for _, b in result_to_boxes(task["predictions"][-1].get("result", []))]
                if boxes:
                    write_yolo_txt(txt_path, boxes)
                    written_pred += 1
                else:
                    skipped += 1
            else:
                skipped += 1
        print(f"TEST export: {written_ann} from annotations, {written_pred} from auto-draft predictions, {skipped} skipped")

    # 2. Export TRAIN (only tasks with human annotations!)
    if TRAIN_PROJECT in projects:
        tasks = fetch_all_tasks(api, url, projects[TRAIN_PROJECT])
        yolo_root = ROOT / "data" / "pick_v2" / "items" / "yolo"
        crops_root = ROOT / "data" / "pick_v2" / "items" / "crops"
        pad = yaml.safe_load((ROOT / "config" / "box_pipeline.yaml").read_text())["classifier"].get("crop_pad", 0.15)
        updated_boxes: dict[str, list[float]] = {}
        for task in tasks:
            anns = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
            if not anns:
                continue
            img_name = task["data"]["image_name"]
            material = task["data"]["material"]
            parsed = result_to_boxes(anns[-1].get("result", []))
            boxes = [(YOLO_CLASSES.get(lbl, YOLO_CLASSES[material]), b) for lbl, b in parsed]
            txt_path = yolo_root / "labels" / f"{Path(img_name).stem}.txt"
            write_yolo_txt(txt_path, boxes)
            if boxes:
                updated_boxes[img_name] = boxes[0][1]
                if recrop:
                    stamp = Path(img_name).stem.removeprefix("pick_")
                    obj = task["data"]["object"]
                    crop_path = crops_root / material / f"{obj}_{stamp}.jpg"
                    img_bgr = cv2.imread(str(yolo_root / "images" / img_name))
                    if img_bgr is not None:
                        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
                        cut = crop_box(img_rgb, boxes[0][1], pad)
                        if cut is not None:
                            crop_path.parent.mkdir(parents=True, exist_ok=True)
                            cv2.imwrite(str(crop_path), cv2.cvtColor(cut, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        if updated_boxes:
            frames_path = yolo_root / "frames.jsonl"
            new_lines = []
            for ln in frames_path.read_text().splitlines():
                if not ln.strip():
                    continue
                row = json.loads(ln)
                if row.get("image") in updated_boxes:
                    row["label_from"] = "label_studio"
                    row["target_box"] = [round(v, 1) for v in updated_boxes[row["image"]]]
                new_lines.append(json.dumps(row))
            frames_path.write_text("\n".join(new_lines) + "\n")
        print(f"TRAIN export: updated {len(updated_boxes)} frames" + (" (and re-cropped)" if recrop else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["setup", "export"])
    parser.add_argument("--url", default="http://localhost:8080")
    parser.add_argument("--include-predictions", action="store_true",
                        help="export: also write unreviewed TEST auto-draft predictions as .txt")
    parser.add_argument("--recrop", action="store_true",
                        help="export: re-cut data/pick_v2/items/crops for every updated TRAIN frame")
    args = parser.parse_args()
    if args.command == "setup":
        cmd_setup(args.url)
    else:
        cmd_export(args.url, args.include_predictions, args.recrop)


if __name__ == "__main__":
    main()
