"""The pick model as the box pipeline's grasper.

The pipeline works in degrees; the model is trained on the pick dataset (docs/pick-dataset.md),
which holds normalised units. So each step builds the observation exactly as the recorder did
(pick_dataset.DatasetRecorder.add) and turns the model's action back into degrees with the
leader's calibration, which is what teleoperation sent the follower.
"""

from __future__ import annotations

import numpy as np
from item_box import DROP_CENTER, ITEM_BOX
from motor_state import JOINTS, STATE_NAMES, training_state


def check_pick_model(input_features: dict) -> list[str]:
    """The model's camera names; refuses a model that was not trained on the pick dataset's state."""
    state = input_features.get("observation.state")
    shape = tuple(state.shape) if state is not None else None
    if shape != (len(STATE_NAMES),):
        raise ValueError(f"not a pick model: observation.state is {shape}, the pick dataset has "
                         f"{len(STATE_NAMES)} values ({', '.join(STATE_NAMES)})")
    return [k.removeprefix("observation.images.") for k in input_features if k.startswith("observation.images.")]


class PickGrasper:
    """reset(start pose), action(obs) -> joint command in degrees (box_states' grasper interface)."""

    def __init__(self, predict, reset, extras, follower_norm, leader_norm, protection_current: float,
                 cameras: list[str], start_gripper: float, drop_center=None, wants_item_box: bool = False):
        """predict(frame) -> the model's action, 6 normalised values in JOINTS order.
        extras() -> the follower's registers (motor_state.read_extras).
        start_gripper: how far the gripper is open (0-100) at hover, as when the demos started.
        wants_item_box: a model of pick dataset v2 is told where the item is: the box the pipeline has found
        (reset), with drop_center (x, y), both raw pixels, as the recorder stored them (item_box.py)."""
        self.predict, self.reset_model, self.extras = predict, reset, extras
        self.fn, self.ln, self.protection = follower_norm, leader_norm, protection_current
        self.cameras, self.start_gripper = cameras, start_gripper
        self.drop_center, self.wants_item_box, self.box = drop_center, wants_item_box, None

    def reset(self, start: dict, box=None):
        """box: the item's box (x0, y0, x1, y1 in the 640x480 front image) the grasp starts on."""
        self.box = box
        self.reset_model()

    def frame(self, obs: dict) -> dict:
        state = training_state(self.fn.positions(obs), self.extras(), self.protection)
        frame = {"observation.state": state, **{f"observation.images.{c}": obs[c] for c in self.cameras}}
        if self.wants_item_box:
            if self.box is None or self.drop_center is None:
                raise ValueError("this model is told where the item is: it needs the item's box and trigger.drop_center")
            frame[ITEM_BOX] = np.asarray(self.box, np.float32)
            frame[DROP_CENTER] = np.asarray(self.drop_center, np.float32)
        return frame

    def action(self, obs: dict) -> dict:
        units = self.predict(self.frame(obs))
        if len(units) != len(JOINTS):
            raise ValueError(f"the model returned {len(units)} values, expected {len(JOINTS)}")
        return self.ln.degrees(units)
