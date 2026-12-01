import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from motor_state import JOINTS, Normaliser
from pick_grasper import PickGrasper, check_pick_model

CALIBRATION = Path(__file__).resolve().parents[1] / "calibration"
POSE = {"shoulder_pan.pos": 3.0, "shoulder_lift.pos": -23.0, "elbow_flex.pos": 8.0, "wrist_flex.pos": 90.0,
        "wrist_roll.pos": -85.0, "gripper.pos": 30.0}


def normaliser(arm):
    return Normaliser.from_calibration(json.loads((CALIBRATION / f"{arm}_arm.json").read_text()))


def test_observation_and_action_use_each_arms_calibration():
    follower, leader = normaliser("follower"), normaliser("leader")
    seen = {}

    def predict(frame):
        seen.update(frame)
        return leader.positions(POSE)  # the model says: go where the leader was at POSE

    extras = {"current": np.arange(6) * 10.0, "load": np.arange(6) * 100.0}
    grasper = PickGrasper(predict, lambda: None, lambda: extras, follower, leader, 250.0, ["front", "wrist"], 30)
    image = np.zeros((4, 4, 3), np.uint8)
    command = grasper.action({**POSE, "front": image, "wrist": image})

    assert seen["observation.state"][:6] == pytest.approx(follower.positions(POSE))
    assert seen["observation.state"][6:] == pytest.approx([50 / 250, 500 / 1000])  # the gripper's
    assert set(seen) == {"observation.state", "observation.images.front", "observation.images.wrist"}
    assert [command[f"{j}.pos"] for j in JOINTS] == pytest.approx([POSE[f"{j}.pos"] for j in JOINTS], abs=0.01)


def test_only_a_model_with_the_pick_state_is_accepted():
    feature = SimpleNamespace(shape=(8,))
    assert check_pick_model({"observation.state": feature, "observation.images.front": None}) == ["front"]
    with pytest.raises(ValueError, match="not a pick model"):
        check_pick_model({"observation.state": SimpleNamespace(shape=(6,))})


def test_a_v2_model_is_told_where_the_item_is_in_raw_pixels():
    follower, leader = normaliser("follower"), normaliser("leader")
    seen = {}
    grasper = PickGrasper(lambda f: seen.update(f) or leader.positions(POSE), lambda: None,
                          lambda: {"current": np.zeros(6), "load": np.zeros(6)}, follower, leader, 250.0, ["front"], 3,
                          drop_center=(299.0, 329.5), wants_item_box=True)
    image = np.zeros((4, 4, 3), np.uint8)
    with pytest.raises(ValueError, match="needs the item's box"):
        grasper.action({**POSE, "front": image})  # no box yet
    grasper.reset(POSE, [200.0, 100.0, 280.0, 220.0])
    grasper.action({**POSE, "front": image})
    assert seen["observation.item_box"].tolist() == [200.0, 100.0, 280.0, 220.0]
    assert seen["observation.drop_center"].tolist() == [299.0, 329.5]
