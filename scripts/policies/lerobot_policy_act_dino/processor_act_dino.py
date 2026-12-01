from dataclasses import dataclass

from item_box import DROP_CENTER, ENV_STATE, ITEM_BOX, item_features

from lerobot.policies.act.processor_act import make_act_pre_post_processors
from lerobot.processor import NormalizerProcessorStep, ObservationProcessorStep, ProcessorStepRegistry

from .configuration_act_dino import ACTDinoConfig


@dataclass
@ProcessorStepRegistry.register(name="act_dino_item_state")
class ItemStateStep(ObservationProcessorStep):
    """observation.environment_state (dx, dy, w, h of the item's box relative to the drop mechanism) from the
    raw observation.item_box and observation.drop_center (scripts/common/item_box.py). Before the normaliser:
    it needs the raw pixels, and the result has no statistics of its own (it is already about [-1, 1])."""

    def observation(self, observation):
        missing = [k for k in (ITEM_BOX, DROP_CENTER) if k not in observation]
        if missing:
            raise ValueError(f"this model needs {', '.join(missing)}: the pick dataset v2 records them, and the "
                             f"pipeline passes them from the item's box (PickGrasper)")
        return {**observation, ENV_STATE: item_features(observation[ITEM_BOX].float(), observation[DROP_CENTER].float())}

    def get_config(self) -> dict:
        return {}

    def transform_features(self, features):
        return features


def make_act_dino_pre_post_processors(config: ACTDinoConfig, dataset_stats=None):
    """Same as ACT. Images are normalised with ImageNet mean/std (lerobot-train's default
    dataset.use_imagenet_stats=true), which is what DINO expects. With item_box the item's relative
    position is worked out first (ItemStateStep)."""
    pre, post = make_act_pre_post_processors(config, dataset_stats)
    if config.item_box:
        at = next(i for i, step in enumerate(pre.steps) if isinstance(step, NormalizerProcessorStep))
        pre.steps.insert(at, ItemStateStep())
    return pre, post
