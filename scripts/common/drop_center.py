"""The centre of the drop mechanism in the front camera's image (640x480, as the camera delivers it).

The mechanism is two doors that make the tray's floor. Each side of the floor has two black slits (the
gaps the doors swing through, top and bottom, in an empty-tray photo: assets/empty_tray.jpg). The floor
is the quadrilateral between the inner edges of the four slits, and the centre of the mechanism is the
mean of its four corners. It is measured once from an empty-tray photo (scripts/tools/drop_center.py) and
saved as `trigger.drop_center` in config/box_pipeline.yaml; the pick recorder stores it with every frame
and the pick model gets the item's position relative to it (item_box.py).
"""

from __future__ import annotations

import cv2
import numpy as np

DARK = 70  # grey level below which a pixel belongs to a slit
MIN_AREA, MIN_ELONGATION, MAX_WIDTH = 150, 4.0, 30  # a slit is a thin vertical dark bar


class DropCenterError(ValueError):
    pass


def find_slits(frame: np.ndarray, region) -> list[tuple[int, int, int, int]]:
    """(x, y, w, h) of the thin vertical dark bars inside the tray region, in image coordinates."""
    x0, y0, x1, y1 = (int(v) for v in region)
    grey = np.asarray(frame)[y0:y1, x0:x1].mean(axis=2) if np.ndim(frame) == 3 else np.asarray(frame)[y0:y1, x0:x1]
    count, _, stats, _ = cv2.connectedComponentsWithStats((grey < DARK).astype(np.uint8))
    slits = []
    for i in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[i])
        if area >= MIN_AREA and w <= MAX_WIDTH and h >= MIN_ELONGATION * w:
            slits.append((x + x0, y + y0, w, h))
    return slits


def find_drop_center(frame: np.ndarray, region) -> tuple[float, float]:
    """(x, y) of the mechanism's centre from an empty-tray photo; DropCenterError when the four slits are not found."""
    slits = find_slits(frame, region)
    mid = (region[0] + region[2]) / 2
    left = sorted((s for s in slits if s[0] + s[2] / 2 < mid), key=lambda s: s[1])
    right = sorted((s for s in slits if s[0] + s[2] / 2 >= mid), key=lambda s: s[1])
    if len(left) != 2 or len(right) != 2:
        raise DropCenterError(f"expected two slits on each side of the tray, found {len(left)} left and {len(right)} "
                              f"right: is the tray empty and the region right?")
    corners = [(left[0][0] + left[0][2], left[0][1]),  # inner edge, outer end of each slit
               (left[1][0] + left[1][2], left[1][1] + left[1][3]),
               (right[0][0], right[0][1]),
               (right[1][0], right[1][1] + right[1][3])]
    return (round(sum(c[0] for c in corners) / 4, 1), round(sum(c[1] for c in corners) / 4, 1))
