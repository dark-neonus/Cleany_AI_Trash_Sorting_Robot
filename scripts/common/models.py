"""Resolve a model name from config/default.yaml to what a script can load.

Usage:
    python models.py <name>        # e.g. yolo, yolo_base
    python models.py latest        # download the newest trained detector and pick model on the Hub
    python models.py latest-v2     # the same for the v2 models (<setup>_yolo_v2_..., <setup>_act_dino_pick_v2_...)

Prints a Hub repo id as is (LeRobot downloads ACT models itself) and downloads a
"<repo id>/<file>" entry, printing the local path of the file in the Hugging Face cache.
A local path (an existing file or folder) is printed unchanged, so config entries may also
point at a checkpoint on disk.

A config entry may also be `latest` (models.yolo here, grasp.model in config/box_pipeline.yaml): the newest
model in HF_NAMESPACE by the timestamp in its name (<setup>_<model>_<YYYYmmdd_HHMM>, current SETUP_NAME only),
or the newest one already downloaded when the Hub cannot be reached. The `latest` command downloads both.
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
KINDS = {"yolo": "yolo", "pick": "act(?:_dino)?_pick",  # role -> model part of the repo name
         "yolo_v2": "yolo_v2", "pick_v2": "act(?:_dino)?_pick_v2"}  # the models of dataset pick_v2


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
    if models[name] == "latest":
        from huggingface_hub import hf_hub_download

        return hf_hub_download(latest(name), "best.pt")
    return resolve(models[name])


def newest(repo_ids: list[str], kind: str, setup: str = SETUP) -> str | None:
    """The repo of this kind and setup with the latest training timestamp in its name."""
    pattern = re.compile(rf"[^/]+/{re.escape(setup)}_{KINDS[kind]}_(\d{{8}}_\d{{4}})")
    stamped = [(match[1], repo_id) for repo_id in repo_ids if (match := pattern.fullmatch(repo_id))]
    return max(stamped)[1] if stamped else None


def latest(kind: str) -> str:
    """Repo id of the newest model of this kind: on the Hub, else among the downloaded ones.
    Says which one on stderr (stdout is what the shell scripts capture)."""
    from huggingface_hub import HfApi, scan_cache_dir

    try:
        repo_id = newest([repo.id for repo in HfApi().list_models(author=NAMESPACE)], kind)
    except Exception as error:  # offline, Hub down, bad token
        print(f"Cannot list the Hub ({type(error).__name__})", file=sys.stderr)
        repo_id = None
    source = "on the Hub"
    if repo_id is None:
        cached = [repo.repo_id for repo in scan_cache_dir().repos
                  if repo.repo_type == "model" and repo.repo_id.startswith(f"{NAMESPACE}/")]
        repo_id, source = newest(cached, kind), "downloaded; the Hub was not checked or has none"
    if repo_id is None:
        sys.exit(f"Error: no {SETUP} {kind} model in {NAMESPACE} (logged in? `hf auth login`)")
    print(f"Latest {kind} model ({source}): {repo_id}", file=sys.stderr)
    return repo_id


def pull_latest(suffix: str = "") -> None:
    from huggingface_hub import hf_hub_download, snapshot_download

    hf_hub_download(latest(f"yolo{suffix}"), "best.pt")
    snapshot_download(latest(f"pick{suffix}"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] in ("latest", "latest-v2"):
        pull_latest("_v2" if sys.argv[1] == "latest-v2" else "")
    else:
        print(model(sys.argv[1]))
