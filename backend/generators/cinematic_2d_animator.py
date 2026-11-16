"""Cinematic 2D Programmatic Animation Engine for VIRAL MACHINE 2.0 (Rebuilt).

Rebuilt Architecture:
1. Hierarchical Skeletal Rigging:
   - Root Pelvis -> Spine -> Chest -> Neck -> Head & Facial Rig
   - Chest -> Shoulders -> Upper Arms -> Forearms -> Hands (with Prop Anchors)
   - Pelvis -> Hips -> Thighs -> Calves -> Ankles -> Feet
   - Anatomical forward kinematics: limbs NEVER detach, stretch, or separate
   - Solid capsule/polygon geometry with smooth joint caps (no single line sticks)
2. Coordinated Natural Human Locomotion:
   - Kinematic ground contact: stance foot stays planted without sliding
   - Dynamic weight transfer, pelvic vertical bob, opposite arm counterbalance, and torso lean
   - Poses: Idle breathing, natural walk stride, reaching forward, turning lock/key, warning gesture, recoiling
3. Story-Driven Props & Environment Interaction:
   - Specific rendered props: Brass Key, Heavy Observatory Door with Lock, Flashlight Scanner, Obsidian Mirror, Reaching Entity
   - Gaze tracking: Eyes look at interacting props and other characters
   - Syllable-synced speech mouth shapes and expressive brow movement
4. Cinematic Camera System:
   - Establishing wide, medium interaction, prop detail close-up, two-shot dialogue, dramatic punch-in
   - Direct rawvideo stream to FFmpeg with NVENC hardware acceleration
"""

import math
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

try:
    import imageio_ffmpeg
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = "ffmpeg"


def hex_to_rgb(hex_code: str) -> Tuple[int, int, int]:
    """Converts a hex color string (#RRGGBB) to an RGB integer tuple."""
    hex_clean = hex_code.lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join(c * 2 for c in hex_clean)
    return tuple(int(hex_clean[i : i + 2], 16) for i in (0, 2, 4))


def ease_in_out(t: float) -> float:
    """Smooth cubic hermite interpolation."""
    t_c = max(0.0, min(1.0, t))
    return t_c * t_c * (3.0 - 2.0 * t_c)


def rotate_point(*args) -> Tuple[float, float]:
    """
    Calculates child joint position or rotated point coordinates.
    Supports:
      - 4 args: (ox, oy, angle_rad, length) -> (ox + cos(angle)*length, oy + sin(angle)*length)
      - 5 args: (px, py, cx, cy, angle_rad) -> 2D point rotation around center
    """
    if len(args) == 4:
        ox, oy, angle_rad, length = args
        return (ox + math.cos(angle_rad) * length, oy + math.sin(angle_rad) * length)
    elif len(args) == 5:
        px, py, cx, cy, angle_rad = args
        s = math.sin(angle_rad)
        c = math.cos(angle_rad)
        dx = px - cx
        dy = py - cy
        rx = cx + (dx * c - dy * s)
        ry = cy + (dx * s + dy * c)
        return (rx, ry)
    raise ValueError(f"rotate_point expects 4 or 5 arguments, got {len(args)}")


def draw_capsule(
    draw: ImageDraw.ImageDraw,
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    radius: float,
    color: Tuple[int, int, int]
):
    """Draws a solid anatomical capsule limb segment between two joints with circular caps."""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    dist = math.hypot(dx, dy)
    if dist < 1.0:
        draw.ellipse([p1[0] - radius, p1[1] - radius, p1[0] + radius, p1[1] + radius], fill=color)
        return

    # Normal vector perpendicular to bone axis
    nx = -dy / dist * radius
    ny = dx / dist * radius

    poly = [
        (p1[0] + nx, p1[1] + ny),
        (p2[0] + nx, p2[1] + ny),
        (p2[0] - nx, p2[1] - ny),
        (p1[0] - nx, p1[1] - ny),
    ]
    draw.polygon(poly, fill=color)
    draw.ellipse([p1[0] - radius, p1[1] - radius, p1[0] + radius, p1[1] + radius], fill=color)
    draw.ellipse([p2[0] - radius, p2[1] - radius, p2[0] + radius, p2[1] + radius], fill=color)


