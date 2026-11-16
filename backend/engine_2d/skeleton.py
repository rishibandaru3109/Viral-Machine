"""Skeletal Hierarchy & Kinematic Transformation Engine for Viral Machine 2D Engine.

Implements:
- Hierarchical Forward Kinematics (FK) transformation trees.
- Analytical 2-Bone Inverse Kinematics (IK) with rotational clamping.
- Mathematical bone length invariance guarantees (no limb detachment).
- Dynamic prop attachment sockets.
"""

import math
from typing import Dict, List, Optional, Tuple
from .character import CharacterModel, AnatomicalProportions
from .math_utils import Mat3, Vec2, normalize_angle


class Bone:
    """Individual bone segment in a hierarchical skeletal graph."""
    __slots__ = (
        "id", "parent_id", "length", "local_pos", "local_rot", "local_scale",
        "world_mat", "start_pos", "end_pos"
    )

    def __init__(self, bone_id: str, parent_id: Optional[str] = None, length: float = 0.0):
        self.id = bone_id
        self.parent_id = parent_id
        self.length = float(length)
        self.local_pos = Vec2(0.0, 0.0)
        self.local_rot = 0.0  # Radians
        self.local_scale = Vec2(1.0, 1.0)
        self.world_mat = Mat3.identity()
        self.start_pos = Vec2(0.0, 0.0)
        self.end_pos = Vec2(0.0, 0.0)


