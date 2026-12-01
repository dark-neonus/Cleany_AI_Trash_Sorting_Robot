"""The item's position relative to the drop mechanism (scripts/common/item_box.py, drop_center.py)."""

from pathlib import Path

import cv2
import numpy as np
import pytest
import torch
import yaml
from drop_center import DropCenterError, find_drop_center
from item_box import item_features

ROOT = Path(__file__).resolve().parents[1]


def test_the_box_is_given_relative_to_the_centre_in_half_images():
    box, centre = np.array([299.0, 329.5, 339.0, 369.5]), np.array([299.0, 329.5])
    assert item_features(box, centre).tolist() == pytest.approx([20 / 320, 20 / 240, 40 / 320, 40 / 240])
    left = item_features(np.array([100.0, 300.0, 200.0, 400.0]), centre)
    assert left[0] < 0 and left[2] == pytest.approx(100 / 320) and left[3] == pytest.approx(100 / 240)


def test_numpy_and_torch_agree_and_batches_work():
    boxes = np.random.default_rng(0).random((5, 4)) * [300, 200, 300, 200] + [0, 0, 300, 250]
    centre = np.array([299.0, 329.5])
    expected = item_features(boxes, np.broadcast_to(centre, (5, 2)))
    got = item_features(torch.tensor(boxes), torch.tensor(centre).expand(5, 2))
    assert expected.shape == (5, 4) and np.allclose(expected, got.numpy(), atol=1e-6)


def test_the_centre_of_the_drop_mechanism_in_the_empty_tray_photo():
    region = yaml.safe_load((ROOT / "config" / "box_pipeline.yaml").read_text())["trigger"]
    measured = find_drop_center(cv2.imread(str(ROOT / "assets" / "empty_tray.jpg")), region["tray_region"])
    assert measured == pytest.approx(region["drop_center"], abs=1.0)  # the config holds what the tool measures


def test_a_tray_without_slits_is_refused():
    with pytest.raises(DropCenterError):
        find_drop_center(np.full((480, 640, 3), 200, np.uint8), [150, 90, 450, 480])
