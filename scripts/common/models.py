"""Resolve a model name from config/default.yaml to what a script can load.

Usage:
    python models.py <name>        # e.g. yolo, yolo_base
    python models.py latest        # download the newest trained detector and pick model on the Hub

Prints a Hub repo id as is (LeRobot downloads ACT models itself) and downloads a
"<repo id>/<file>" entry, printing the local path of the file in the Hugging Face cache.
A local path (an existing file or folder) is printed unchanged, so config entries may also
point at a checkpoint on disk.

`latest` looks at the model names in HF_NAMESPACE (<setup>_<model>_<YYYYmmdd_HHMM>, current SETUP_NAME only),
not at the configs: it prints how to use what it downloaded and changes no config.
"""

import os
import re
import sys
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG = PROJECT_ROOT / "config" / "default.yaml"
# Defaults as in scripts/config/datasets.sh
NAMESPACE = os.environ.get("HF_NAMESPACE", "cleany-ai")
SETUP = os.environ.get("SETUP_NAME", "setupv3")
KINDS = {"yolo": "yolo", "pick": "act(?:_dino)?_pick"}  # role -> model part of the repo name


def resolve(spec: str) -> str:
    if (PROJECT_ROOT / spec).exists() or Path(spec).exists():
        return spec
    parts = spec.split("/")
    if len(parts) == 2:  # "<owner>/<repo>": a model repo, loaded by repo id
        return spec
    if len(parts) >= 3:  # "<owner>/<repo>/<file in repo>"
        from huggingface_hub import hf_hub_download

        return hf_hub_download("/".join(parts[:2]), "/".join(parts[2:]))
    raise ValueError(f"Not a local path, a repo id or a '<repo id>/<file>': {spec}")


def model(name: str) -> str:
    models = yaml.safe_load(CONFIG.read_text())["models"]
    if name not in models:
        raise KeyError(f"No model '{name}' in {CONFIG} (have: {', '.join(models)})")
    return resolve(models[name])


def newest(repo_ids: list[str], kind: str, setup: str = SETUP) -> str | None:
    """The repo of this kind and setup with the latest training timestamp in its name."""
    pattern = re.compile(rf"[^/]+/{re.escape(setup)}_{KINDS[kind]}_(\d{{8}}_\d{{4}})")
    stamped = [(match[1], repo_id) for repo_id in repo_ids if (match := pattern.fullmatch(repo_id))]
    return max(stamped)[1] if stamped else None


def pull_latest() -> None:
    from huggingface_hub import HfApi, hf_hub_download, snapshot_download

    repo_ids = [repo.id for repo in HfApi().list_models(author=NAMESPACE)]
    yolo, pick = newest(repo_ids, "yolo"), newest(repo_ids, "pick")
    if yolo is None and pick is None:
        sys.exit(f"Error: no {SETUP} models in {NAMESPACE} (logged in? `hf auth login`)")
    if yolo:
        path = hf_hub_download(yolo, "best.pt")
        print(f"Detector:   {yolo}\n  use once: env YOLO_MODEL={path} <script>\n"
              f"  for all:  models.yolo: {yolo}/best.pt in config/default.yaml")
    if pick:
        snapshot_download(pick)
        print(f"Pick model: {pick}\n  use once: env GRASP_MODEL={pick} <script>\n"
              f"  for all:  grasp.model: {pick} in config/box_pipeline.yaml")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "latest":
        pull_latest()
    else:
        print(model(sys.argv[1]))
