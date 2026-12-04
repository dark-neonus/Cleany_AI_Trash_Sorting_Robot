"""Download the finished comparison kernel's results into outputs/compare/ (results.json and the log).

Usage:
    .venv/bin/python scripts/train/kaggle/fetch_compare.py [slug]      # default: cleany-compare
    .venv/bin/python scripts/tools/build_training_page.py              # -> docs/training_pipeline.html
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", nargs="?", default="cleany-compare")
    parser.add_argument("--user", default=os.environ.get("KAGGLE_USER"))
    args = parser.parse_args()
    if not args.user:
        sys.exit("Error: set KAGGLE_USER or pass --user")
    exe = shutil.which("kaggle") or sys.exit("Error: the kaggle CLI is not on PATH")
    out = ROOT / "outputs/compare"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([exe, "kernels", "output", f"{args.user}/{args.slug}", "-p", str(out), "-o",
                    "--file-pattern", r"(results\.json|.*\.log)$"], check=True)
    print(f"Fetched into {out}: {sorted(p.name for p in out.glob('*') if p.is_file())}")


if __name__ == "__main__":
    main()
