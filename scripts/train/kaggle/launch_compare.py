"""Compare YOLO / RT-DETR (detectors) and YOLO / DINO / ViT (material classifiers) on a Kaggle T4.

Usage:
    .venv/bin/python scripts/train/kaggle/launch_compare.py --smoke            # a few minutes, checks everything runs
    .venv/bin/python scripts/train/kaggle/launch_compare.py                    # the full 5-fold run
    .venv/bin/python scripts/train/kaggle/launch_compare.py --dry-run          # build the bundle, push nothing
    .venv/bin/python scripts/train/kaggle/fetch_compare.py                     # -> outputs/compare/results.json

Needs the pulled data (scripts/dataset/sync.sh pull pick_v2, and pick for the older frames), the held-out test
pictures with their boxes (data/pick_v2/test_images/boxes.json), the DINOv3 ViT-B weights in the local Hugging
Face cache (it is gated: the weights travel in the private bundle with the ViT-B, so Kaggle needs no Hub token) and a Kaggle token.
Extra args after `--` go to scripts/compare/run.py (e.g. `-- --folds 3 --det-epochs 40`).
"""

import argparse
import hashlib
import json
import os
import sys
import tarfile
import tempfile
from pathlib import Path

from huggingface_hub import snapshot_download

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import launch  # noqa: E402

ROOT = launch.ROOT
SLUG = "cleany-compare"
BUNDLE = "cleany-compare-data"
MODELS = ["facebook/dinov3-vitb16-pretrain-lvd1689m", "google/vit-base-patch16-224"]  # DINOv3 is gated
KAGGLE_PHOTOS = "mostafaabla/garbage-classification"


def build_bundle(folder: Path) -> str:
    for need in ["data/pick_v2/items/yolo/frames.jsonl", "data/pick_v2/test_images/boxes.json"]:
        if not (ROOT / need).exists():
            sys.exit(f"Error: {need} is missing. Run: scripts/dataset/sync.sh pull pick_v2")
    bundle = folder / "bundle.bin"
    with tarfile.open(bundle, "w", dereference=True) as tar:
        tar.add(ROOT / "scripts/compare", arcname="scripts/compare", filter=_skip)
        for name in ("dino_classifier.py", "box_logic.py"):
            tar.add(ROOT / "scripts/common" / name, arcname=f"scripts/common/{name}")
        for version in ("pick", "pick_v2"):
            yolo = ROOT / f"data/{version}/items/yolo"
            if yolo.exists():
                tar.add(yolo, arcname=f"data/{version}/items/yolo")
        tests = ROOT / "data/pick_v2/test_images"
        tar.add(tests / "boxes.json", arcname="data/pick_v2/test_images/boxes.json")
        for f in sorted(tests.glob("images/*/*_front.jpg")):
            tar.add(f, arcname=f"data/pick_v2/test_images/{f.relative_to(tests)}")
        if (ROOT / "yolo/kaggle_garbage/images").exists():  # fallback when the Kaggle photos are not attached
            tar.add(ROOT / "yolo/kaggle_garbage/images", arcname="yolo/kaggle_garbage/images")
        for model in MODELS:  # in the Hugging Face cache layout, so they load by their Hub id, offline
            snapshot = Path(snapshot_download(model, allow_patterns=["*.json", "*.safetensors", "*.md"]))
            cache = f"hf_cache/hub/{snapshot.parents[1].name}"
            tar.add(snapshot, arcname=f"{cache}/snapshots/{snapshot.name}")
            ref = folder / "ref"
            ref.write_text(snapshot.name)
            tar.add(ref, arcname=f"{cache}/refs/main")
    return hashlib.sha256(bundle.read_bytes()).hexdigest()


def _skip(info):
    return None if "__pycache__" in info.name else info


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--user", default=os.environ.get("KAGGLE_USER"), help="Kaggle username [env KAGGLE_USER]")
    parser.add_argument("--slug", default=SLUG)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--no-upload", action="store_true", help="reuse the bundle of the previous launch")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("extra", nargs="*", help="after --: extra args of scripts/compare/run.py")
    args = parser.parse_args()
    if not args.user:
        sys.exit("Error: set KAGGLE_USER or pass --user")

    folder = ROOT / "outputs/kaggle/compare_bundle"
    folder.mkdir(parents=True, exist_ok=True)
    if args.no_upload:
        digest = hashlib.sha256((folder / "bundle.bin").read_bytes()).hexdigest()
    else:
        digest = build_bundle(folder)
        if not args.dry_run:
            launch.upload_bundle(folder, args.user, BUNDLE)
    run_args = (["--smoke"] if args.smoke else []) + args.extra
    kernel_dir = Path(tempfile.mkdtemp(prefix="cleany-compare-kernel-"))
    config = {"bundle_sha256": digest, "args": run_args}
    (kernel_dir / "run.py").write_text(f"CONFIG = {config!r}\n" + (HERE / "kernel_compare.py").read_text())
    (kernel_dir / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{args.user}/{args.slug}", "title": args.slug, "code_file": "run.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4", "dataset_sources": [f"{args.user}/{BUNDLE}", KAGGLE_PHOTOS],
    }, indent=1))
    print(f"kernel {args.slug}, args {run_args}, files in {kernel_dir}")
    if args.dry_run:
        print("Dry run: nothing uploaded.")
        return
    launch.kaggle("kernels", "push", "-p", str(kernel_dir), "--accelerator", "NvidiaTeslaT4")
    print(f"Status: kaggle kernels status {args.user}/{args.slug}")
    print(f"Fetch:  .venv/bin/python scripts/train/kaggle/fetch_compare.py {args.slug}")


if __name__ == "__main__":
    main()
