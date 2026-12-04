"""The held-out test pictures go to their own Hub repo: what is staged for upload (scripts/common/test_sync.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "common"))
import test_sync as t  # noqa: E402


def test_only_complete_pairs_and_the_test_objects_are_staged(tmp_path):
    src = tmp_path / "test_images"
    (src / "c-x").mkdir(parents=True)
    for camera in ("front", "wrist"):
        (src / "c-x" / f"s01_{camera}.jpg").write_bytes(b"1")
    (src / "c-x" / "s02_front.jpg").write_bytes(b"1")  # no wrist picture: not a pair
    (src / "c-x" / "s01_front.prev.jpg").write_bytes(b"1")  # a backup of a replaced picture
    (src / "manifest.jsonl").write_text("{}\n")
    (tmp_path / "objects" / "test" / "c-x").mkdir(parents=True)
    (tmp_path / "objects" / "test" / "c-x" / "item.yaml").write_text("class: plastic\n")
    (tmp_path / "objects" / "train" / "m-a").mkdir(parents=True)  # a training object never goes to the test repo
    (tmp_path / "objects" / "train" / "m-a" / "item.yaml").write_text("class: metal\n")

    target = tmp_path / "stage"
    t.stage(src, tmp_path / "objects", target)

    files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if p.is_file())
    assert files == [
        "README.md",
        "images/c-x/s01_front.jpg",
        "images/c-x/s01_wrist.jpg",
        "manifest.jsonl",
        "objects/c-x/item.yaml",
    ]
    assert t.local_pairs(src) == t.pairs(target) == {"c-x/s01"}
