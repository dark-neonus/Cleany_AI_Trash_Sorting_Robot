"""Sync the held-out test pictures with their own private Hugging Face repo (<namespace>/cleany_pick_v2_test).

Test objects (objects/test) are never recorded as episodes: Record image takes their front + wrist pictures at home,
one pair per start position (data/pick_v2/test_images). They live in a repo of their own, apart from the training data
(cleany_pick_v2, cleany_pick_v2_items), so nothing in training can touch them and whoever evaluates (YOLO, DINO,
first-frame ACT decisions) pulls only this:
      README.md          this layout
      images/<object>/<position>_front.jpg, _wrist.jpg
      labels/<object>/<position>_front.txt   YOLO box of the item in the front picture (scripts/tools/label_test_images.py)
      manifest.jsonl     one line per picture taken (time, session, item_id, position, at)
      objects/<id>/      item.yaml (+ thumb) of every test object: its class and kind

Usage:
    python test_sync.py <push|pull|status> <repo_id> <local_root> [--objects DIR] [--force]

push    Uploads <local_root> (the test_images folder) and the test objects of --objects (objects/). Refused when the
        Hub has more pictures, unless --force.
pull    Downloads the repo to <local_root>.hub (images/, manifest.jsonl, objects/) and copies the pairs that are
        missing into <local_root> (--force: overwrites them). Never deletes anything local.
status  Picture pairs, local vs Hub.
"""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

README = """---
license: apache-2.0
task_categories:
- object-detection
- image-classification
- robotics
---

# Cleany pick v2: held-out test pictures

Objects that were never used for training (neither YOLO, DINO's gallery nor ACT). Each object was put at the start
positions of `assets/start_positions.png` (s01-s13 standing, l01-l24 lying, c01-c21 caps, f01-f10 freestyle) and
photographed with the arm at home: front camera (it hangs upside down, the files are not turned) and wrist camera.

| Path | What |
| --- | --- |
| `images/<object>/<position>_front.jpg`, `_wrist.jpg` | one pair per object and position |
| `labels/<object>/<position>_front.txt` | YOLO label of the front picture: `0 cx cy w h` (class `item`, normalised). Drafted from the tray change (no detector), checked picture by picture; the clear bottle's boxes cover the whole bottle |
| `manifest.jsonl` | one line per picture taken: `time`, `session`, `item_id`, `position`, `at` |
| `objects/<id>/item.yaml` | the object: class (metal, plastic, other), kind, description |
"""


def pairs(root: Path) -> set[str]:
    return {
        f"{p.parent.name}/{p.name.removesuffix('_front.jpg')}"
        for p in (root / "images").glob("*/*_front.jpg")
        if (p.with_name(p.name.replace("_front", "_wrist"))).exists()
    }


def local_pairs(source: Path) -> set[str]:
    return {
        f"{p.parent.name}/{p.name.removesuffix('_front.jpg')}"
        for p in source.glob("*/*_front.jpg")
        if ".prev" not in p.name and p.with_name(p.name.replace("_front", "_wrist")).exists()
    }


def hub_pairs(repo_id: str) -> int | None:
    from huggingface_hub import HfApi
    from huggingface_hub.errors import RepositoryNotFoundError

    try:
        files = set(HfApi().list_repo_files(repo_id, repo_type="dataset"))
    except RepositoryNotFoundError:
        return None
    return sum(
        1
        for f in files
        if f.startswith("images/") and f.endswith("_front.jpg") and f.replace("_front", "_wrist") in files
    )


def stage(source: Path, objects: Path | None, target: Path) -> None:
    """images/ (pairs only, no .prev backups), manifest.jsonl and objects/<id> of the test objects."""
    for name in local_pairs(source):
        obj, position = name.split("/")
        (target / "images" / obj).mkdir(parents=True, exist_ok=True)
        for camera in ("front", "wrist"):
            shutil.copy2(
                source / obj / f"{position}_{camera}.jpg", target / "images" / obj / f"{position}_{camera}.jpg"
            )
    for label in source.glob("*/*_front.txt"):  # the YOLO labels of the front pictures
        (target / "labels" / label.parent.name).mkdir(parents=True, exist_ok=True)
        shutil.copy2(label, target / "labels" / label.parent.name / label.name)
    if (source / "manifest.jsonl").exists():
        shutil.copy2(source / "manifest.jsonl", target / "manifest.jsonl")
    if objects is not None and (objects / "test").exists():
        shutil.copytree(objects / "test", target / "objects")
    (target / "README.md").write_text(README)


def push(repo_id: str, source: Path, objects: Path | None, force: bool) -> None:
    from huggingface_hub import HfApi

    local, hub = len(local_pairs(source)), hub_pairs(repo_id)
    if not local:
        sys.exit(f"Error: no test pictures at {source}")
    if hub is not None and hub > local and not force:
        sys.exit(f"Error: the Hub has {hub} picture pairs, local has {local}. Pull first, or pass --force.")
    api = HfApi()
    api.create_repo(repo_id, repo_type="dataset", private=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage(source, objects, Path(tmp))
        api.upload_folder(
            repo_id=repo_id,
            repo_type="dataset",
            folder_path=tmp,
            delete_patterns=["images/**", "labels/**", "objects/**", "manifest.jsonl"],
            commit_message=f"Sync {local} picture pairs",
        )
    print(f"Pushed {local} picture pairs to https://huggingface.co/datasets/{repo_id} (private)")


def pull(repo_id: str, root: Path, force: bool) -> None:
    """The whole repo goes to <root>.hub (images/, manifest.jsonl, objects/); pairs missing in <root> are copied in."""
    from huggingface_hub import snapshot_download

    hub = hub_pairs(repo_id)
    if hub is None:
        sys.exit(f"Error: {repo_id} not found on the Hub (or you have no access)")
    copy = root.with_name(root.name + ".hub")
    snapshot_download(repo_id, repo_type="dataset", local_dir=copy)
    added = 0
    for name in sorted(pairs(copy)):
        obj, position = name.split("/")
        for camera in ("front", "wrist"):
            target = root / obj / f"{position}_{camera}.jpg"
            if force or not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy / "images" / obj / f"{position}_{camera}.jpg", target)
        label = copy / "labels" / obj / f"{position}_front.txt"
        if label.exists() and (force or not (root / obj / f"{position}_front.txt").exists()):
            shutil.copy2(label, root / obj / f"{position}_front.txt")
        added += 1
    if not (root / "manifest.jsonl").exists() and (copy / "manifest.jsonl").exists():
        shutil.copy2(copy / "manifest.jsonl", root / "manifest.jsonl")
    print(f"Pulled {hub} picture pairs: {copy} (with objects/), pairs in {root}")


def status(repo_id: str, source: Path) -> None:
    local, hub = len(local_pairs(source)), hub_pairs(repo_id)
    print(f"{repo_id}: local {local} picture pairs, hub {hub if hub is not None else '-'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["push", "pull", "status"])
    parser.add_argument("repo_id")
    parser.add_argument("root", type=Path)
    parser.add_argument("--objects", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.command == "push":
        push(args.repo_id, args.root, args.objects, args.force)
    elif args.command == "pull":
        pull(args.repo_id, args.root, args.force)
    else:
        status(args.repo_id, args.root)


if __name__ == "__main__":
    main()
