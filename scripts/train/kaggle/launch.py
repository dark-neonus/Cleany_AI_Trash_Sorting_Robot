"""Train the pick model (act_dino) on a Kaggle T4. Run on the laptop, in the project .venv.

Usage:
    .venv/bin/python scripts/train/kaggle/launch.py --steps 200 --slug cleany-pick-smoke   # smoke test
    .venv/bin/python scripts/train/kaggle/launch.py                                        # full run (50k steps)
    .venv/bin/python scripts/train/kaggle/launch.py --dry-run                              # build, push nothing
    .venv/bin/python scripts/train/kaggle/launch.py --dataset pick_v2                      # dataset v2 (item position input)

Needs: scripts/dataset/sync.sh pull pick (the data trained on is the local copy), a Kaggle token in
~/.kaggle/ and the `kaggle` CLI. The training scripts, the pick episodes and the DINO weights go to
the private Kaggle dataset <user>/cleany-pick-train, so no Hugging Face token is needed on Kaggle.
Fetch the result with fetch.py. Extra args after `--` are passed to lerobot-train.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as installed_version
from pathlib import Path

from huggingface_hub import snapshot_download

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUNDLE_SLUGS = {"pick": "cleany-pick-train", "pick_v2": "cleany-pick-v2-train"}
BACKBONE = "facebook/dinov3-vits16-pretrain-lvd1689m"
# Versions copied from the laptop's .venv, so a checkpoint loads there as it was trained
PINNED = ["transformers", "accelerate", "datasets", "av", "torchcodec", "huggingface_hub", "numpy", "pandas"]
# The versions of the run of 2026-11-30 (the laptop's .venv), used when launching from a machine without that .venv
LAST_KNOWN = {"lerobot": "0.6.1", "transformers": "5.5.4", "accelerate": "1.15.0", "datasets": "4.8.5", "av": "15.1.0",
              "torchcodec": "0.11.1", "huggingface_hub": "1.33.0", "numpy": "2.2.6", "pandas": "2.3.3"}


def version(name: str) -> str:
    """The laptop .venv's version; without lerobot there (another machine) none of the installed ones can be trusted."""
    try:
        installed_version("lerobot")
        return installed_version(name)
    except PackageNotFoundError:
        return LAST_KNOWN[name]


def kaggle(*args, check=True, capture=False):
    exe = shutil.which("kaggle")
    if not exe:
        sys.exit("Error: the kaggle CLI is not on PATH (pip install kaggle)")
    return subprocess.run([exe, *args], check=check, capture_output=capture, text=True)


def build_bundle(folder: Path, dataset: str) -> str:
    episodes = ROOT / f"data/{dataset}/episodes"
    if not (episodes / "meta/info.json").exists():
        sys.exit(f"Error: no {dataset} dataset. Run: scripts/dataset/sync.sh pull {dataset}")
    # Only the encoder's files, in the Hugging Face cache layout, so the model keeps its Hub id
    snapshot = Path(snapshot_download(BACKBONE, allow_patterns=["*.json", "*.safetensors", "*.md"]))
    repo_cache = snapshot.parents[1]

    def skip(info):
        return None if "__pycache__" in info.name or "/.cache" in info.name else info

    bundle = folder / "bundle.bin"  # a tar; not named .tar so Kaggle does not unpack it
    with tarfile.open(bundle, "w", dereference=True) as tar:
        for part in ["scripts/config", "scripts/train", "scripts/common", "scripts/policies"]:
            tar.add(ROOT / part, arcname=part, filter=skip)
        tar.add(episodes, arcname=f"data/{dataset}/episodes", filter=skip)
        cache = f"hf_cache/hub/{repo_cache.name}"
        tar.add(snapshot, arcname=f"{cache}/snapshots/{snapshot.name}")
        ref = folder / "ref"
        ref.write_text(snapshot.name)
        tar.add(ref, arcname=f"{cache}/refs/main")
        ref.unlink()
    return hashlib.sha256(bundle.read_bytes()).hexdigest()


