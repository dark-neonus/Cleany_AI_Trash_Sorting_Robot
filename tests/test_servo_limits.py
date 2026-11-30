"""Switching the follower's limits must not fail on a gripper that is squeezing a solid item."""

import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "common"))
from servo_limits import ServoLimits, make_profiles, move_step  # noqa: E402


class OverloadedBus:
    """A bus whose gripper is in overload: every write that waits for a reply raises, as lerobot does."""

    motors = {"shoulder_pan": 1, "gripper": 6}

    def __init__(self):
        self.synced = []

    def write(self, data_name, motor, value, **kw):
        if motor == "gripper":
            raise RuntimeError(f"Failed to write '{data_name}' on id_=6. [RxPacketError] Overload error!")

    def sync_write(self, data_name, values, **kw):
        self.synced.append((data_name, dict(values)))


def robot():
    return types.SimpleNamespace(bus=OverloadedBus(), config=types.SimpleNamespace(max_relative_target=10.0))


def test_switching_limits_works_with_the_gripper_in_overload():
    r = robot()
    limits = ServoLimits(r, {"move": (150.0, 40, 20.0), "demo": (90.0, 40, 10.0)})
    limits("move")
    limits("demo")
    assert r.config.max_relative_target == 10.0 and isinstance(r.config.max_relative_target, float)
    velocities = [v for name, v in r.bus.synced if name == "Goal_Velocity"]
    assert velocities == [dict.fromkeys(OverloadedBus.motors, 1707), dict.fromkeys(OverloadedBus.motors, 1024)]


def test_the_same_profile_is_not_written_twice():
    r = robot()
    limits = ServoLimits(r, {"move": (150.0, 40, 20.0)})
    limits("move")
    limits("move")
    assert len(r.bus.synced) == 2  # acceleration and velocity, once


def test_profiles_come_from_the_config_and_the_start_limits(monkeypatch):
    monkeypatch.setenv("SERVO_MAX_VELOCITY_DEG", "90")
    monkeypatch.setenv("SERVO_ACCELERATION", "40")
    motion = {"servo_limits": {"max_velocity_deg_s": 150, "acceleration": 40, "max_step_deg": 20}}
    assert make_profiles(motion, 10) == {"move": (150.0, 40, 20.0), "demo": (90.0, 40, 10.0)}
    assert move_step(motion, 10) == 20.0 and move_step({}, 10) == 10.0 and make_profiles({}, 10) == {}
