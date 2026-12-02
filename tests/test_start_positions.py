"""The start positions of the pick recorder: the drawing, clicks and the slideshow (scripts/common/start_positions.py)."""

from pathlib import Path

import yaml
from start_positions import Picker, layout_for, load_layouts

ROOT = Path(__file__).resolve().parents[1]
LAYOUTS = load_layouts(yaml.safe_load((ROOT / "config" / "start_positions.yaml").read_text()))


def picker(done=()):
    recorded = set(done)
    p = Picker(LAYOUTS, lambda obj, pos: (obj, pos) in recorded)
    p.recorded_set = recorded
    p.set_object("m01", "can")
    return p


def test_the_drawing_has_the_positions_of_the_sketch():
    bottles, caps = LAYOUTS["bottles_cans"], LAYOUTS["caps"]
    assert (sum(p.pose == "stand" for p in bottles.positions), sum(p.pose == "lie" for p in bottles.positions)) == (13, 24)
    assert len(caps.positions) == 31 and all(p.pose in ("stand", "free") for p in caps.positions)
    for layout in LAYOUTS.values():
        for p in layout.positions:
            assert all(0 <= v <= 1 for point in (p.at, p.start, p.end) if point for v in point), p.id


def test_caps_have_their_own_drawing_everything_else_the_bottle_one():
    assert [layout_for(k) for k in ("cap", "can", "bottle", "object")] == ["caps", "bottles_cans", "bottles_cans", "bottles_cans"]
    p = picker()
    p.set_object("c01", "cap")
    assert p.layout_key == "caps" and p.position.id == "c01"


def test_clicking_picks_the_circle_or_the_line_under_it():
    layout = LAYOUTS["bottles_cans"]
    circle, line = layout.get("s04"), layout.get("l13")  # the diagonal runs across the circle
    assert layout.nearest(*circle.at, limit=14).id == "s04"  # on both: the circle
    near_start = (line.start[0] + 0.1 * (line.end[0] - line.start[0]), line.start[1] + 0.1 * (line.end[1] - line.start[1]))
    assert layout.nearest(*near_start, limit=14).id == "l13"  # on the line, away from the circle
    assert layout.nearest(0.3, 0.55, limit=6) is None  # on nothing


def test_the_slideshow_starts_at_the_chosen_position_and_goes_on_after_each_picture():
    p = picker()
    p.select("s02")
    assert p.start_slideshow() and p.position.id == "s02"
    p.recorded_set.add(("m01", "s02"))
    p.after_record()
    assert p.position.id == "s03" and p.slideshow


def test_the_slideshow_passes_recorded_positions_unless_told_not_to():
    p = picker(done=[("m01", "s02")])
    p.select("s01")
    p.start_slideshow()
    p.after_record()
    assert p.position.id == "s03"
    p.skip_recorded = False
    p.select("s01")
    p.start_slideshow()
    p.after_record()
    assert p.position.id == "s02"


def test_the_slideshow_ends_after_the_last_position_and_not_without_one():
    p = picker()
    p.select(p.layout.positions[-1].id)
    p.start_slideshow()
    p.after_record()
    assert not p.slideshow and p.position is p.layout.positions[-1]
    full = picker(done=[("m01", q.id) for q in LAYOUTS["bottles_cans"].positions])
    assert full.start_slideshow() is False and not full.slideshow and len(full.done()) == 47


def test_recorded_positions_are_per_object():
    p = picker(done=[("m01", "s01")])
    assert p.done() == {"s01"}
    p.set_object("m02", "can")
    assert p.done() == set()


def test_every_map_has_ten_freestyle_cells_that_are_never_hit_by_a_click_on_the_map():
    for layout in LAYOUTS.values():
        assert [p.id for p in layout.free] == [f"f{i:02d}" for i in range(1, 11)]
        assert all(layout.nearest(x / 10, y / 10, limit=1e9).pose != "free" for x in range(11) for y in range(11))
        assert layout.get("f03").pose == "free"