def upload_bundle(folder: Path, user: str, slug: str) -> None:
    ref = f"{user}/{slug}"
    (folder / "dataset-metadata.json").write_text(
        json.dumps({"title": slug, "id": ref, "licenses": [{"name": "other"}]}))
    exists = kaggle("datasets", "status", ref, check=False, capture=True).returncode == 0
    if exists:
        kaggle("datasets", "version", "-p", str(folder), "-m", "update")
    else:
        kaggle("datasets", "create", "-p", str(folder))  # private unless --public is given
    time.sleep(30)
    for _ in range(60):
        if "ready" in kaggle("datasets", "status", ref, check=False, capture=True).stdout.lower():
            time.sleep(30)
            return
        time.sleep(10)
    sys.exit(f"Error: {ref} did not become ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--user", default=os.environ.get("KAGGLE_USER"), help="Kaggle username [env KAGGLE_USER]")
    parser.add_argument("--dataset", choices=list(BUNDLE_SLUGS), default="pick", help="the pick dataset to train on")
    parser.add_argument("--policy", choices=["act_dino", "diffusion"], default="act_dino",
                        help="diffusion = Diffusion Policy, the comparison model (scripts/train/train_diffusion.sh)")
    parser.add_argument("--slug", help="kernel name [default: cleany-pick-act-dino, cleany-pick-v2-act-dino for pick_v2, "
                                       "cleany-<dataset>-diffusion for --policy diffusion]")
    parser.add_argument("--steps", type=int, default=50000)
    parser.add_argument("--save-freq", type=int, default=10000)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--no-upload", action="store_true", help="reuse the bundle of the previous launch")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("extra", nargs="*", help="after --: extra lerobot-train args")
    args = parser.parse_args()
    if not args.user:
        sys.exit("Error: set KAGGLE_USER or pass --user")
    args.slug = args.slug or ("cleany-pick-act-dino" if args.dataset == "pick" else "cleany-pick-v2-act-dino")
    if args.policy == "diffusion" and args.slug.endswith("act-dino"):
        args.slug = args.slug.replace("act-dino", "diffusion")
    if args.policy == "diffusion" and args.batch_size == 8:
        args.batch_size = 32  # Diffusion Policy is trained with larger batches than ACT

    bundle_dir = ROOT / "outputs/kaggle/bundle"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "outputs/.gitignore").write_text("*\n")
    if args.no_upload:
        digest = hashlib.sha256((bundle_dir / "bundle.bin").read_bytes()).hexdigest()
    else:
        digest = build_bundle(bundle_dir, args.dataset)
        if not args.dry_run:
            upload_bundle(bundle_dir, args.user, BUNDLE_SLUGS[args.dataset])

    episodes = json.loads((ROOT / f"data/{args.dataset}/episodes/meta/info.json").read_text())
    policy_type = "act_dino" if args.policy == "act_dino" else "diffusion_resized"
    config = {
        "dataset": args.dataset,
        "script": "train_act_dino.sh" if args.policy == "act_dino" else "train_diffusion.sh",
        "job": f"{policy_type}_{args.dataset}_{datetime.now():%Y%m%d_%H%M}",
        "steps": args.steps,
        "save_freq": min(args.save_freq, args.steps),
        "batch_size": args.batch_size,
        "extra_args": args.extra,
        "bundle_sha256": digest,
        "packages": [f"'lerobot[core_scripts,training{',diffusion' if args.policy == 'diffusion' else ''}]=={version('lerobot')}'"]
        + [f"{name}=={version(name)}" for name in PINNED],
    }
    kernel_dir = Path(tempfile.mkdtemp(prefix="cleany-kernel-"))
    (kernel_dir / "run.py").write_text(f"CONFIG = {config!r}\n" + (HERE / "kernel_run.py").read_text())
    (kernel_dir / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{args.user}/{args.slug}", "title": args.slug, "code_file": "run.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4", "dataset_sources": [f"{args.user}/{BUNDLE_SLUGS[args.dataset]}"],
    }, indent=1))
    print(f"{episodes['total_episodes']} episodes, {episodes['total_frames']} frames; job {config['job']}, "
          f"{args.steps} steps; kernel files in {kernel_dir}")
    if args.dry_run:
        print("Dry run: nothing uploaded.")
        return
    kaggle("kernels", "push", "-p", str(kernel_dir), "--accelerator", "NvidiaTeslaT4")
    print(f"Status: kaggle kernels status {args.user}/{args.slug}")
    print(f"Fetch:  .venv/bin/python scripts/train/kaggle/fetch.py {args.slug}")


if __name__ == "__main__":
    main()
