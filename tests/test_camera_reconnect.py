"""A camera that drops off USB is opened again instead of ending the run."""

import sys
import threading
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "common"))
import camera_reconnect  # noqa: E402


class Camera:
    def __init__(self, fails=1):
        self.config = types.SimpleNamespace(index_or_path="/dev/null")
        self.thread, self.fails = None, fails

    def disconnect(self):
        raise RuntimeError("already gone")

    def connect(self):
        if self.fails:
            self.fails -= 1
            raise RuntimeError("busy")
        self.thread = threading.Thread(target=threading.Event().wait, daemon=True)
        self.thread.start()


class Robot:
    def __init__(self, camera):
        self.cameras = {"front": camera}

    def get_observation(self):
        if self.cameras["front"].thread is None:
            raise RuntimeError("read thread is not running")
        return {"ok": True}


@pytest.fixture(autouse=True)
def no_shell(monkeypatch):
    monkeypatch.setattr(camera_reconnect.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(camera_reconnect.time, "sleep", lambda s: None)


def test_lost_camera_is_opened_again():
    events = []
    robot = Robot(Camera(fails=1))
    assert camera_reconnect.observe(robot, lambda e, **d: events.append(e)) == {"ok": True}
    assert events == ["camera_lost", "camera_reconnected"]


def test_other_errors_are_not_hidden():
    camera = Camera(fails=0)
    camera.connect()
    robot = Robot(camera)
    robot.get_observation = lambda: (_ for _ in ()).throw(RuntimeError("servo"))
    with pytest.raises(RuntimeError, match="servo"):
        camera_reconnect.observe(robot, lambda e, **d: None)


def test_gives_up_when_the_camera_does_not_come_back():
    robot = Robot(Camera(fails=10**9))
    with pytest.raises(RuntimeError, match="did not come back"):
        camera_reconnect.reconnect(robot, "front", lambda e, **d: None, timeout_s=-1)
