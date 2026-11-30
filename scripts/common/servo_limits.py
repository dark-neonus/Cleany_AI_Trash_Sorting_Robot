"""Two sets of follower limits: fast for scripted moves, the recording's for the demonstrations.

lerobot_wide_fov.py writes the servos' speed limit and acceleration once at connect, from the SERVO_*
env vars (90 deg/s, acceleration 40, with --max-step 10: the pick dataset is recorded with them). A scripted
move under those limits lags its plan and the plan waits: home -> hover took 3.3 s instead of 1.5
(2026-11-30). So scripted moves run under motion.servo_limits of config/box_pipeline.yaml, and the parts
that must move as in the demonstrations (the pick model's grasp, the recorder's teleoperated episode) under
the limits the run was started with. BoxPipeline.move_to switches to "move"; the grasp and the recorder's
ARMED state switch to "demo".
"""

from __future__ import annotations

import os

from comm_retry import retry

STEPS_PER_DEGREE = 4096 / 360


def make_profiles(motion: dict, max_step: float) -> dict:
    """{"move": ..., "demo": ...} -> (max velocity deg/s, acceleration 0-254, max step deg); empty without
    motion.servo_limits (everything then keeps the limits set at connect)."""
    servo = motion.get("servo_limits")
    if not servo:
        return {}
    return {"move": (float(servo["max_velocity_deg_s"]), int(servo["acceleration"]), float(servo["max_step_deg"])),
            "demo": (float(os.environ.get("SERVO_MAX_VELOCITY_DEG", 90)), int(os.environ.get("SERVO_ACCELERATION", 40)),
                     float(max_step))}


def move_step(motion: dict, max_step: float) -> float:
    """The step limit scripted moves run with (paced moves keep their lag below it)."""
    servo = motion.get("servo_limits")
    return float(servo["max_step_deg"]) if servo else float(max_step)


class ServoLimits:
    """limits(name): write a profile into the follower's servo RAM, only when it changes.

    sync_write, not write: a servo in overload (the gripper squeezing a solid item) answers every write that
    asks for a reply with an Overload error, and lerobot raises it although the write went through
    (safe_disconnect.py). With write(), switching back to the fast limits after an episode ended the pick
    recorder 7 times on 2026-11-30. A sync write gets no reply, as arm_estop.py's writes."""

    def __init__(self, robot, profiles: dict):
        self.robot, self.profiles, self.current = robot, profiles, None

    def __call__(self, name: str):
        profile = self.profiles.get(name)
        if profile is None or profile == self.current:
            return
        velocity, acceleration, step = profile
        motors = list(self.robot.bus.motors)
        retry(self.robot.bus.sync_write, "Acceleration", dict.fromkeys(motors, int(acceleration)))
        retry(self.robot.bus.sync_write, "Goal_Velocity", dict.fromkeys(motors, round(velocity * STEPS_PER_DEGREE)))
        self.robot.config.max_relative_target = float(step)  # lerobot takes a float or a dict, not an int
        self.current = profile
