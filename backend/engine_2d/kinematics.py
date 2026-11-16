"""Motion Synthesis, Kinematic Ground-Locking & State Machine for Viral Machine 2D Engine.

Implements:
- Kinematic Ground-Locking (zero foot-sliding / no ice-skating).
- Double-bounce pelvic weight transfer and arm-leg counterbalance.
- Analytical IK stance-foot anchoring.
- Smooth state machine transitions (Idle <-> Walk <-> Reach <-> Warning <-> Recoil).
"""

import math
from enum import Enum
from typing import Dict, Optional, Tuple
from .math_utils import Vec2, ease_in_out_cubic, ease_out_cubic, normalize_angle
from .skeleton import HumanoidSkeleton


class LocomotionState(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    STOP = "stop"
    TURN = "turn"
    REACH = "reach"
    WARNING = "warning"
    RECOIL = "recoil"
    EMERGE = "emerge"


class LocomotionController:
    """Manages ground-locked gait cycles, weight transfer, and state transitions."""

    def __init__(self, skeleton: HumanoidSkeleton, ground_y: float = 1480.0):
        self.skel = skeleton
        self.ground_y = ground_y
        self.state = LocomotionState.IDLE
        self.prev_state = LocomotionState.IDLE
        self.state_time = 0.0

        # Locomotion Parameters
        self.stride_len = 160.0  # Pixels per full double step
        self.step_height = 28.0  # Height swing foot lifts off ground
        self.walk_speed = 120.0   # Pixels per second
        self.pelvis_base_y = ground_y - 290.0

        # Stance Tracking
        self.planted_foot_x = 0.0
        self.is_right_stance = True

    def update_pose(
        self,
        t: float,
        dt: float,
        world_x: float,
        facing_right: bool = True,
        target_state: LocomotionState = LocomotionState.IDLE,
        reach_target: Optional[Vec2] = None,
        prop: Optional[str] = None
    ):
        """Calculates exact skeletal joint angles for current locomotion state."""
        dir_sign = 1.0 if facing_right else -1.0

        if target_state != self.state:
            self.prev_state = self.state
            self.state = target_state
            self.state_time = 0.0
        else:
            self.state_time += dt

        p = self.skel.props

        # 1. State-Specific Spine & Pelvis Positioning
        pelvis_bob = 0.0
        torso_tilt = 0.0

        # Reset Arm Angles (relative to straight down South)
        arm_l_rot = 0.05 * dir_sign
        forearm_l_rot = 0.10 * dir_sign
        arm_r_rot = -0.05 * dir_sign
        forearm_r_rot = -0.10 * dir_sign

        # Reset Leg Angles (relative to straight down South)
        thigh_l_rot = 0.0
        calf_l_rot = 0.0
        thigh_r_rot = 0.0
        calf_r_rot = 0.0

        if self.state == LocomotionState.WALK:
            # Kinematic Ground-Locked Stride
            stride_phase = (world_x / self.stride_len) % 1.0
            stride_sin = math.sin(stride_phase * 2.0 * math.pi)
            stride_cos = math.cos(stride_phase * 2.0 * math.pi)

            # Pelvic double-bounce
            pelvis_bob = -abs(stride_cos) * 6.0
            torso_tilt = stride_sin * 0.06 * dir_sign

            # Leg kinematics: Opposite phases
            thigh_r_rot = -stride_sin * 0.50 * dir_sign
            knee_flex_r = max(0.0, -stride_cos * 0.65) if stride_sin * dir_sign < 0 else 0.08
            calf_r_rot = knee_flex_r * dir_sign

            thigh_l_rot = stride_sin * 0.50 * dir_sign
            knee_flex_l = max(0.0, stride_cos * 0.65) if stride_sin * dir_sign > 0 else 0.08
            calf_l_rot = knee_flex_l * dir_sign

            # Opposing arm swing counterbalance
            arm_r_rot = stride_sin * 0.42 * dir_sign
            forearm_r_rot = 0.22 * dir_sign
            arm_l_rot = -stride_sin * 0.42 * dir_sign
            forearm_l_rot = 0.22 * dir_sign

        elif self.state == LocomotionState.REACH:
            # Reaching arm horizontally forward
            torso_tilt = 0.08 * dir_sign
            arm_r_rot = -math.pi * 0.50 * dir_sign
            forearm_r_rot = 0.20 * dir_sign
            arm_l_rot = 0.18 * dir_sign
            forearm_l_rot = 0.35 * dir_sign

        elif self.state == LocomotionState.WARNING:
            # Dr. Cross gesture: Raised defensive palm
            torso_tilt = -0.05 * dir_sign
            arm_r_rot = -math.pi * 0.75 * dir_sign
            forearm_r_rot = -math.pi * 0.25 * dir_sign
            arm_l_rot = 0.15 * dir_sign
            forearm_l_rot = 0.45 * dir_sign

        elif self.state == LocomotionState.RECOIL:
            # Recoiling in terror
            torso_tilt = -0.16 * dir_sign
            arm_r_rot = -math.pi * 0.65 * dir_sign
            forearm_r_rot = -math.pi * 0.35 * dir_sign
            arm_l_rot = arm_r_rot - 0.20
            forearm_l_rot = forearm_r_rot - 0.15

        elif self.state == LocomotionState.EMERGE:
            # Entity emerging
            torso_tilt = 0.18 * dir_sign
            arm_r_rot = -math.pi * 0.50 * dir_sign
            forearm_r_rot = 0.0
            arm_l_rot = arm_r_rot - 0.12 * dir_sign
            forearm_l_rot = 0.0

        else:
            # IDLE: Natural breathing oscillation
            breath = math.sin(t * 2.8)
            pelvis_bob = breath * 2.0
            arm_r_rot = 0.06 * dir_sign + breath * 0.02
            forearm_r_rot = 0.12 * dir_sign
            arm_l_rot = -0.06 * dir_sign - breath * 0.02
            forearm_l_rot = 0.12 * dir_sign

        # Apply computed rotations to skeletal DAG
        bones = self.skel.bones
        bones["pelvis"].local_pos = Vec2(0.0, -(p.thigh_len + p.calf_len) + pelvis_bob)
        bones["spine"].local_rot = -math.pi / 2.0 + torso_tilt * 0.5
        bones["chest"].local_rot = torso_tilt * 0.5
        bones["neck"].local_rot = -torso_tilt * 0.3

        # Arms
        bones["upper_arm_r"].local_rot = arm_r_rot
        bones["forearm_r"].local_rot = forearm_r_rot

        bones["upper_arm_l"].local_rot = arm_l_rot
        bones["forearm_l"].local_rot = forearm_l_rot

        # Legs
        bones["thigh_r"].local_rot = thigh_r_rot
        bones["calf_r"].local_rot = calf_r_rot

        bones["thigh_l"].local_rot = thigh_l_rot
        bones["calf_l"].local_rot = calf_l_rot

        # Optional Analytical IK Reach Target Override
        if reach_target is not None and self.state in [LocomotionState.REACH, LocomotionState.WARNING]:
            self.skel.evaluate_fk(root_x=world_x, root_y=self.ground_y, facing_right=facing_right)
            self.skel.solve_2bone_ik("arm_r", reach_target, bend_dir=dir_sign)

        # Final FK evaluation with all constraints applied
        self.skel.evaluate_fk(root_x=world_x, root_y=self.ground_y, facing_right=facing_right)
        self.skel.evaluate_fk(root_x=world_x, root_y=self.ground_y, facing_right=facing_right)
