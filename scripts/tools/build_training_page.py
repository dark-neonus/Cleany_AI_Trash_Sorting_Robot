"""Build docs/training_pipeline.html: the page that explains the training and comparison pipeline and shows its results.

Usage:
    python scripts/tools/build_training_page.py [--results outputs/compare/results.json] [--out docs/training_pipeline.html]

Without a results file the page is built with "not in yet" placeholders. With one (fetch_compare.py writes it), the
numbers are embedded, so the page stays a single self-contained file.
"""

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default=str(ROOT / "outputs/compare/results.json"))
    parser.add_argument("--out", default=str(ROOT / "docs/training_pipeline.html"))
    args = parser.parse_args()
    results = Path(args.results)
    payload = json.dumps(json.loads(results.read_text())) if results.exists() else "null"
    page = (ROOT / "scripts/tools/training_page.template.html").read_text()
    page = page.replace("/*RESULTS*/null", payload.replace("</", "<\\/")).replace("__DATE__", f"{date.today():%Y-%m-%d}")
    Path(args.out).write_text(page)
    print(f"{args.out} ({'with results' if payload != 'null' else 'no results yet'})")


if __name__ == "__main__":
    main()
