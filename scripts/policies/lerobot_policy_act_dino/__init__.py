"""ACT with a frozen DINO ViT as the image encoder (`--policy.type=act_dino`).

A LeRobot policy plugin: importing this package registers the `act_dino` config, and LeRobot
finds the policy and processors from it by naming convention (modeling_act_dino.ACTDinoPolicy,
processor_act_dino.make_act_dino_pre_post_processors). The project scripts import it themselves
(scripts/common/train_with_controls.py, scripts/run/pipeline_support.Policy), so it does not need to
be pip-installed.

Also `diffusion_resized`: LeRobot's Diffusion Policy for cameras of different sizes (the comparison model).
Why and how: docs/pipeline-proposal.md (Grasp model) and docs/box-pipeline.md (Pick model).
"""

import sys
from pathlib import Path

# the policy turns pixels into relative positions with scripts/common/item_box.py
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))

from . import processor_act_dino, processor_diffusion_resized  # noqa: E402,F401  (register the processor steps)
from .configuration_act_dino import ACTDinoConfig  # noqa: E402
from .configuration_diffusion_resized import DiffusionResizedConfig  # noqa: E402

__all__ = ["ACTDinoConfig", "DiffusionResizedConfig"]
