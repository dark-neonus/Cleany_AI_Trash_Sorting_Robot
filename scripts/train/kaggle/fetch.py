"""Download a finished Kaggle training kernel into outputs/train/, like a local run.

Usage:
    .venv/bin/python scripts/train/kaggle/fetch.py [slug]    # default: cleany-pick-act-dino

Then upload as usual: POLICY=act_dino scripts/train/upload_model.sh pick
Optimizer states are not downloaded: the checkpoints run and upload, but cannot be resumed.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", nargs="?", default="cleany-pick-act-dino")
    parser.add_argument("--user", default=os.environ.get("KAGGLE_USER"), help="Kaggle username [env KAGGLE_USER]")
    args = parser.parse_args()
    if not args.user:
        sys.exit("Error: set KAGGLE_USER or pass --user")

    exe = shutil.which("kaggle")
    if not exe:
        sys.exit("Error: the kaggle CLI is not on PATH (pip install kaggle)")
    download = Path(tempfile.mkdtemp(prefix=f"{args.slug}-"))
    subprocess.run([exe, "kernels", "output", f"{args.user}/{args.slug}", "-p", str(download), "-o",
                    "--file-pattern", r"^(?!.*training_state).*$"], check=True, stdout=subprocess.DEVNULL)

    runs = sorted((download / "train").glob("*"))
    if not runs:
        sys.exit(f"Error: no run in the kernel's output; see the log in {download}")
    for run in runs:
        target = ROOT / "outputs/train" / run.name
        if target.exists():
            sys.exit(f"Error: {target} already exists")
        shutil.copytree(run, target, ignore=shutil.ignore_patterns("last"))
        checkpoints = sorted(p.name for p in (target / "checkpoints").glob("[0-9]*"))
        (target / "checkpoints/last").symlink_to(checkpoints[-1])
        for log in download.glob("*.log"):
            shutil.copy(log, target / "kaggle.log")
        print(f"Fetched {target} (checkpoints {', '.join(checkpoints)})")


if __name__ == "__main__":
    main()
