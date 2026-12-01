"""Where the item is, as the pick model v2 is told: its YOLO box relative to the drop mechanism.

The dataset stores the raw numbers, so they can be re-read in any way later:
  observation.item_box     x0, y0, x1, y1 of the item's box in the 640x480 front image, pixels
  observation.drop_center  x, y of the centre of the drop mechanism, pixels (trigger.drop_center)
Both are constant through an episode (the box found at hover, as the pipeline has it when it starts the model).
At training and at run time the same function turns them into the model's `observation.environment_state`
(processor_act_dino.py): the box centre minus the mechanism's centre, and the box's width and height, all
divided by half the image size so they are about [-1, 1].
"""

from __future__ import annotations

import numpy as np

IMAGE_W, IMAGE_H = 640, 480
ITEM_BOX, DROP_CENTER, ENV_STATE = "observation.item_box", "observation.drop_center", "observation.environment_state"
ENV_NAMES = ["dx", "dy", "w", "h"]


def item_features(box, drop_center):
    """(..., 4) box x0 y0 x1 y1 and (..., 2) drop centre -> (..., 4) dx, dy, w, h. numpy arrays or torch tensors."""
    half_w, half_h = IMAGE_W / 2, IMAGE_H / 2
    columns = [((box[..., 0] + box[..., 2]) / 2 - drop_center[..., 0]) / half_w,
               ((box[..., 1] + box[..., 3]) / 2 - drop_center[..., 1]) / half_h,
               (box[..., 2] - box[..., 0]) / half_w,
               (box[..., 3] - box[..., 1]) / half_h]
    if isinstance(box, np.ndarray):
        return np.stack(columns, axis=-1).astype(np.float32)
    import torch

    return torch.stack(columns, dim=-1)
