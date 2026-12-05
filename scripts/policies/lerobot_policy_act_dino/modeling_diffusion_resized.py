from lerobot.policies.diffusion.modeling_diffusion import DiffusionPolicy

from .configuration_diffusion_resized import DiffusionResizedConfig


class DiffusionResizedPolicy(DiffusionPolicy):
    config_class = DiffusionResizedConfig
    name = "diffusion_resized"
