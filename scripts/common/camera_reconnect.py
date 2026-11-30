"""Keep a run going when a camera drops off USB.

The front C270 on a USB hub disconnected four times on 2026-11-30 (kernel: error -71) and came back
about 2 s later. lerobot's camera then has no read thread and every observation raises, which ended
the run with the arm wherever it was (it fell when the torque went off on disconnect). observe()
instead opens the lost camera again, with the fixed exposure and white balance a replugged camera
has forgotten (configure_cameras in scripts/config/hardware.sh), and reads on. The arm holds its
last goal meanwhile. Used by the box pipeline and the pick recorder.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RECONNECT_S = 30  # give up after this long: the camera is not coming back


def dead_cameras(robot) -> list[str]:
    return [name for name, cam in robot.cameras.items() if cam.thread is None or not cam.thread.is_alive()]


def observe(robot, log, read=None) -> dict:
    """robot.get_observation() (or read()), reopening any camera that has stopped first."""
    read = read or robot.get_observation
    try:
        return read()
    except RuntimeError:
        dead = dead_cameras(robot)
        if not dead:
            raise
        for name in dead:
            reconnect(robot, name, log)
        return read()


def reconnect(robot, name: str, log, timeout_s: float = RECONNECT_S):
    cam = robot.cameras[name]
    log("camera_lost", camera=name)
    started, last = time.monotonic(), "device not back yet"
    while True:
        try:
            cam.disconnect()
        except Exception:  # noqa: BLE001  already half gone
            pass
        if Path(str(cam.config.index_or_path)).exists():
            try:
                subprocess.run(["bash", "-c", "source scripts/config/hardware.sh && configure_cameras"],
                               cwd=PROJECT_ROOT, env={**os.environ, "PROJECT_ROOT": str(PROJECT_ROOT)},
                               capture_output=True, timeout=10)
                cam.connect()
                log("camera_reconnected", camera=name, seconds=round(time.monotonic() - started, 1))
                return
            except Exception as error:  # noqa: BLE001
                last = error
        if time.monotonic() - started > timeout_s:
            raise RuntimeError(f"camera {name} did not come back in {timeout_s:g} s: {last}")
        time.sleep(1)
