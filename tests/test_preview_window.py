"""What the live view draws over the front camera (no window needed)."""

from preview_window import Overlay

DETECTION = {"class": "item", "conf": 0.91, "box": [200, 200, 300, 400]}
ITEMS = [{"cls": "plastic", "box": [200, 200, 300, 400], "distances": {"metal": 0.17, "plastic": 0.056}, "why": "ok"},
         {"cls": "other", "box": [320, 200, 400, 300], "distances": {}, "why": "no crop"}]


def test_yolo_boxes_are_held_briefly_between_its_runs():
    overlay = Overlay()
    overlay.frame([DETECTION], "WAIT change 0.010", now=10.0)
    overlay.frame([], "WAIT change 0.010", now=10.1)  # YOLO did not run on this frame
    assert [s["label"] for s in overlay.shapes(10.2)] == ["YOLO item 0.91"]
    assert overlay.shapes(11.0) == []


def test_dino_results_replace_yolo_boxes_and_mark_the_target():
    overlay = Overlay()
    overlay.frame([DETECTION], "CLASSIFY", now=1.0)
    overlay.event("classified", {"items": ITEMS})
    overlay.event("target", {"cls": "plastic", "box": [200, 200, 300, 400]})
    first, second = overlay.shapes(60.0)  # not timed out like YOLO's
    assert first["label"] == "> plastic\nmetal 0.170  plastic 0.056" and first["width"] == 4
    assert second["label"] == "other\nno crop" and second["width"] == 2


def test_results_stay_while_grasping_and_go_when_the_item_is_carried():
    overlay = Overlay()
    overlay.event("classified", {"items": ITEMS})
    overlay.event("state", {"state": "HOVER"})
    overlay.event("state", {"state": "GRASP"})
    assert len(overlay.shapes(0.0)) == 2
    overlay.event("state", {"state": "CARRY"})
    assert overlay.shapes(0.0) == []
