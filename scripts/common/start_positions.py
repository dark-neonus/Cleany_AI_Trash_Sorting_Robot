"""Where the item starts: the hardcoded start positions of the pick recorder (config/start_positions.yaml).

Instead of random placements, every episode of an object starts at one of the positions of a drawing
(assets/start_positions.png): bottles and cans stand (a circle) or lie along a line, caps have 21 spots. The
panel shows the drawing, the person puts the object at the chosen position, the episode starts there, and its
first frame (front + wrist camera) is the object's picture at that position, shown again next time. Objects
of any kind use the bottles-and-cans layout except caps. The slideshow walks through the positions.

This module is the logic only (no Tk): the layouts, which position a click picks, and the Picker that
holds the chosen position and the slideshow. The panel is scripts/run/pick_positions.py.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

CAP_LAYOUT, DEFAULT_LAYOUT = "caps", "bottles_cans"
FREE, FREE_COUNT = "free", 10  # freestyle cells under each map: the object is put anywhere, at random


class StartPositionsError(Exception):
    pass


@dataclass(frozen=True)
class Position:
    id: str
    pose: str  # "stand" (a circle in the drawing) or "lie" (a line)
    name: str
    at: tuple[float, float] | None = None  # stand: the centre, 0-1 inside the frame
    start: tuple[float, float] | None = None  # lie: the line from ... (0-1)
    end: tuple[float, float] | None = None  # ... to
    directed: bool = False  # lie: the object lies from `start` (centre) with its top toward `end` (the arrow)

    @property
    def centre(self) -> tuple[float, float]:
        if self.pose == FREE:
            return 0.5, 0.5
        if self.at is not None:
            return self.at
        return (self.start[0] + self.end[0]) / 2, (self.start[1] + self.end[1]) / 2

    def distance(self, x: float, y: float, scale: tuple[float, float], reach: float = 0.0) -> float:
        """How far (x, y), in 0-1 frame units, is from the drawn shape in drawing pixels; `reach` is the radius
        of a circle: the distance is to its edge, negative inside, so a circle wins over a line drawn across it."""
        sx, sy = scale
        if self.pose == FREE:  # not on the map: the panel draws these cells under it
            return float("inf")
        if self.at is not None:
            return math.hypot((x - self.at[0]) * sx, (y - self.at[1]) * sy) - reach
        (x1, y1), (x2, y2) = self.start, self.end
        px, py, ax, ay = x * sx, y * sy, x1 * sx, y1 * sy
        dx, dy = x2 * sx - ax, y2 * sy - ay
        length = dx * dx + dy * dy
        t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


@dataclass(frozen=True)
class Layout:
    key: str
    size: tuple[int, int]  # the drawn square, in drawing pixels (the scale of the distances and the canvas)
    positions: tuple[Position, ...]

    def get(self, position_id: str) -> Position:
        for position in self.positions:
            if position.id == position_id:
                return position
        raise KeyError(position_id)

    @property
    def free(self) -> tuple[Position, ...]:
        return tuple(p for p in self.positions if p.pose == FREE)

    def nearest(self, x: float, y: float, limit: float, circle: float = 22.0) -> Position | None:
        """The position under a click at (x, y) (0-1), or None when nothing is within `limit` drawing pixels."""
        best, best_distance = None, float("inf")
        for position in self.positions:
            d = position.distance(x, y, self.size, circle)
            if d <= limit and (best is None or d < best_distance):
                best, best_distance = position, d
        return best


def _point(value) -> tuple[float, float]:
    return float(value[0]), float(value[1])


def load_layouts(config: dict) -> dict[str, Layout]:
    layouts = {}
    for key, raw in config["layouts"].items():
        positions = []
        for p in raw["positions"]:
            positions.append(Position(p["id"], p["pose"], p.get("name", p["id"]),
                                      _point(p["at"]) if "at" in p else None,
                                      _point(p["from"]) if "from" in p else None,
                                      _point(p["to"]) if "to" in p else None, bool(p.get("directed", False))))
        positions += [Position(f"f{i:02d}", FREE, f"freestyle {i}") for i in range(1, int(raw.get("free", FREE_COUNT)) + 1)]
        ids = [p.id for p in positions]
        if len(set(ids)) != len(ids):
            raise StartPositionsError(f"layout {key}: a position id is used twice")
        layouts[key] = Layout(key, tuple(raw["size"]), tuple(positions))
    return layouts



def layout_for(kind: str) -> str:
    """Which drawing an object of this kind (item.yaml `kind`) is placed by."""
    return CAP_LAYOUT if kind == "cap" else DEFAULT_LAYOUT


class Picker:
    """The chosen position and the slideshow. recorded(object_id, position_id) says whether that position has
    its picture already. Not thread safe: the panel's thread owns it."""

    def __init__(self, layouts: dict[str, Layout], recorded: Callable[[str, str], bool]):
        self.layouts, self.recorded = layouts, recorded
        self.object_id, self.layout_key = "", DEFAULT_LAYOUT
        self.position: Position = self.layout.positions[0]
        self.slideshow, self.skip_recorded = False, True

    @property
    def layout(self) -> Layout:
        return self.layouts[self.layout_key]

    def set_object(self, object_id: str, kind: str) -> None:
        """Another object (or the same again): the layout follows its kind. The position stays where it is when
        the layout does not change."""
        key = layout_for(kind)
        if key != self.layout_key:
            self.layout_key, self.position, self.slideshow = key, self.layouts[key].positions[0], False
        self.object_id = object_id

    def select(self, position_id: str) -> None:
        self.position = self.layout.get(position_id)

    def done(self) -> set[str]:
        return {p.id for p in self.layout.positions if self.object_id and self.recorded(self.object_id, p.id)}

    def _todo(self, position: Position) -> bool:
        return not (self.skip_recorded and self.recorded(self.object_id, position.id))

    def start_slideshow(self) -> bool:
        """From the chosen position, or the first one still to do after it. False when there is none."""
        positions = self.layout.positions
        i = positions.index(self.position)
        for candidate in positions[i:] + positions[:i]:
            if self._todo(candidate):
                self.position, self.slideshow = candidate, True
                return True
        self.slideshow = False
        return False

    def stop_slideshow(self) -> None:
        self.slideshow = False

    def step(self, direction: int) -> bool:
        """To the next / previous position; in the slideshow forward passes the positions that are recorded
        (skip_recorded). False at the end: the slideshow ends there."""
        positions = self.layout.positions
        i = positions.index(self.position)
        while 0 <= i + direction < len(positions):
            i += direction
            if direction < 0 or not self.slideshow or self._todo(positions[i]):
                self.position = positions[i]
                return True
        if direction > 0:
            self.slideshow = False
        return False

    def after_record(self) -> None:
        """A picture was just recorded at the chosen position: the slideshow goes on to the next one."""
        if self.slideshow:
            self.step(1)
