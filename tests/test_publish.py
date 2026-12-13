import json

import publish
from publish import Counts, Publisher, dataset_name, local_counts, summary


def test_dataset_name_is_what_sync_sh_takes():
    assert dataset_name("cleany-ai/cleany_pick_v2") == "pick_v2"


def test_local_counts_read_the_dataset_records_and_test_pictures(tmp_path):
    (tmp_path / "ep/meta").mkdir(parents=True)
    (tmp_path / "ep/meta/info.json").write_text(json.dumps({"total_episodes": 7}))
    (tmp_path / "records.jsonl").write_text("{}\n{}\n\n{}\n")
    (tmp_path / "test/m01").mkdir(parents=True)
    for name in ("s01_front.jpg", "s01_wrist.jpg", "s02_front.jpg"):  # s02 has no wrist picture: not a pair
        (tmp_path / "test/m01" / name).write_bytes(b"jpg")
    assert local_counts(tmp_path / "ep", tmp_path / "records.jsonl", tmp_path / "test") == Counts(7, 3, 1)


def test_summary_before_and_after_the_hub_answered():
    local = Counts(10, 12, 4)
    assert summary(local, None).endswith("Hub:  not checked yet")
    text = summary(local, Counts(8, 12, 4), pending="episode")
    assert text.splitlines()[0].startswith("Local:  10 episodes · 12 records · 4 test pictures") and "last episode" in text
    assert text.splitlines()[1] == "Hub:  8 episodes · 12 records · 4 test pictures   ->  to publish: 2 episodes"
    assert summary(local, local).endswith("(all uploaded)")


def test_publish_runs_the_push_once_then_counts_the_hub_again(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(publish, "hub_counts", lambda repo, test: Counts(5, 5, None))
    publisher = Publisher("ns/cleany_pick_v2", tmp_path, tmp_path / "records.jsonl", None,
                          run=lambda args: (calls.append(args), (0, "done"))[1])
    publisher._publish()  # what the thread runs
    assert calls == [["push", "pick_v2"]] and publisher.hub == Counts(5, 5, None)
    assert publisher.message == "Published" and not publisher.busy


def test_a_failed_push_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(publish, "hub_counts", lambda repo, test: Counts(5, 5, None))
    publisher = Publisher("ns/cleany_pick_v2", tmp_path, tmp_path / "records.jsonl", None, run=lambda args: (1, "Error: no token"))
    publisher._publish()
    assert publisher.message == "Publish failed (exit 1): Error: no token"