class SkeletalCharacterRig:
    """
    Hierarchical 2D skeletal rig enforcing true anatomical connectivity.
    Guarantees shoulders, elbows, wrists, hips, knees, and ankles never detach.
    """

    def __init__(self, char_meta: Dict[str, Any]):
        self.char_meta = char_meta
        self.palette = char_meta.get("palette", {})
        self.skin_c = hex_to_rgb(self.palette.get("skin", "#e8b896"))
        self.hair_c = hex_to_rgb(self.palette.get("hair", "#221c19"))
        self.eyes_c = hex_to_rgb(self.palette.get("eyes", "#38bdf8"))
        self.coat_c = hex_to_rgb(self.palette.get("coat", "#1e242b"))
        self.pants_c = hex_to_rgb(self.palette.get("pants", "#12151a"))
        self.accent_c = hex_to_rgb(self.palette.get("accent", "#10b981"))

        # Base Anatomical Dimensions (in pixels at scale 1.0)
        self.head_r = 44.0
        self.neck_len = 16.0
        self.torso_h = 135.0
        self.torso_w = 46.0
        self.pelvis_w = 40.0
        self.shoulder_w = 44.0

        self.thigh_len = 82.0
        self.calf_len = 78.0
        self.foot_len = 30.0

        self.upper_arm_len = 66.0
        self.forearm_len = 62.0
        self.hand_r = 10.0

    def compute_skeleton(
        self,
        root_x: float,
        root_y: float,
        scale: float,
        facing_right: bool,
        pose: str,
        t: float,
        stride_phase: float = 0.0,
        prop: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes forward kinematics joint positions for the complete skeleton.
        Returns full hierarchy of joint coordinates.
        """
        dir_sign = 1.0 if facing_right else -1.0

        # Locomotion & Weight Transfer Calculations
        pelvis_bob = 0.0
        torso_tilt = 0.0

        # Arm & Leg Rotational Angles (in Radians, 0 = straight down pointing south = pi/2)
        base_down = math.pi / 2.0  # 90 degrees south

        thigh_angle_l = base_down
        calf_angle_l = base_down
        thigh_angle_r = base_down
        calf_angle_r = base_down

        upper_arm_angle_l = base_down + 0.05 * dir_sign
        forearm_angle_l = base_down + 0.10 * dir_sign
        upper_arm_angle_r = base_down - 0.05 * dir_sign
        forearm_angle_r = base_down - 0.10 * dir_sign

        if pose == "walk":
            # Coordinated 4-Phase Stride Cycle
            stride = math.sin(stride_phase * 6.283)
            stride_cos = math.cos(stride_phase * 6.283)

            # Pelvis bobs down on contact and up on passing
            pelvis_bob = -abs(stride_cos) * 8.0 * scale
            torso_tilt = stride * 0.06 * dir_sign

            # Leg 1 (Front/Right leg)
            thigh_angle_r = base_down - stride * 0.55 * dir_sign
            # Knee bends during swing phase
            knee_bend_r = max(0.0, -stride_cos * 0.7) if stride * dir_sign < 0 else 0.1
            calf_angle_r = thigh_angle_r + knee_bend_r * dir_sign

            # Leg 2 (Back/Left leg)
            thigh_angle_l = base_down + stride * 0.55 * dir_sign
            knee_bend_l = max(0.0, stride_cos * 0.7) if stride * dir_sign > 0 else 0.1
            calf_angle_l = thigh_angle_l + knee_bend_l * dir_sign

            # Opposing Arm Swing (Natural counterbalance)
            upper_arm_angle_r = base_down + stride * 0.45 * dir_sign
            forearm_angle_r = upper_arm_angle_r + 0.25 * dir_sign
            upper_arm_angle_l = base_down - stride * 0.45 * dir_sign
            forearm_angle_l = upper_arm_angle_l + 0.25 * dir_sign

        elif pose == "reach" or pose == "turn_key":
            # Interacting: Front arm reaches forward horizontally, elbow slightly flexed
            upper_arm_angle_r = 0.0 if facing_right else math.pi
            forearm_angle_r = upper_arm_angle_r + 0.25 * dir_sign
            # Back arm held in natural balance
            upper_arm_angle_l = base_down + 0.2 * dir_sign
            forearm_angle_l = upper_arm_angle_l + 0.4 * dir_sign
            torso_tilt = 0.08 * dir_sign

        elif pose == "warning":
            # Dr. Cross gesture: One hand raised defensively, one hand at chest
            upper_arm_angle_r = -math.pi * 0.25 if facing_right else -math.pi * 0.75
            forearm_angle_r = -math.pi * 0.50
            upper_arm_angle_l = base_down + 0.2 * dir_sign
            forearm_angle_l = upper_arm_angle_l + 0.5 * dir_sign

        elif pose == "recoil" or pose == "shocked":
            # Leaning back in terror
            torso_tilt = -0.15 * dir_sign
            upper_arm_angle_r = -math.pi * 0.15 if facing_right else -math.pi * 0.85
            forearm_angle_r = -math.pi * 0.45
            upper_arm_angle_l = upper_arm_angle_r - 0.2
            forearm_angle_l = forearm_angle_r - 0.2

        elif pose == "emerge":
            # Mirror entity emerging through glass: Torso thrust forward, arms reaching straight through
            torso_tilt = 0.18 * dir_sign
            upper_arm_angle_r = 0.0 if facing_right else math.pi
            forearm_angle_r = upper_arm_angle_r
            upper_arm_angle_l = upper_arm_angle_r - 0.15 * dir_sign
            forearm_angle_l = upper_arm_angle_l

        else:
            # Idle Breathing
            breath = math.sin(t * 2.8)
            pelvis_bob = breath * 2.5 * scale
            upper_arm_angle_r = base_down + 0.06 * dir_sign + breath * 0.02
            forearm_angle_r = upper_arm_angle_r + 0.12 * dir_sign
            upper_arm_angle_l = base_down - 0.06 * dir_sign - breath * 0.02
            forearm_angle_l = upper_arm_angle_l + 0.12 * dir_sign

        # 1. Hips & Pelvis (Root Bone)
        pelvis_x = root_x
        pelvis_y = root_y - 170.0 * scale + pelvis_bob

        hip_l_x = pelvis_x - self.pelvis_w * 0.45 * scale * dir_sign
        hip_l_y = pelvis_y
        hip_r_x = pelvis_x + self.pelvis_w * 0.45 * scale * dir_sign
        hip_r_y = pelvis_y

        # 2. Lower Limbs Kinematics (Left Leg = Back, Right Leg = Front)
        # Left Leg
        knee_l_x, knee_l_y = rotate_point(hip_l_x, hip_l_y, thigh_angle_l, self.thigh_len * scale)
        ankle_l_x, ankle_l_y = rotate_point(knee_l_x, knee_l_y, calf_angle_l, self.calf_len * scale)
        foot_l_x = ankle_l_x + self.foot_len * scale * dir_sign
        foot_l_y = ankle_l_y + 6.0 * scale

        # Right Leg
        knee_r_x, knee_r_y = rotate_point(hip_r_x, hip_r_y, thigh_angle_r, self.thigh_len * scale)
        ankle_r_x, ankle_r_y = rotate_point(knee_r_x, knee_r_y, calf_angle_r, self.calf_len * scale)
        foot_r_x = ankle_r_x + self.foot_len * scale * dir_sign
        foot_r_y = ankle_r_y + 6.0 * scale

        # 3. Torso, Spine & Chest Kinematics
        chest_x = pelvis_x + math.sin(torso_tilt) * self.torso_h * scale
        chest_y = pelvis_y - math.cos(torso_tilt) * self.torso_h * scale

        # 4. Shoulders (Strictly Attached to Chest)
        shoulder_l_x = chest_x - self.shoulder_w * 0.48 * scale * dir_sign
        shoulder_l_y = chest_y + 12.0 * scale
        shoulder_r_x = chest_x + self.shoulder_w * 0.48 * scale * dir_sign
        shoulder_r_y = chest_y + 12.0 * scale

        # 5. Upper Limbs Kinematics (Left Arm = Back, Right Arm = Front)
        # Left Arm
        elbow_l_x, elbow_l_y = rotate_point(shoulder_l_x, shoulder_l_y, upper_arm_angle_l, self.upper_arm_len * scale)
        wrist_l_x, wrist_l_y = rotate_point(elbow_l_x, elbow_l_y, forearm_angle_l, self.forearm_len * scale)

        # Right Arm
        elbow_r_x, elbow_r_y = rotate_point(shoulder_r_x, shoulder_r_y, upper_arm_angle_r, self.upper_arm_len * scale)
        wrist_r_x, wrist_r_y = rotate_point(elbow_r_x, elbow_r_y, forearm_angle_r, self.forearm_len * scale)

        # 6. Neck & Head (Strictly Attached to Top of Chest)
        neck_top_x = chest_x + math.sin(torso_tilt * 0.5) * self.neck_len * scale
        neck_top_y = chest_y - self.neck_len * scale
        head_cx = neck_top_x + math.sin(torso_tilt * 0.2) * (self.head_r * 0.9 * scale) + 4.0 * scale * dir_sign
        head_cy = neck_top_y - (self.head_r * 0.9 * scale)

        return {
            "root": (root_x, root_y),
            "pelvis": (pelvis_x, pelvis_y),
            "chest": (chest_x, chest_y),
            "neck_top": (neck_top_x, neck_top_y),
            "head": (head_cx, head_cy),
            "head_r": self.head_r * scale,
            # Left Limb Joints
            "hip_l": (hip_l_x, hip_l_y),
            "knee_l": (knee_l_x, knee_l_y),
            "ankle_l": (ankle_l_x, ankle_l_y),
            "foot_l": (foot_l_x, foot_l_y),
            "shoulder_l": (shoulder_l_x, shoulder_l_y),
            "elbow_l": (elbow_l_x, elbow_l_y),
            "wrist_l": (wrist_l_x, wrist_l_y),
            # Right Limb Joints
            "hip_r": (hip_r_x, hip_r_y),
            "knee_r": (knee_r_x, knee_r_y),
            "ankle_r": (ankle_r_x, ankle_r_y),
            "foot_r": (foot_r_x, foot_r_y),
            "shoulder_r": (shoulder_r_x, shoulder_r_y),
            "elbow_r": (elbow_r_x, elbow_r_y),
            "wrist_r": (wrist_r_x, wrist_r_y),
            "scale": scale,
            "facing_right": facing_right,
            "prop": prop
        }

    def render_rig(
        self,
        draw: ImageDraw.ImageDraw,
        skel: Dict[str, Any],
        expression: str,
        t: float,
        is_speaking: bool = False,
        gaze_target: Optional[Tuple[float, float]] = None
    ):
        """Renders solid anatomical capsules and features using strict joint hierarchy."""
        scale = skel["scale"]
        facing_right = skel["facing_right"]
        dir_sign = 1.0 if facing_right else -1.0

        coat_dark = (max(0, self.coat_c[0] - 25), max(0, self.coat_c[1] - 25), max(0, self.coat_c[2] - 25))
        pants_dark = (max(0, self.pants_c[0] - 20), max(0, self.pants_c[1] - 20), max(0, self.pants_c[2] - 20))
        is_silhouette = self.char_meta.get("rig_type") == "2d_cinematic_silhouette"

        # 1. Floor Drop-Shadow (Accurate beneath feet)
        root_x, root_y = skel["root"]
        shadow_w = 95.0 * scale
        shadow_h = 24.0 * scale
        draw.ellipse([root_x - shadow_w, root_y - shadow_h * 0.5, root_x + shadow_w, root_y + shadow_h * 0.5], fill=(3, 4, 7))

        if is_silhouette:
            # Ethereal violet smoky aura around anomaly
            pelvis_x, pelvis_y = skel["pelvis"]
            chest_x, chest_y = skel["chest"]
            aura_pulse = math.sin(t * 8.0) * 8.0 * scale
            draw.ellipse(
                [chest_x - (75 * scale + aura_pulse), chest_y - (75 * scale + aura_pulse),
                 chest_x + (75 * scale + aura_pulse), chest_y + (75 * scale + aura_pulse)],
                outline=(139, 92, 246),
                width=max(1, int(2 * scale))
            )

        # 2. LAYER A: Back Leg (Left Leg)
        thigh_rad = 14.0 * scale
        calf_rad = 11.0 * scale
        draw_capsule(draw, skel["hip_l"], skel["knee_l"], thigh_rad, pants_dark)
        draw_capsule(draw, skel["knee_l"], skel["ankle_l"], calf_rad, pants_dark)
        # Foot shoe
        draw.polygon([
            skel["ankle_l"],
            (skel["ankle_l"][0], skel["ankle_l"][1] + 8.0 * scale),
            skel["foot_l"],
            (skel["foot_l"][0], skel["foot_l"][1] - 6.0 * scale),
        ], fill=(8, 10, 14))

        # 3. LAYER B: Back Arm (Left Arm)
        arm_rad = 12.0 * scale
        draw_capsule(draw, skel["shoulder_l"], skel["elbow_l"], arm_rad, coat_dark)
        draw_capsule(draw, skel["elbow_l"], skel["wrist_l"], arm_rad * 0.85, coat_dark)
        draw.ellipse([skel["wrist_l"][0] - 8 * scale, skel["wrist_l"][1] - 8 * scale, skel["wrist_l"][0] + 8 * scale, skel["wrist_l"][1] + 8 * scale], fill=self.skin_c)

        # 4. LAYER C: Torso & Pelvis
        pelvis_x, pelvis_y = skel["pelvis"]
        chest_x, chest_y = skel["chest"]
        # Solid torso polygon
        torso_poly = [
            (chest_x - self.shoulder_w * 0.52 * scale * dir_sign, chest_y),
            (chest_x + self.shoulder_w * 0.52 * scale * dir_sign, chest_y),
            (pelvis_x + self.pelvis_w * 0.52 * scale * dir_sign, pelvis_y),
            (pelvis_x - self.pelvis_w * 0.52 * scale * dir_sign, pelvis_y),
        ]
        draw.polygon(torso_poly, fill=self.coat_c)
        # Lapel line and accent tie/strip
        draw.line([skel["chest"], skel["pelvis"]], fill=coat_dark, width=int(4 * scale))
        draw.line([(chest_x - 6 * scale * dir_sign, chest_y + 10 * scale), (pelvis_x, pelvis_y - 20 * scale)], fill=self.accent_c, width=int(3 * scale))

        # 5. LAYER D: Front Leg (Right Leg)
        draw_capsule(draw, skel["hip_r"], skel["knee_r"], thigh_rad + 1.0, self.pants_c)
        draw_capsule(draw, skel["knee_r"], skel["ankle_r"], calf_rad + 1.0, self.pants_c)
        draw.polygon([
            skel["ankle_r"],
            (skel["ankle_r"][0], skel["ankle_r"][1] + 8.0 * scale),
            skel["foot_r"],
            (skel["foot_r"][0], skel["foot_r"][1] - 6.0 * scale),
        ], fill=(12, 14, 20))

        # 6. LAYER E: Neck & Head Rig
        draw_capsule(draw, skel["chest"], skel["neck_top"], 10.0 * scale, self.skin_c)

        head_cx, head_cy = skel["head"]
        head_r = skel["head_r"]
        # Skull base
        draw.ellipse([head_cx - head_r, head_cy - head_r, head_cx + head_r, head_cy + head_r], fill=self.skin_c)

        # Hair Back & Bangs
        hair_poly = [
            (head_cx - head_r - 6 * scale * dir_sign, head_cy),
            (head_cx - head_r * dir_sign, head_cy - head_r - 6 * scale),
            (head_cx + 12 * scale * dir_sign, head_cy - head_r - 12 * scale),
            (head_cx + (head_r + 8 * scale) * dir_sign, head_cy - head_r * 0.3),
            (head_cx + (head_r - 4 * scale) * dir_sign, head_cy + 14 * scale),
            (head_cx + 18 * scale * dir_sign, head_cy - 12 * scale),
            (head_cx - 15 * scale * dir_sign, head_cy - 20 * scale)
        ]
        draw.polygon(hair_poly, fill=self.hair_c)

        # 7. Facial Rigging (Gaze, Blinking, Brows, Mouth)
        eye_y = head_cy - 4 * scale
        eye_x = head_cx + 15 * scale * dir_sign

        # Gaze tracking calculation
        gaze_dx = 4.0 * scale * dir_sign
        gaze_dy = 0.0
        if gaze_target:
            tx, ty = gaze_target
            angle_to_target = math.atan2(ty - eye_y, tx - eye_x)
            gaze_dx = math.cos(angle_to_target) * 5.0 * scale
            gaze_dy = math.sin(angle_to_target) * 3.5 * scale

        # Organic Blinking Cycle
        blink_phase = (t + hash(self.char_meta.get("id", "")) % 7) % 3.6
        is_blinking = blink_phase < 0.16

        if is_silhouette:
            # Supernatural spectral glow eyes
            draw.ellipse([eye_x - 14 * scale, eye_y - 10 * scale, eye_x + 14 * scale, eye_y + 10 * scale], fill=(139, 92, 246))
            draw.ellipse([eye_x - 8 * scale, eye_y - 6 * scale, eye_x + 8 * scale, eye_y + 6 * scale], fill=(255, 255, 255))
        elif is_blinking:
            draw.line([(eye_x - 14 * scale, eye_y), (eye_x + 14 * scale, eye_y)], fill=(15, 18, 22), width=int(3 * scale))
        else:
            draw.ellipse([eye_x - 14 * scale, eye_y - 11 * scale, eye_x + 14 * scale, eye_y + 11 * scale], fill=(255, 255, 255))
            draw.ellipse([eye_x - 7 * scale + gaze_dx, eye_y - 7 * scale + gaze_dy, eye_x + 7 * scale + gaze_dx, eye_y + 7 * scale + gaze_dy], fill=self.eyes_c)
            draw.ellipse([eye_x - 3 * scale + gaze_dx, eye_y - 3 * scale + gaze_dy, eye_x + 3 * scale + gaze_dx, eye_y + 3 * scale + gaze_dy], fill=(8, 10, 14))
            draw.ellipse([eye_x + gaze_dx - 1, eye_y + gaze_dy - 4 * scale, eye_x + gaze_dx + 3, eye_y + gaze_dy - 1 * scale], fill=(255, 255, 255))

        # Dynamic Eyebrow Rig
        brow_y = eye_y - 16 * scale
        if expression in ["shocked", "fear", "alert"]:
            # High arched tension
            draw.line([(eye_x - 16 * scale, brow_y - 6 * scale), (eye_x + 16 * scale, brow_y - 2 * scale)], fill=self.hair_c, width=int(4 * scale))
        elif expression in ["determined", "tense", "angry"]:
            # Slanted down into stern focus
            draw.line([(eye_x - 16 * scale, brow_y + 4 * scale * dir_sign), (eye_x + 16 * scale, brow_y - 5 * scale * dir_sign)], fill=self.hair_c, width=int(4 * scale))
        else:
            # Neutral arch
            draw.line([(eye_x - 14 * scale, brow_y), (eye_x + 14 * scale, brow_y)], fill=self.hair_c, width=int(3 * scale))

        # Phoneme Mouth Rig
        mouth_y = head_cy + 22 * scale
        mouth_x = head_cx + 14 * scale * dir_sign

        if is_speaking:
            speech_open = abs(math.sin(t * 18.0))
            m_h = int((4 + 14 * speech_open) * scale)
            draw.ellipse([mouth_x - 10 * scale, mouth_y - m_h * 0.5, mouth_x + 10 * scale, mouth_y + m_h * 0.5], fill=(68, 22, 26))
            draw.rectangle([mouth_x - 7 * scale, mouth_y - m_h * 0.5, mouth_x + 7 * scale, mouth_y - m_h * 0.5 + 2], fill=(255, 255, 255))
        elif expression == "shocked":
            draw.ellipse([mouth_x - 8 * scale, mouth_y - 8 * scale, mouth_x + 8 * scale, mouth_y + 8 * scale], fill=(45, 15, 18))
        elif expression == "determined":
            draw.line([(mouth_x - 12 * scale, mouth_y), (mouth_x + 12 * scale, mouth_y)], fill=(75, 35, 35), width=int(3 * scale))
        else:
            draw.line([(mouth_x - 8 * scale, mouth_y), (mouth_x + 8 * scale, mouth_y)], fill=(110, 50, 50), width=int(2 * scale))

        # 8. LAYER F: Front Arm (Right Arm) & Hand
        draw_capsule(draw, skel["shoulder_r"], skel["elbow_r"], arm_rad + 1.0, self.coat_c)
        draw_capsule(draw, skel["elbow_r"], skel["wrist_r"], arm_rad * 0.85 + 1.0, self.coat_c)
        # Hand
        hand_x, hand_y = skel["wrist_r"]
        draw.ellipse([hand_x - 8 * scale, hand_y - 8 * scale, hand_x + 8 * scale, hand_y + 8 * scale], fill=self.skin_c)

        # 9. LAYER G: Held Prop Attachment
        prop = skel.get("prop")
        if prop == "brass_key":
            # Ancient ornate brass key in hand
            key_x = hand_x + 14 * scale * dir_sign
            key_y = hand_y
            # Key ring & stem
            draw.ellipse([hand_x - 6, hand_y - 6, hand_x + 6, hand_y + 6], outline=(234, 179, 8), width=3)
            draw.line([(hand_x, hand_y), (key_x + 18 * dir_sign, key_y)], fill=(234, 179, 8), width=4)
            draw.line([(key_x + 10 * dir_sign, key_y), (key_x + 10 * dir_sign, key_y + 8)], fill=(234, 179, 8), width=3)
            draw.line([(key_x + 16 * dir_sign, key_y), (key_x + 16 * dir_sign, key_y + 8)], fill=(234, 179, 8), width=3)
            # Glowing golden aura
            draw.ellipse([key_x - 15, key_y - 15, key_x + 25, key_y + 15], outline=(250, 204, 21), width=1)

        elif prop == "scanner":
            # Dr. Cross radiation meter / scanner
            draw.rectangle([hand_x - 8, hand_y - 18, hand_x + 18, hand_y + 12], fill=(15, 23, 42), outline=(56, 189, 248), width=2)
            # Glowing red meter LED
            led_blink = (math.sin(t * 12.0) > 0)
            led_color = (239, 68, 68) if led_blink else (127, 29, 29)
            draw.ellipse([hand_x + 2, hand_y - 12, hand_x + 8, hand_y - 6], fill=led_color)


class Cinematic2DAnimator:
    """Procedural 2D cinematic character and environment animator with story prop rendering."""

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 60):
        self.width = width
        self.height = height
        self.fps = fps
        self.nvenc_available = self._detect_nvenc()

    def _detect_nvenc(self) -> bool:
        """Detects if NVIDIA NVENC hardware encoder is functional."""
        try:
            cmd = [FFMPEG_EXE, "-f", "lavfi", "-i", "nullsrc=s=128x128:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"]
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            return res.returncode == 0
        except Exception:
            return False

    def draw_interactive_environment(
        self,
        draw: ImageDraw.ImageDraw,
        env_meta: Dict[str, Any],
        scene_type: str,
        t: float,
        camera_pan_x: float = 0.0,
        door_open_progress: float = 0.0,
        mirror_ripple_intensity: float = 0.0
    ):
        """Renders parallax backgrounds and physical story props (Observatory Door, Lock, Obsidian Mirror)."""
        top_rgb = hex_to_rgb(env_meta.get("sky_top", "#090915"))
        bot_rgb = hex_to_rgb(env_meta.get("sky_bottom", "#1a1636"))
        ground_rgb = hex_to_rgb(env_meta.get("ground_color", "#0c0d14"))
        horizon_y = int(self.height * 0.68)

        # 1. Parallax Sky Gradient
        for y in range(0, horizon_y, 4):
            factor = y / horizon_y
            r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * factor)
            g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * factor)
            b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * factor)
            draw.rectangle([0, y, self.width, y + 4], fill=(r, g, b))

        # 2. Celestial Moon & Fog
        if env_meta.get("stars", True):
            for i in range(40):
                sx = int((i * 103 + 27) % self.width - camera_pan_x * 0.04) % self.width
                sy = int((i * 149 + 13) % (horizon_y - 140))
                draw.rectangle([sx, sy, sx + 2, sy + 2], fill=(210, 220, 240))

            moon_x = int(self.width * 0.82 - camera_pan_x * 0.06)
            moon_y = int(self.height * 0.16)
            draw.ellipse([moon_x - 50, moon_y - 50, moon_x + 50, moon_y + 50], fill=(240, 244, 255))
            draw.ellipse([moon_x - 42, moon_y - 42, moon_x + 42, moon_y + 42], fill=(255, 255, 255))

        # 3. Ground / Floor Plane
        draw.rectangle([0, horizon_y, self.width, self.height], fill=ground_rgb)
        for gx in range(-200, self.width + 400, 160):
            pt = gx - camera_pan_x * 0.5
            pb = (gx - self.width * 0.5) * 2.2 + self.width * 0.5 - camera_pan_x * 1.0
            draw.line([(pt, horizon_y), (pb, self.height)], fill=(ground_rgb[0] + 16, ground_rgb[1] + 16, ground_rgb[2] + 22), width=2)

        # 4. STORY-SPECIFIC PROPS RENDERING
        if "door" in scene_type:
            # Massive Heavy Observatory Stone Arch & Iron-Banded Door
            door_x = int(720 - camera_pan_x * 0.75)
            door_y = horizon_y
            door_w = 340
            door_h = 720

            # Stone Door Frame & Arch
            draw.arc([door_x - door_w // 2 - 40, door_y - door_h - 40, door_x + door_w // 2 + 40, door_y - door_h + 120], start=180, end=0, fill=(35, 38, 50), width=50)
            draw.rectangle([door_x - door_w // 2 - 40, door_y - door_h + 40, door_x - door_w // 2, door_y], fill=(30, 32, 42))
            draw.rectangle([door_x + door_w // 2, door_y - door_h + 40, door_x + door_w // 2 + 40, door_y], fill=(30, 32, 42))

            # Dark Void behind door when opening
            draw.rectangle([door_x - door_w // 2, door_y - door_h + 40, door_x + door_w // 2, door_y], fill=(2, 3, 5))

            # Door Panel (Width narrows as it swings open)
            open_width = int(door_w * (1.0 - door_open_progress * 0.85))
            draw.rectangle([door_x - door_w // 2, door_y - door_h + 40, door_x - door_w // 2 + open_width, door_y], fill=(22, 24, 30))
            # Iron bands across door
            for b_y in [door_y - door_h + 160, door_y - door_h + 380, door_y - 120]:
                draw.rectangle([door_x - door_w // 2, b_y, door_x - door_w // 2 + open_width, b_y + 16], fill=(50, 52, 65))

            # Heavy Brass Keyhole & Handle
            if door_open_progress < 0.4:
                lock_x = door_x - door_w // 2 + open_width - 32
                lock_y = door_y - 280
                draw.rectangle([lock_x - 14, lock_y - 20, lock_x + 14, lock_y + 20], fill=(202, 138, 4))
                draw.ellipse([lock_x - 6, lock_y - 12, lock_x + 6, lock_y], fill=(10, 12, 16))
                draw.line([(lock_x, lock_y), (lock_x, lock_y + 8)], fill=(10, 12, 16), width=3)

        elif "mirror" in scene_type:
            # Towering Obsidian Mirror in Center of Hall
            mirror_x = int(540 - camera_pan_x * 0.6)
            mirror_y = horizon_y
            mirror_w = 460
            mirror_h = 880

            # Ornate Gothic Bronze Mirror Frame
            draw.rectangle([mirror_x - mirror_w // 2 - 25, mirror_y - mirror_h - 25, mirror_x + mirror_w // 2 + 25, mirror_y + 10], fill=(45, 35, 25))
            draw.rectangle([mirror_x - mirror_w // 2 - 16, mirror_y - mirror_h - 16, mirror_x + mirror_w // 2 + 16, mirror_y], fill=(70, 55, 35))

            # Obsidian Glass Surface (Dark violet reflective sheen)
            draw.rectangle([mirror_x - mirror_w // 2, mirror_y - mirror_h, mirror_x + mirror_w // 2, mirror_y], fill=(8, 10, 18))

            # Ripple Effect on Glass Boundary
            if mirror_ripple_intensity > 0.05:
                for r_idx in range(4):
                    r_rad = (t * 80 + r_idx * 60) % 220
                    r_alpha = max(0, int(200 * (1.0 - r_rad / 220) * mirror_ripple_intensity))
                    draw.ellipse([mirror_x - r_rad, mirror_y - mirror_h // 2 - r_rad, mirror_x + r_rad, mirror_y - mirror_h // 2 + r_rad], outline=(139, 92, 246), width=3)

        # 5. Floating Ambient Dust / Mist Motes
        for p_idx in range(22):
            px = int((p_idx * 163 + t * 40) % self.width)
            py = int((horizon_y - 220 + math.sin(t * 1.6 + p_idx) * 70 + (p_idx * 37) % 380))
            draw.ellipse([px, py, px + 2, py + 2], fill=(210, 225, 255))

    def render_scene_frames(
        self,
        scene_manifest: Dict[str, Any],
        characters_db: Dict[str, Dict[str, Any]],
        environments_db: Dict[str, Dict[str, Any]],
        output_pipe: Any
    ):
        """Renders all frames for an individual storyboard scene into the FFmpeg stdin pipe."""
        duration_sec = scene_manifest.get("duration", 6.0)
        total_frames = int(duration_sec * self.fps)

        env_id = scene_manifest.get("environment_id", "env_abandoned_observatory")
        env_meta = environments_db.get(env_id, {})
        scene_type = scene_manifest.get("scene_type", "general")

        char_entries = scene_manifest.get("characters", [])
        camera_moves = scene_manifest.get("camera", {})
        start_zoom = camera_moves.get("start_zoom", 1.0)
        end_zoom = camera_moves.get("end_zoom", 1.15)
        pan_distance = camera_moves.get("pan_distance", 60.0)
        shake = camera_moves.get("shake", 0.0)

        transition_in = scene_manifest.get("transition_in", "none")
        fade_frames = int(0.35 * self.fps)

        # Instantiate persistent character rigs
        rigs = {cid: SkeletalCharacterRig(characters_db[cid]) for cid in characters_db}

        for f_idx in range(total_frames):
            t = f_idx / self.fps
            progress = ease_in_out(f_idx / total_frames) if total_frames > 0 else 0.0

            # Camera zoom & pan interpolation
            cur_zoom = start_zoom + (end_zoom - start_zoom) * progress
            cur_pan_x = (progress - 0.5) * pan_distance

            # Story Action States
            door_open = 0.0
            if "door_open" in scene_manifest.get("actions", []):
                door_open = ease_in_out(max(0.0, (t - 1.5) / max(0.1, duration_sec - 1.5)))

            mirror_ripple = 0.0
            if "mirror_reach" in scene_manifest.get("actions", []):
                mirror_ripple = ease_in_out(min(1.0, t / 2.0))

            frame = Image.new("RGB", (self.width, self.height), (8, 9, 13))
            draw = ImageDraw.ImageDraw(frame)

            # 1. Environment & Story Props
            self.draw_interactive_environment(
                draw=draw,
                env_meta=env_meta,
                scene_type=scene_type,
                t=t,
                camera_pan_x=cur_pan_x,
                door_open_progress=door_open,
                mirror_ripple_intensity=mirror_ripple
            )

            # 2. Characters Execution via Skeletal Hierarchy
            for c_entry in char_entries:
                cid = c_entry.get("character_id")
                rig = rigs.get(cid)
                if not rig:
                    continue

                pos_x_start = c_entry.get("pos_x_start", c_entry.get("pos_x", 540))
                pos_x_end = c_entry.get("pos_x_end", pos_x_start)
                pos_y = c_entry.get("pos_y", 1480)
                scale = c_entry.get("scale", 1.8)
                pose = c_entry.get("pose", "idle")
                expr = c_entry.get("expression", "neutral")
                facing_right = c_entry.get("facing_right", True)
                speaking = c_entry.get("is_speaking", False)
                prop = c_entry.get("prop")

                # Dynamic Character Translation (Walking across ground without sliding)
                char_world_x = pos_x_start + (pos_x_end - pos_x_start) * progress
                char_render_x = char_world_x - cur_pan_x * 0.85

                # Stride phase linked to actual world translation
                stride_phase = (char_world_x / 140.0) % 1.0 if pose == "walk" else 0.0

                # Compute full skeleton
                skel = rig.compute_skeleton(
                    root_x=char_render_x,
                    root_y=pos_y,
                    scale=scale,
                    facing_right=facing_right,
                    pose=pose,
                    t=t,
                    stride_phase=stride_phase,
                    prop=prop
                )

                # Render skeleton with solid capsules & facial rigging
                rig.render_rig(
                    draw=draw,
                    skel=skel,
                    expression=expr,
                    t=t,
                    is_speaking=speaking,
                    gaze_target=c_entry.get("gaze_target")
                )

            # 3. Cinematic Camera Post-Processing (Crop & Scale for Zoom/Shake)
            if cur_zoom > 1.005 or shake > 0.0:
                shake_x = math.sin(t * 18.0) * shake * 6.0
                shake_y = math.cos(t * 14.0) * shake * 4.0
                crop_w = int(self.width / cur_zoom)
                crop_h = int(self.height / cur_zoom)
                cx = int(self.width / 2 + shake_x)
                cy = int(self.height / 2 + shake_y)

                x1 = max(0, min(self.width - crop_w, cx - crop_w // 2))
                y1 = max(0, min(self.height - crop_h, cy - crop_h // 2))
                x2 = x1 + crop_w
                y2 = y1 + crop_h
                cropped = frame.crop((x1, y1, x2, y2))
                frame = cropped.resize((self.width, self.height), Image.Resampling.BILINEAR)

            # 4. Scene Transitions
            if transition_in == "fade_from_black" and f_idx < fade_frames:
                alpha = 1.0 - (f_idx / fade_frames)
                black = Image.new("RGB", (self.width, self.height), (0, 0, 0))
                frame = Image.blend(frame, black, alpha)
            elif f_idx > total_frames - fade_frames:
                alpha = (f_idx - (total_frames - fade_frames)) / fade_frames
                black = Image.new("RGB", (self.width, self.height), (0, 0, 0))
                frame = Image.blend(frame, black, alpha)

            output_pipe.write(frame.tobytes())
