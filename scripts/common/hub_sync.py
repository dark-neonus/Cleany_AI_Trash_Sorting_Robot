"""Upload only what changed: a local folder against a Hub repo, file by file.

HfApi.upload_folder sends every file through the upload path and commits all of them on each push, even when nothing
changed. A push of 169 episodes took minutes for a handful of new ones. Here the Hub's file list (with the git and
LFS hashes it already stores) is compared with the local files, hashed locally (about 2 s for 800 MB), and only new
or changed files are uploaded; Hub files that match delete_patterns and are gone locally are deleted. No commit when
nothing differs.

    from hub_sync import sync_folder
    sync_folder(repo_id, root, delete_patterns=["data/**"], ignore_patterns=["images/**"], commit_message="Sync")
"""

from __future__ import annotations

import hashlib
from fnmatch import fnmatch
from pathlib import Path

# upload_folder's defaults: never upload these
ALWAYS_IGNORED = [".git", ".git/*", "*/.git", "*/.git/*", ".cache/huggingface", ".cache/huggingface/*",
                  "*/.cache/huggingface", "*/.cache/huggingface/*"]
COMMIT_SIZE = 500  # operations per commit: the Hub slows down and may refuse very large commits


def matches(path: str, patterns: list[str]) -> bool:
    """fnmatch as huggingface_hub uses it: "dir/" means everything under dir."""
    return any(fnmatch(path, p + "*" if p.endswith("/") else p) for p in patterns)


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def is_same(data: bytes, remote) -> bool:
    """remote: a RepoFile of list_repo_tree. LFS/xet files carry their sha256, the others their git blob id."""
    if remote.size != len(data):
        return False
    if remote.lfs is not None:
        return remote.lfs.sha256 == hashlib.sha256(data).hexdigest()
    return remote.blob_id == git_blob_id(data)


def plan(local: dict[str, Path], remote: dict, delete_patterns: list[str]) -> tuple[list[str], list[str]]:
    """(paths to upload, paths to delete). local: path in repo -> file; remote: path in repo -> RepoFile."""
    upload = [path for path, file in sorted(local.items())
              if path not in remote or not is_same(file.read_bytes(), remote[path])]
    delete = [path for path in sorted(remote) if path not in local and matches(path, delete_patterns)]
    return upload, delete


def local_files(root: Path, ignore_patterns: list[str]) -> dict[str, Path]:
    ignored = ignore_patterns + ALWAYS_IGNORED
    files = {}
    for file in root.rglob("*"):
        path = file.relative_to(root).as_posix()
        if file.is_file() and not matches(path, ignored):
            files[path] = file
    return files


def sync_folder(repo_id: str, root: Path, delete_patterns: list[str], ignore_patterns: list[str] | None = None,
                commit_message: str = "Sync", repo_type: str = "dataset") -> int:
    """Upload new and changed files of root, delete delete_patterns files that are gone locally. Returns how many
    files were uploaded or deleted (0: nothing to do, no commit)."""
    from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi
    from huggingface_hub.errors import RepositoryNotFoundError, RevisionNotFoundError

    api = HfApi()
    print(f"{repo_id}: comparing with the Hub...", flush=True)
    try:
        remote = {f.path: f for f in api.list_repo_tree(repo_id, repo_type=repo_type, recursive=True)
                  if hasattr(f, "blob_id")}  # files only, not folders
    except (RepositoryNotFoundError, RevisionNotFoundError):  # a new, empty repo
        remote = {}
    upload, delete = plan(local_files(Path(root), ignore_patterns or []), remote, delete_patterns)
    upload_set = set(upload)
    print(f"{repo_id}: {len(upload)} to upload ({sum((Path(root) / p).stat().st_size for p in upload_set) / 1e6:.1f} MB), "
          f"{len(delete)} to delete, {len(remote) - len(delete) - len(upload_set & remote.keys())} unchanged")
    operations = ([CommitOperationAdd(path_in_repo=p, path_or_fileobj=str(Path(root) / p)) for p in upload]
                  + [CommitOperationDelete(path_in_repo=p) for p in delete])
    for start in range(0, len(operations), COMMIT_SIZE):
        part = operations[start:start + COMMIT_SIZE]
        suffix = f" ({start // COMMIT_SIZE + 1}/{-(-len(operations) // COMMIT_SIZE)})" if len(operations) > COMMIT_SIZE else ""
        api.create_commit(repo_id, part, repo_type=repo_type, commit_message=commit_message + suffix)
    return len(operations)
