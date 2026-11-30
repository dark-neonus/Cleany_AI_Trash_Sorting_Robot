"""What the box pipeline (box_pipeline.py) needs around its state machine: the event log, the Rerun display,
the pick model's inference, a frame source for --dry-run, and the stop-by-typing watcher.

Importing this module patches lerobot as for every other run on the arm (lerobot_wide_fov: full-FOV camera
capture, follower speed limits from the SERVO_* env vars, staggered torque-on) and installs the emergency
stop (arm_estop, estop window).
"""

import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "common"))
import arm_estop  # noqa: E402
import estop  # noqa: E402

import lerobot_wide_fov  # noqa: E402,F401

arm_estop.install()  # the red emergency stop button releases the follower's torque
estop.start_estop_window()


class EventLog:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("a")
        self.path = path

    def __call__(self, event: str, **data):
        record = {"time": datetime.now().isoformat(timespec="milliseconds"), "event": event, **data}
        self.file.write(json.dumps(record) + "\n")
        self.file.flush()
        details = " ".join(f"{k}={v}" for k, v in data.items())
        print(f"[{record['time'][11:19]}] {event} {details}", flush=True)


class Display:
    """Wrist image, front image with boxes and the pipeline state in a Rerun viewer (--display).

    Compressing the images takes about 12 ms a frame, so it runs in a thread: show() only hands over the
    latest frame (older ones not yet shown are skipped) and never slows the control loop down."""

    def __init__(self, enabled: bool, tray_region):
        self.enabled = enabled
        self.latest = None
        self.ready = threading.Event()
        if enabled:
            import rerun as rr
            import rerun.blueprint as rrb

            self.rr = rr
            rr.init("cleany_pipeline", spawn=True)
            # A fixed layout: without one Rerun guesses, and keeps views of earlier runs around
            rr.send_blueprint(rrb.Blueprint(rrb.Horizontal(
                rrb.Spatial2DView(origin="wrist/image", name="wrist"),
                rrb.Vertical(rrb.Spatial2DView(origin="front/image", name="front"),
                             rrb.TextLogView(origin="state", name="state")))))
            # under front/image, so Rerun draws the boxes on the picture, not in views of their own
            rr.log("front/image/tray", rr.Boxes2D(array=[list(tray_region)], array_format=rr.Box2DFormat.XYXY,
                                                  colors=[(128, 128, 128)], labels=["tray"]), static=True)
            threading.Thread(target=self._loop, name="display", daemon=True).start()

    def show(self, frame_rgb, detections, state: str, wrist_rgb=None):
        if self.enabled:
            self.latest = (frame_rgb, detections, state, wrist_rgb)
            self.ready.set()

    def _loop(self):
        while True:
            self.ready.wait()
            self.ready.clear()
            self._log(*self.latest)

    def _log(self, frame_rgb, detections, state: str, wrist_rgb=None):
        rr = self.rr
        rr.log("front/image", rr.Image(frame_rgb).compress(jpeg_quality=80))
        if wrist_rgb is not None:  # no wrist camera in --dry-run
            rr.log("wrist/image", rr.Image(wrist_rgb).compress(jpeg_quality=80))
        colors = {"metal": (60, 120, 255), "plastic": (60, 220, 60)}  # anything else: grey
        rr.log("front/image/detections", rr.Boxes2D(
            array=[d["box"] for d in detections], array_format=rr.Box2DFormat.XYXY,
            labels=[f"{d['class']} {d['conf']:.2f}" for d in detections],
            colors=[colors.get(d["class"], (160, 160, 160)) for d in detections]))
        rr.log("state", rr.TextLog(state))


class Policy:
    """One model with its pre/post-processors."""

    def __init__(self, path: str, task: str, device: str, n_action_steps: int | None = None):
        """n_action_steps: run the model every n-th call and play its chunk in between, without temporal
        ensembling (inference only, the weights are the same); None keeps the model's setting."""
        from lerobot.configs import PreTrainedConfig
        from lerobot.policies import get_policy_class, make_pre_post_processors

        sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "policies"))
        import lerobot_policy_act_dino  # noqa: F401  registers act_dino (ACT with a DINO encoder)

        config = PreTrainedConfig.from_pretrained(path)
        config.pretrained_path = path
        config.device = device
        if n_action_steps is not None:
            config.temporal_ensemble_coeff = None
            config.n_action_steps = n_action_steps
        self.config = config
        self.policy = get_policy_class(config.type).from_pretrained(path, config=config).to(device).eval()
        self.preprocessor, self.postprocessor = make_pre_post_processors(
            policy_cfg=config, pretrained_path=path,
            preprocessor_overrides={"device_processor": {"device": device}},
        )
        self.path, self.task, self.device = path, task, device

    def predict(self, frame: dict):
        """One action (numpy) from an observation frame: state array and HxWx3 uint8 images, as
        lerobot-rollout --inference.type=sync runs it."""
        import torch

        from lerobot.policies.utils import prepare_observation_for_inference

        with torch.inference_mode():
            batch = prepare_observation_for_inference(dict(frame), torch.device(self.device), self.task, "so101_follower")
            action = self.postprocessor(self.policy.select_action(self.preprocessor(batch)))
        return action.squeeze(0).cpu().numpy()

    def reset(self):
        self.policy.reset()
        self.preprocessor.reset()
        self.postprocessor.reset()


def watch_for_exit(stop: threading.Event):
    """Typing exit (or stop / q) + Enter in the terminal ends the run like Ctrl+C."""
    for line in sys.stdin:
        if line.strip().lower() in ("exit", "stop", "q", "quit"):
            print("Stopping: the arm goes home, then the run ends.", flush=True)
            stop.set()
            return


class FrameSource:
    """Front-camera frames (RGB) for --dry-run: a camera device, a video file or an image."""

    def __init__(self, source: str):
        self.image = None
        self.camera = None
        self.video = None
        if Path(source).suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp"):
            self.image = cv2.cvtColor(cv2.imread(source), cv2.COLOR_BGR2RGB)
        elif Path(source).suffix.lower() in (".mp4", ".avi", ".mkv", ".mov"):
            self.video = cv2.VideoCapture(source)
        else:
            from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig

            self.camera = OpenCVCamera(OpenCVCameraConfig(index_or_path=source, fps=30, width=640, height=480,
                                                          fourcc="MJPG", warmup_s=3))
            self.camera.connect()

    def read(self) -> np.ndarray | None:
        if self.image is not None:
            time.sleep(1 / 30)
            return self.image
        if self.video is not None:
            ok, frame = self.video.read()
            if not ok:
                return None
            time.sleep(1 / 30)
            return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return self.camera.read()

    def close(self):
        if self.camera is not None:
            self.camera.disconnect()
