"""Publish button of the pick recorder (scripts/run/pick_panel.py): how much is recorded locally, how much
of it is on the Hub, and the upload itself (scripts/dataset/sync.sh push <dataset>, which uploads only new
and changed files: hub_sync.py).

Counted, locally and on the Hub:
  episodes       meta/info.json of the LeRobot dataset (<namespace>/cleany_<dataset>)
  records        records.jsonl of the items side (<namespace>/cleany_<dataset>_items): one per kept episode or `other` item
  test pictures  front + wrist pairs of the held-out objects (<namespace>/cleany_<dataset>_test)

The Hub is asked in a thread (at start and after every upload), so the panel never waits for the network.
"""

from __future__ import annotations

import codecs
import os
import re
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Counts:
    episodes: int | None = None
    records: int | None = None
    tests: int | None = None


def dataset_name(repo_id: str) -> str:
    """cleany-ai/cleany_pick_v2 -> pick_v2, the name sync.sh takes."""
    return repo_id.split("/")[-1].removeprefix("cleany_")


def local_counts(episodes_root: Path, records: Path, test_images: Path | None) -> Counts:
    from dataset_sync import local_episodes
    from items_sync import count_records
    from test_sync import local_pairs

    return Counts(local_episodes(episodes_root), count_records(records),
                  len(local_pairs(test_images)) if test_images is not None and test_images.exists() else None)


def hub_counts(repo_id: str, test: bool) -> Counts:
    from dataset_sync import hub_episodes
    from items_sync import hub_records
    from test_sync import hub_pairs

    return Counts(hub_episodes(repo_id), hub_records(f"{repo_id}_items"), hub_pairs(f"{repo_id}_test") if test else None)


def missing(local: int | None, hub: int | None) -> int:
    return max(0, (local or 0) - (hub or 0))


def summary(local: Counts, hub: Counts | None, pending: str = "") -> str:
    """Two lines for the panel: what is here, what is on the Hub and what is not uploaded yet."""
    names = [("episodes", local.episodes, hub and hub.episodes), ("records", local.records, hub and hub.records)]
    if local.tests is not None:
        names.append(("test pictures", local.tests, hub and hub.tests))
    here = "Local:  " + " · ".join(f"{n or 0} {name}" for name, n, _ in names)
    if pending:
        here += f"  (+ the last {pending}: kept on Publish)"
    if hub is None:
        return here + "\nHub:  not checked yet"
    there = "Hub:  " + " · ".join(f"{n or 0} {name}" for name, _, n in names)
    behind = [f"{missing(a, b)} {name}" for name, a, b in names if missing(a, b)]
    return here + "\n" + there + ("   ->  to publish: " + ", ".join(behind) if behind else "   (all uploaded)")


class Publisher:
    """Counts and the upload; every method is safe to call from the Tk thread."""

    def __init__(self, repo_id: str, episodes_root: Path, records: Path, test_images: Path | None, run=None):
        """run(args) -> (return code, last output line): runs the upload (tests pass a fake)."""
        self.repo_id, self.episodes_root, self.records, self.test_images = repo_id, episodes_root, records, test_images
        self.run = run or self._run_sync
        self.hub: Counts | None = None  # None until the Hub answered
        self.message = "Checking the Hub..."
        self.busy = False  # an upload is running: the session records nothing meanwhile
        self.lock = threading.Lock()

    def local(self) -> Counts:
        return local_counts(self.episodes_root, self.records, self.test_images)

    def unpublished(self) -> bool:
        local, hub = self.local(), self.hub
        if hub is None:
            return False
        return any(missing(a, b) for a, b in ((local.episodes, hub.episodes), (local.records, hub.records),
                                               (local.tests, hub.tests)))

    def check_hub(self):
        threading.Thread(target=self._check_hub, name="hub_counts", daemon=True).start()

    def _check_hub(self, after_upload: str = ""):
        try:
            hub = hub_counts(self.repo_id, self.test_images is not None)
        except Exception as error:  # noqa: BLE001  offline, not logged in: the panel says so, recording goes on
            self.message = ((after_upload + ". ") if after_upload else "") + \
                f"Cannot reach the Hub ({type(error).__name__}): counts on the Hub unknown"
            return
        with self.lock:
            self.hub = hub
            self.message = after_upload

    def publish(self) -> bool:
        """Start the upload in a thread. False if one is running already."""
        with self.lock:
            if self.busy:
                return False
            self.busy = True
            self.message = "Publishing: only new and changed files are uploaded..."
        threading.Thread(target=self._publish, name="publish", daemon=True).start()
        return True

    def _publish(self):
        try:
            code, last = self.run(["push", dataset_name(self.repo_id)])
            done = "Published" if code == 0 else f"Publish failed (exit {code}): {last}"
        except Exception as error:  # noqa: BLE001
            done = f"Publish failed: {type(error).__name__}: {error}"
        try:
            self._check_hub(done)
        finally:
            self.busy = False

    def _run_sync(self, args: list[str]) -> tuple[int, str]:
        """Run sync.sh: its output goes to the terminal as it comes, and the panel shows the step and the
        progress (Progress)."""
        process = subprocess.Popen([str(PROJECT_ROOT / "scripts" / "dataset" / "sync.sh"), *args], cwd=PROJECT_ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   env={**os.environ, "PYTHONUNBUFFERED": "1"})  # else python prints only at exit
        progress = Progress()
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        while chunk := os.read(process.stdout.fileno(), 4096):
            sys.stdout.buffer.write(chunk)  # as it is: tqdm redraws its bars in place
            sys.stdout.flush()
            if progress.feed(decoder.decode(chunk)):
                self.message = "Publishing: " + progress.text()
        process.wait()
        return process.returncode, progress.last


BAR = re.compile(r"\|[^|]*\|")  # the |█████     | of a tqdm line


class Progress:
    """Reads the upload's output as it comes: the step (`<repo>: N to upload (X MB) ...`, `Pushed ...`) and the
    last overall progress bar of the Hub upload; per-file bars (`  ...name.jpg: 40%`) are left out."""

    def __init__(self):
        self.partial = ""
        self.step = ""
        self.bar = ""
        self.last = ""  # the last whole line: the error when the push fails

    def feed(self, text: str) -> bool:
        """Add output; True if the step or the progress changed."""
        lines = re.split(r"[\r\n]", self.partial + text)
        self.partial = lines.pop()
        changed = False
        for line in (line.strip() for line in lines):
            if not line:
                continue
            if "%" in line and BAR.search(line):
                if not line.startswith("...") and not line.startswith("[+"):
                    self.bar = " ".join(BAR.sub(" ", line).split())
                    changed = True
            else:
                self.last = line
                self.step, self.bar = re.sub(r"^[\w.-]+/", "", line), ""  # cleany-ai/cleany_pick_v2 -> cleany_pick_v2
                changed = True
        return changed

    def text(self) -> str:
        text = self.step + (f"  ·  {self.bar}" if self.bar else "")
        return text if len(text) <= 150 else text[:147] + "..."  # one line of the panel
