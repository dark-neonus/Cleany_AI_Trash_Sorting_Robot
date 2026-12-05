from dataclasses import dataclass

from lerobot.configs import PreTrainedConfig
from lerobot.policies.diffusion.configuration_diffusion import DiffusionConfig


@PreTrainedConfig.register_subclass("diffusion_resized")
@dataclass
class DiffusionResizedConfig(DiffusionConfig):
    """Diffusion Policy for cameras of different sizes (our front is 480x640, the wrist 360x640).

    LeRobot's DiffusionConfig insists that all cameras have the same size *before* its own resize_shape is applied,
    but stacks them before resizing. Here the preprocessor resizes every camera to resize_shape first
    (processor_diffusion_resized.ResizeImagesStep), so the policy itself sees equal shapes. Everything else is
    LeRobot's Diffusion Policy.
    """

    resize_shape: tuple[int, int] | None = (240, 320)  # the size ACT-DINO sees

    def validate_features(self) -> None:
        if len(self.image_features) == 0 and self.env_state_feature is None:
            raise ValueError("You must provide at least one image or the environment state among the inputs.")
        # the shape-equality check of DiffusionConfig is dropped: the preprocessor makes the shapes equal
