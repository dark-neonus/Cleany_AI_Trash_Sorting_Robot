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
