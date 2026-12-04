"""Compare detectors (YOLO vs RT-DETR) and material classifiers (YOLO vs DINO vs ViT) with cross-validation and a
held-out test set. Runs on Kaggle (scripts/train/kaggle/launch_compare.py); `--smoke` is a tiny run to check it works.

    python scripts/compare/run.py --stage all --folds 5 --out outputs/compare

Protocol (details: scripts/compare/data.py):
  * the pool is our own recorded frames; k-fold cross-validation splits it by OBJECT, stratified by class
  * Kaggle photos (extra) go into the training side of every fold of the classifiers, never into validation
    (each classifier is also run without them, to show what they bring)
  * the test objects are never in training or in a fold: after the folds every model is trained once more on all
    of the pool and scored once on them
Results: <out>/results.json (written after every step), then scripts/tools/build_training_page.py.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "common"))
import classify  # noqa: E402
import detect  # noqa: E402

import data  # noqa: E402


def save(out: Path, results: dict):
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=1))


def stage_detect(args, root, results):
    pool = [s for s in data.load_pick(root)]
    items = [s for s in pool if s.box is not None]
    empties = [s for s in pool if s.box is None]
    test = data.load_test(root)
    if args.smoke:
        items, test = items[:30], test[:10]
    results["detection"] = {"data": {"item_frames": len(items), "empty_frames": len(empties), "objects": len({s.group for s in items}),
                                     "test_frames": len(test), "test_objects": len({s.group for s in test})},
                            "folds": {}, "test": {}}
    det = results["detection"]
    for kind in args.det_models:
        rows = []
        for i, (tr, va) in enumerate(data.folds(items, args.folds)):
            t0 = time.time()
            r = detect.run(kind, [items[j] for j in tr] + empties, [items[j] for j in va], [], args.out / "work" / f"det_{kind}_{i}",
                           args.det_epochs)
            r["seconds"] = round(time.time() - t0)
            rows.append(r)
            print(f"[detect] {kind} fold {i}: {r['val']}", flush=True)
            det["folds"][kind] = {"each": rows, "val_mean_std": detect.mean_std([x["val"] for x in rows])}
            save(args.out, results)
        r = detect.run(kind, items + empties, items[:10], test, args.out / "work" / f"det_{kind}_final", args.det_epochs)
        det["test"][kind] = r["test"] | {"weights": r["weights"]}
        print(f"[detect] {kind} TEST: {r['test']}", flush=True)
        save(args.out, results)


def stage_classify(args, root, results):
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    pick = [s for s in data.load_pick(root) if s.label >= 0]
    extra = data.load_extra(root)
    test = data.load_test(root)
    if args.smoke:
        pick, extra, test = pick[::6], extra[::40], test[::8]
    dino = None
    if "dino" in args.cls_models:
        dino = classify.DinoKnn(device, args.dino_backbone, args.dino_fallback)
    epochs = {"vit": args.vit_epochs, "yolo": args.yolo_epochs}
    results["classification"] = {"data": {"pick": data.describe(pick), "extra": data.describe(extra), "test": data.describe(test)},
                                 "folds": {}, "test": {}}
    res = results["classification"]
    y = np.array([s.label for s in pick])
    for variant, add in (("with_kaggle", extra), ("own_only", [])):
        per_model: dict[str, list] = {m: [] for m in args.cls_models}
        pooled = {m: ([], []) for m in args.cls_models}
        for i, (tr, va) in enumerate(data.folds(pick, args.folds)):
            train, val = [pick[j] for j in tr] + add, [pick[j] for j in va]
            preds = classify.evaluate(args.cls_models, train, val, device, args.out / "work" / "cls", dino, epochs)
            for m, p in preds.items():
                per_model[m].append(classify.metrics(y[va], p))
                pooled[m][0].extend(y[va]); pooled[m][1].extend(p)
                print(f"[classify] {variant} {m} fold {i}: {per_model[m][-1]}", flush=True)
            res["folds"][variant] = {m: {"each": per_model[m], "mean_std": detect.mean_std(per_model[m])} for m in per_model}
            save(args.out, results)
        for m in args.cls_models:
            res["folds"][variant][m]["pooled"] = classify.metrics(*map(np.array, pooled[m]))
        preds = classify.evaluate(args.cls_models, pick + add, test, device, args.out / "work" / "cls", dino, epochs)
        ty = np.array([s.label for s in test])
        res["test"][variant] = {m: classify.metrics(ty, p) for m, p in preds.items()}
        for m, p in preds.items():
            print(f"[classify] {variant} {m} TEST: {res['test'][variant][m]}", flush=True)
        save(args.out, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=["detect", "classify", "all"], default="all")
    parser.add_argument("--root", default=str(data.project_root()))
    parser.add_argument("--out", default="outputs/compare")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--det-models", nargs="+", default=["yolo", "rtdetr"])
    parser.add_argument("--det-epochs", type=int, default=60)
    parser.add_argument("--cls-models", nargs="+", default=["yolo", "dino", "vit"])
    parser.add_argument("--vit-epochs", type=int, default=6)
    parser.add_argument("--yolo-epochs", type=int, default=30)
    parser.add_argument("--dino-backbone", default="facebook/dinov3-vitb16-pretrain-lvd1689m")
    parser.add_argument("--dino-fallback", default="facebook/dinov2-with-registers-base")
    parser.add_argument("--smoke", action="store_true", help="a few samples, 2 folds, 2 epochs: checks the pipeline")
    args = parser.parse_args()
    if args.smoke:
        args.folds, args.det_epochs, args.vit_epochs, args.yolo_epochs = 2, 2, 1, 2
    args.out = Path(args.out)
    root = Path(args.root)
    results = {"protocol": {"folds": args.folds, "det_epochs": args.det_epochs, "vit_epochs": args.vit_epochs,
                            "yolo_cls_epochs": args.yolo_epochs, "smoke": args.smoke, "seed": 0,
                            "split": "StratifiedGroupKFold by object", "scored_with": "last-epoch weights"}}
    if args.stage in ("detect", "all"):
        stage_detect(args, root, results)
    if args.stage in ("classify", "all"):
        stage_classify(args, root, results)
    save(args.out, results)
    print("done ->", args.out / "results.json")


if __name__ == "__main__":
    main()