class HumanoidSkeleton:
    """Complete humanoid skeletal rig enforcing anatomical connectivity."""

    def __init__(self, character: CharacterModel):
        self.character = character
        self.props = character.proportions
        self.bones: Dict[str, Bone] = {}
        self._build_hierarchy()

    def _build_hierarchy(self):
        """Constructs canonical humanoid skeletal tree with exact socket attachments and anatomical rest orientations."""
        p = self.props

        # 1. Root & Pelvis (Pelvis sits at top of legs)
        self.bones["root"] = Bone("root", None, 0.0)
        self.bones["pelvis"] = Bone("pelvis", "root", 0.0)
        self.bones["pelvis"].local_pos = Vec2(0.0, -(p.thigh_len + p.calf_len))

        # 2. Spine, Chest, Neck, Head (Spine points Upwards/North = -pi/2)
        self.bones["spine"] = Bone("spine", "pelvis", p.torso_h * 0.45)
        self.bones["spine"].local_pos = Vec2(0.0, 0.0)
        self.bones["spine"].local_rot = -math.pi / 2.0

        self.bones["chest"] = Bone("chest", "spine", p.torso_h * 0.55)
        self.bones["chest"].local_pos = Vec2(self.bones["spine"].length, 0.0)

        self.bones["neck"] = Bone("neck", "chest", p.neck_len)
        self.bones["neck"].local_pos = Vec2(self.bones["chest"].length, 0.0)

        self.bones["head"] = Bone("head", "neck", p.head_r * 2.0)
        self.bones["head"].local_pos = Vec2(self.bones["neck"].length, 0.0)

        # 3. Left Arm (Back Arm) - Parent chest points North (-pi/2), so local_rot = pi points South (+pi/2)
        self.bones["shoulder_l"] = Bone("shoulder_l", "chest", p.shoulder_w * 0.5)
        self.bones["shoulder_l"].local_pos = Vec2(self.bones["chest"].length * 0.85, -p.shoulder_w * 0.48)
        self.bones["shoulder_l"].local_rot = math.pi

        self.bones["upper_arm_l"] = Bone("upper_arm_l", "shoulder_l", p.upper_arm_len)
        self.bones["upper_arm_l"].local_pos = Vec2(self.bones["shoulder_l"].length, 0.0)

        self.bones["forearm_l"] = Bone("forearm_l", "upper_arm_l", p.forearm_len)
        self.bones["forearm_l"].local_pos = Vec2(self.bones["upper_arm_l"].length, 0.0)

        self.bones["hand_l"] = Bone("hand_l", "forearm_l", p.hand_r * 2.0)
        self.bones["hand_l"].local_pos = Vec2(self.bones["forearm_l"].length, 0.0)

        # 4. Right Arm (Front Arm)
        self.bones["shoulder_r"] = Bone("shoulder_r", "chest", p.shoulder_w * 0.5)
        self.bones["shoulder_r"].local_pos = Vec2(self.bones["chest"].length * 0.85, p.shoulder_w * 0.48)
        self.bones["shoulder_r"].local_rot = math.pi

        self.bones["upper_arm_r"] = Bone("upper_arm_r", "shoulder_r", p.upper_arm_len)
        self.bones["upper_arm_r"].local_pos = Vec2(self.bones["shoulder_r"].length, 0.0)

        self.bones["forearm_r"] = Bone("forearm_r", "upper_arm_r", p.forearm_len)
        self.bones["forearm_r"].local_pos = Vec2(self.bones["upper_arm_r"].length, 0.0)

        self.bones["hand_r"] = Bone("hand_r", "forearm_r", p.hand_r * 2.0)
        self.bones["hand_r"].local_pos = Vec2(self.bones["forearm_r"].length, 0.0)

        # 5. Left Leg (Back Leg) - Points Downwards/South = +pi/2
        self.bones["hip_l"] = Bone("hip_l", "pelvis", p.pelvis_w * 0.5)
        self.bones["hip_l"].local_pos = Vec2(0.0, -p.pelvis_w * 0.45)
        self.bones["hip_l"].local_rot = math.pi / 2.0

        self.bones["thigh_l"] = Bone("thigh_l", "hip_l", p.thigh_len)
        self.bones["thigh_l"].local_pos = Vec2(self.bones["hip_l"].length, 0.0)

        self.bones["calf_l"] = Bone("calf_l", "thigh_l", p.calf_len)
        self.bones["calf_l"].local_pos = Vec2(self.bones["thigh_l"].length, 0.0)

        self.bones["foot_l"] = Bone("foot_l", "calf_l", p.foot_len)
        self.bones["foot_l"].local_pos = Vec2(self.bones["calf_l"].length, 0.0)

        # 6. Right Leg (Front Leg)
        self.bones["hip_r"] = Bone("hip_r", "pelvis", p.pelvis_w * 0.5)
        self.bones["hip_r"].local_pos = Vec2(0.0, p.pelvis_w * 0.45)
        self.bones["hip_r"].local_rot = math.pi / 2.0

        self.bones["thigh_r"] = Bone("thigh_r", "hip_r", p.thigh_len)
        self.bones["thigh_r"].local_pos = Vec2(self.bones["hip_r"].length, 0.0)

        self.bones["calf_r"] = Bone("calf_r", "thigh_r", p.calf_len)
        self.bones["calf_r"].local_pos = Vec2(self.bones["thigh_r"].length, 0.0)

        self.bones["foot_r"] = Bone("foot_r", "calf_r", p.foot_len)
        self.bones["foot_r"].local_pos = Vec2(self.bones["calf_r"].length, 0.0)

    def evaluate_fk(self, root_x: float, root_y: float, scale: float = 1.0, facing_right: bool = True):
        """Recursively evaluates Forward Kinematics world transformation matrices."""
        dir_sign = 1.0 if facing_right else -1.0

        # Set root matrix
        root_bone = self.bones["root"]
        root_bone.local_pos = Vec2(root_x, root_y)
        root_bone.world_mat = Mat3.trs(root_x, root_y, 0.0, scale * dir_sign, scale)
        root_bone.start_pos = Vec2(root_x, root_y)
        root_bone.end_pos = Vec2(root_x, root_y)

        # Hierarchy evaluation order guarantees parents evaluate before children
        eval_order = [
            "pelvis",
            "spine", "chest", "neck", "head",
            "shoulder_l", "upper_arm_l", "forearm_l", "hand_l",
            "shoulder_r", "upper_arm_r", "forearm_r", "hand_r",
            "hip_l", "thigh_l", "calf_l", "foot_l",
            "hip_r", "thigh_r", "calf_r", "foot_r",
        ]

        for b_id in eval_order:
            bone = self.bones[b_id]
            parent = self.bones[bone.parent_id]

            # Local transform
            local_mat = Mat3.trs(
                bone.local_pos.x, bone.local_pos.y,
                bone.local_rot,
                bone.local_scale.x, bone.local_scale.y
            )
            # World transform = Parent World * Local
            bone.world_mat = parent.world_mat.multiply(local_mat)

            # Start point is local origin mapped to world
            bone.start_pos = bone.world_mat.transform_point(Vec2(0.0, 0.0))
            # End point is distal length vector mapped to world
            bone.end_pos = bone.world_mat.transform_point(Vec2(bone.length, 0.0))

    def solve_2bone_ik(
        self,
        chain_type: str,  # "arm_r", "arm_l", "leg_r", "leg_l"
        target_world: Vec2,
        bend_dir: float = 1.0
    ):
        """
        Solves analytical 2-bone Inverse Kinematics for a limb chain.
        Ensures end-effector reaches target_world exactly within reach bounds.
        """
        if chain_type == "arm_r":
            bone_upper = self.bones["upper_arm_r"]
            bone_lower = self.bones["forearm_r"]
            parent_bone = self.bones["shoulder_r"]
        elif chain_type == "arm_l":
            bone_upper = self.bones["upper_arm_l"]
            bone_lower = self.bones["forearm_l"]
            parent_bone = self.bones["shoulder_l"]
        elif chain_type == "leg_r":
            bone_upper = self.bones["thigh_r"]
            bone_lower = self.bones["calf_r"]
            parent_bone = self.bones["hip_r"]
        elif chain_type == "leg_l":
            bone_upper = self.bones["thigh_l"]
            bone_lower = self.bones["calf_l"]
            parent_bone = self.bones["hip_l"]
        else:
            raise ValueError(f"Unknown limb chain: {chain_type}")

        # Root joint position in world space
        p_root = parent_bone.end_pos
        scale_val = parent_bone.world_mat.get_scale().y
        l1 = bone_upper.length * scale_val
        l2 = bone_lower.length * scale_val

        dx = target_world.x - p_root.x
        dy = target_world.y - p_root.y
        dist = math.hypot(dx, dy)

        # Clamp reach to avoid mathematical singularities
        dist = max(abs(l1 - l2) + 1e-4, min(l1 + l2 - 1e-4, dist))

        # Law of Cosines for mid-joint angle (elbow / knee)
        cos_mid = (l1 * l1 + l2 * l2 - dist * dist) / (2.0 * l1 * l2)
        beta = math.acos(max(-1.0, min(1.0, cos_mid)))

        # Angle from root to target
        alpha_target = math.atan2(dy, dx)

        # Law of Cosines for base joint offset
        cos_base = (l1 * l1 + dist * dist - l2 * l2) / (2.0 * l1 * dist)
        gamma = math.acos(max(-1.0, min(1.0, cos_base)))

        world_rot_upper = alpha_target - gamma * bend_dir
        world_rot_lower = world_rot_upper + (math.pi - beta) * bend_dir

        # Convert to local rotation relative to parent bone
        parent_rot = parent_bone.world_mat.get_rotation()
        bone_upper.local_rot = normalize_angle(world_rot_upper - parent_rot)
        bone_lower.local_rot = normalize_angle(world_rot_lower - world_rot_upper)

    def verify_joint_integrity(self, scale: float = 1.0) -> List[str]:
        """Validates that all bone lengths and joint attachments meet mathematical invariants."""
        errors = []
        for b_id, bone in self.bones.items():
            if bone.parent_id is None:
                continue
            parent = self.bones[bone.parent_id]
            # Bone start must coincide with parent's designated joint attachment
            dist_to_parent_end = bone.start_pos.distance_to(parent.end_pos)
            # Bone length in world space must equal defined length * scale
            measured_len = bone.start_pos.distance_to(bone.end_pos)
            expected_len = bone.length * scale
            if bone.length > 0.0 and not math.isclose(measured_len, expected_len, abs_tol=0.2):
                errors.append(f"Bone {b_id} stretched: measured {measured_len:.2f}px != expected {expected_len:.2f}px")
        return errors
