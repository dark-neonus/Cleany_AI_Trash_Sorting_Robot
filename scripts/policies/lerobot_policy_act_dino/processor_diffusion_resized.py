from dataclasses import dataclass

import torch.nn.functional as F

from lerobot.policies.diffusion.processor_diffusion import make_diffusion_pre_post_processors
from lerobot.processor import NormalizerProcessorStep, ObservationProcessorStep, ProcessorStepRegistry

from .configuration_diffusion_resized import DiffusionResizedConfig


@dataclass
@ProcessorStepRegistry.register(name="diffusion_resized_images")
class ResizeImagesStep(ObservationProcessorStep):
    """Every camera image to (height, width), whatever its size and leading dimensions ((C,H,W), (B,C,H,W) or
    (B,T,C,H,W))."""

    height: int = 240
    width: int = 320

    def observation(self, observation):
        out = dict(observation)
        for key, image in observation.items():
            if (key.startswith("observation.images.") and image.ndim >= 3 and image.is_floating_point()  # not the *_is_pad masks
                    and tuple(image.shape[-2:]) != (self.height, self.width)):
                lead = image.shape[:-3]
                flat = image.reshape(-1, *image.shape[-3:]).float()
                flat = F.interpolate(flat, size=(self.height, self.width), mode="bilinear", antialias=True, align_corners=False)
                out[key] = flat.reshape(*lead, *flat.shape[-3:])
        return out

    def get_config(self) -> dict:
        return {"height": self.height, "width": self.width}

    def transform_features(self, features):
        return features


def make_diffusion_resized_pre_post_processors(config: DiffusionResizedConfig, dataset_stats=None):
    pre, post = make_diffusion_pre_post_processors(config, dataset_stats)
    at = next(i for i, step in enumerate(pre.steps) if isinstance(step, NormalizerProcessorStep))
    pre.steps.insert(at, ResizeImagesStep(*config.resize_shape))
    return pre, post
