import hashlib
from types import SimpleNamespace

from hub_sync import git_blob_id, local_files, matches, plan


def remote(data: bytes, lfs: bool = False):
    return SimpleNamespace(size=len(data), blob_id=git_blob_id(data),
                           lfs=SimpleNamespace(sha256=hashlib.sha256(data).hexdigest()) if lfs else None)


def test_only_new_and_changed_files_are_uploaded_and_gone_ones_deleted(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/same.parquet").write_bytes(b"same")
    (tmp_path / "data/changed.parquet").write_bytes(b"new content")
    (tmp_path / "data/new.parquet").write_bytes(b"new")
    (tmp_path / "meta.json").write_text("{}")
    hub = {"data/same.parquet": remote(b"same", lfs=True), "data/changed.parquet": remote(b"old content", lfs=True),
           "meta.json": remote(b"{}"), "data/gone.parquet": remote(b"x"), "README.md": remote(b"card")}
    upload, delete = plan(local_files(tmp_path, []), hub, ["data/**"])
    assert upload == ["data/changed.parquet", "data/new.parquet"]
    assert delete == ["data/gone.parquet"]  # README.md is not in delete_patterns: kept


def test_ignored_and_cache_files_are_not_uploaded(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images/a.png").write_bytes(b"a")
    (tmp_path / ".cache/huggingface").mkdir(parents=True)
    (tmp_path / ".cache/huggingface/x").write_bytes(b"x")
    (tmp_path / "keep.txt").write_bytes(b"k")
    assert list(local_files(tmp_path, ["images/**"])) == ["keep.txt"]


def test_matches_like_huggingface_hub():
    assert matches("videos/front/chunk-000/file-001.mp4", ["videos/**"])
    assert matches("registry/objects/a.yaml", ["registry/"])
    assert not matches("README.md", ["data/**"])
