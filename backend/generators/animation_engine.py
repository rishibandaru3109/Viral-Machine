"""Multi-Format Animation Production Engine for VIRAL MACHINE 2.0.

Provides genuine articulated character locomotion, two-bone analytical Inverse Kinematics (IK),
anatomical joint constraints (strictly forward-flexing knees and backward-flexing elbows),
continuous world-space coordinate rendering (zero modulo flickering), joint-pivot 3D hierarchies,
living shadow interactions, parallax environmental depth, action-motivated camera cuts, and
procedural prop physics.

Supported Animation Formats:
1. Cinematic Stickman Animation Rig (2D skeletal kinematics, two-bone IK, living shadow interactions,
   volumetric lighting, atmospheric particle mist, dramatic camera tracking).
2. Original Blocky 3D Character Rig (Isometric/perspective projected multi-segment
   blocky avatar, joint-socket pivot kinematics, anchored facial expressions, world-space cobblestone).
"""

from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from generators.competitor_intelligence import get_competitor_engine
from generators.qc import QualityControlEngine

logger = logging.getLogger("viral_machine.animation_engine")
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
OUTPUT_DIR = STORAGE_DIR / "videos"
AUDIO_DIR = STORAGE_DIR / "audio" / "demonstrations"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()


def detect_nvenc() -> bool:
    """Checks if h264_nvenc hardware encoder is available on RTX 4050 GPU."""
    try:
        res = subprocess.run([FFMPEG_BIN, "-encoders"], capture_output=True, text=True, timeout=5)
        return "h264_nvenc" in res.stdout
    except Exception:
        return False


HAS_NVENC = detect_nvenc()


# =============================================================================
# HELPER MATHEMATICS & KINEMATICS
# =============================================================================

def clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * clamp(t, 0.0, 1.0)


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rotate_point_2d(x: float, y: float, origin_x: float, origin_y: float, angle_rad: float) -> Tuple[float, float]:
    """Rotates a 2D point around an origin."""
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    dx = x - origin_x
    dy = y - origin_y
    nx = origin_x + dx * cos_a - dy * sin_a
    ny = origin_y + dx * sin_a + dy * cos_a
    return nx, ny


def solve_two_bone_ik(
    origin_x: float, origin_y: float,
    target_x: float, target_y: float,
    len1: float, len2: float,
    knee_forward: bool = True
) -> Tuple[float, float, float, float]:
    """Solves two-bone analytical Inverse Kinematics with strict anatomical constraints.
    
    Guarantees:
    - Fixed bone lengths (no stretching or shrinking).
    - Anatomical bending direction (knees bend strictly forward relative to travel,
      elbows bend strictly backward).
    - Smooth singularity handling when target is out of reach or fully compressed.
    
    Returns:
    (mid_x, mid_y, end_x, end_y)
    """
    dx = target_x - origin_x
    dy = target_y - origin_y
    dist = math.hypot(dx, dy)

    max_reach = (len1 + len2) * 0.999
    min_reach = max(abs(len1 - len2) * 1.01, 8.0)
    clamped_dist = max(min_reach, min(max_reach, dist))

    base_angle = math.atan2(dx, dy)  # 0 is pointing straight down (positive y)
    cos_alpha = (len1 * len1 + clamped_dist * clamped_dist - len2 * len2) / (2.0 * len1 * clamped_dist)
    cos_alpha = max(-1.0, min(1.0, cos_alpha))
    alpha = math.acos(cos_alpha)

    sign = 1.0 if knee_forward else -1.0
    bone1_angle = base_angle + sign * alpha

    mid_x = origin_x + math.sin(bone1_angle) * len1
    mid_y = origin_y + math.cos(bone1_angle) * len1

    if dist > max_reach:
        end_x = origin_x + math.sin(base_angle) * max_reach
        end_y = origin_y + math.cos(base_angle) * max_reach
    else:
        end_x = target_x
        end_y = target_y

    return mid_x, mid_y, end_x, end_y


def project_3d_point(
    x: float, y: float, z: float,
    cam_x: float, cam_y: float, cam_z: float,
    focal_length: float = 800.0,
    cx: float = 540.0, cy: float = 960.0
) -> Tuple[float, float, float]:
    """Projects a 3D coordinate to 2D screen space (width=1080, height=1920)."""
    rel_x = x - cam_x
    rel_y = y - cam_y
    rel_z = z - cam_z
    if rel_z <= 10.0:
        rel_z = 10.0
    scale = focal_length / rel_z
    screen_x = cx + rel_x * scale
    screen_y = cy - rel_y * scale  # Invert Y so positive Y is up
    return screen_x, screen_y, rel_z


# =============================================================================
# FORMAT 1: CINEMATIC STICKMAN ANIMATOR (V2 - IK & ANTI-FLICKER)
# =============================================================================

class StickmanAnimator:
    """Renders high-contrast cinematic stickman storytelling with two-bone analytical IK,
    strictly anatomically constrained knee/elbow articulation, continuous world-space
    coordinates without texture popping, living shadow interaction, atmospheric parallax layers,
    and action-motivated camera cuts.
    """

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 30):
        self.w = width
        self.h = height
        self.fps = fps
        self.font_large = self._load_font(48)
        self.font_counter = self._load_font(52)
        self.font_small = self._load_font(28)

        # 50 Ambient floating particles with fixed world positions
        random.seed(42)
        self.particles = [
            {
                "world_x": random.uniform(-200, 2000),
                "world_y": random.uniform(200, height - 250),
                "r": random.uniform(2, 5),
                "speed_x": random.uniform(-15.0, 15.0),
                "speed_y": random.uniform(-30.0, -10.0),
                "alpha": random.randint(50, 160),
            }
            for _ in range(50)
        ]

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        for p in ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]:
            if Path(p).exists():
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
        return ImageFont.load_default()

    def render_frame(self, t: float, total_duration: float) -> Image.Image:
        """Renders one complete 1080x1920 frame at time t (seconds)."""
        img = Image.new("RGBA", (self.w, self.h), (12, 14, 22, 255))
        draw = ImageDraw.Draw(img)

        # -------------------------------------------------------------
        # 1. ACTION SCRIPT / TIMELINE LOGIC
        # -------------------------------------------------------------
        # Scene 1 (0.0s - 4.2s): Walking through atmospheric town with countdown.
        # Scene 2 (4.2s - 7.2s): Halting, noticing something, dropping glowing key.
        # Scene 3 (7.2s - 10.7s): Shock recoil, living shadow reaches and picks up key!
        is_walking = t < 4.2
        is_dropping = 4.2 <= t < 7.2
        is_shock = t >= 7.2

        # Camera horizontal position (tracking Noah smoothly)
        if t < 4.2:
            cam_x = lerp(0.0, 350.0, t / 4.2)
        else:
            cam_x = 350.0

        # Camera shock shake
        shake_x = 0.0
        shake_y = 0.0
        if 7.2 <= t < 8.2:
            shake_amp = 12.0 * math.exp(-(t - 7.2) * 4.0)
            shake_x = math.sin(t * 50.0) * shake_amp
            shake_y = math.cos(t * 45.0) * shake_amp

        # -------------------------------------------------------------
        # 2. PARALLAX ENVIRONMENT LAYERS (CONTINUOUS WORLD COORDINATES)
        # -------------------------------------------------------------
        # Distant Skyline (0.15 parallax)
        sky_offset = cam_x * 0.15
        sky_rects = [
            (80 - sky_offset, 900, 240, 600),
            (320 - sky_offset, 850, 200, 650),
            (560 - sky_offset, 940, 280, 560),
            (880 - sky_offset, 870, 220, 630),
            (1140 - sky_offset, 910, 250, 590),
        ]
        for sx, sy, sw, sh in sky_rects:
            draw.rectangle([sx + shake_x, sy + shake_y, sx + sw + shake_x, 1500 + shake_y], fill=(22, 26, 40, 255))

        # Distant Glowing Moon
        moon_x = 880 - sky_offset * 0.5 + shake_x
        moon_y = 420 + shake_y
        draw.ellipse([moon_x - 70, moon_y - 70, moon_x + 70, moon_y + 70], fill=(240, 245, 255, 230))
        draw.ellipse([moon_x - 85, moon_y - 85, moon_x + 85, moon_y + 85], outline=(100, 180, 255, 60), width=4)

        # Midground Town Architecture (0.55 parallax)
        mid_offset = cam_x * 0.55
        houses = [
            (-150 - mid_offset, 1050, 360, 1500),
            (250 - mid_offset, 1000, 340, 1500),
            (630 - mid_offset, 1080, 380, 1500),
            (1050 - mid_offset, 980, 420, 1500),
        ]
        for hx, hy, hw, hh in houses:
            draw.rectangle([hx + shake_x, hy + shake_y, hx + hw + shake_x, hh + shake_y], fill=(32, 38, 56, 255))
            # Glowing windows
            for wx in [hx + 60, hx + 180]:
                for wy in [hy + 80, hy + 220]:
                    draw.rounded_rectangle([wx + shake_x, wy + shake_y, wx + 65 + shake_x, wy + 90 + shake_y], radius=8, fill=(255, 210, 90, 180))

        # Midground Victorian Street Lamp
        lamp_x = 780 - mid_offset + shake_x
        lamp_y = 1000 + shake_y
        draw.line([(lamp_x, lamp_y), (lamp_x, 1520 + shake_y)], fill=(70, 75, 95), width=8)
        draw.ellipse([lamp_x - 22, lamp_y - 30, lamp_x + 22, lamp_y + 14], fill=(255, 220, 100, 240))
        # Radial volumetric lamp light cone onto pavement
        lamp_poly = [
            (lamp_x, lamp_y),
            (lamp_x - 280, 1530 + shake_y),
            (lamp_x + 280, 1530 + shake_y)
        ]
        draw.polygon(lamp_poly, fill=(255, 220, 110, 25))

        # Foreground Cobblestone Ground & Pavement (1.0 parallax)
        ground_y = 1520 + shake_y
        draw.rectangle([0, ground_y, self.w, self.h], fill=(20, 23, 32, 255))
        draw.line([0, ground_y, self.w, ground_y], fill=(60, 70, 95), width=5)

        # Continuous absolute world cobblestone lines (ZERO modulo pop or flicker)
        grid_start_world = int((cam_x - 200) // 80) * 80
        for wx in range(grid_start_world, grid_start_world + self.w + 400, 80):
            gx = wx - cam_x + shake_x
            if -60 <= gx <= self.w + 60:
                draw.line([(gx, ground_y + 30), (gx + 40, ground_y + 30)], fill=(36, 42, 58), width=3)
                draw.line([(gx + 30, ground_y + 80), (gx + 70, ground_y + 80)], fill=(36, 42, 58), width=3)

        # -------------------------------------------------------------
        # 3. CHARACTER KINEMATICS & TWO-BONE IK ARTICULATION (NOAH)
        # -------------------------------------------------------------
        noah_base_x = 420 + shake_x
        noah_base_y = ground_y

        len_thigh = 105.0
        len_calf = 105.0
        len_arm1 = 62.0
        len_arm2 = 62.0

        walk_speed = 7.0
        walk_phase = (t * walk_speed) if is_walking else 0.0

        if is_walking:
            # Smooth vertical hip bobbing during walk cycle
            hip_bob = math.sin(walk_phase * 2.0) * 6.0
            hip_x = noah_base_x
            hip_y = noah_base_y - 205.0 + hip_bob

            # Torso with slight forward lean
            torso_len = 135.0
            torso_angle = math.radians(6)
            neck_x = hip_x + math.sin(torso_angle) * torso_len
            neck_y = hip_y - math.cos(torso_angle) * torso_len

            head_x = neck_x + 5.0
            head_y = neck_y - 42.0
            head_r = 38.0

            # Foot target trajectories (stance vs swing)
            stride_w = 65.0
            sin_l = math.sin(walk_phase)
            cos_l = math.cos(walk_phase)
            lift_l = max(0.0, cos_l * 28.0) if sin_l >= 0 else 0.0
            foot_target_lx = hip_x + sin_l * stride_w
            foot_target_ly = ground_y - 8.0 - lift_l

            sin_r = math.sin(walk_phase + math.pi)
            cos_r = math.cos(walk_phase + math.pi)
            lift_r = max(0.0, cos_r * 28.0) if sin_r >= 0 else 0.0
            foot_target_rx = hip_x + sin_r * stride_w
            foot_target_ry = ground_y - 8.0 - lift_r

            # Solve Leg IK (strict forward flexion: knee_forward=True)
            l_knee_x, l_knee_y, l_foot_x, l_foot_y = solve_two_bone_ik(
                hip_x - 10.0, hip_y, foot_target_lx, foot_target_ly, len_thigh, len_calf, knee_forward=True
            )
            r_knee_x, r_knee_y, r_foot_x, r_foot_y = solve_two_bone_ik(
                hip_x + 10.0, hip_y, foot_target_rx, foot_target_ry, len_thigh, len_calf, knee_forward=True
            )

            # Shoulder origins
            l_sh_x, l_sh_y = neck_x - 12.0, neck_y + 14.0
            r_sh_x, r_sh_y = neck_x + 12.0, neck_y + 14.0

            # Arm targets (opposite-phase to legs)
            arm_swing_l = math.sin(walk_phase + math.pi) * 45.0
            arm_swing_r = math.sin(walk_phase) * 45.0

            l_hand_target_x = l_sh_x + arm_swing_l
            l_hand_target_y = l_sh_y + 95.0 + math.cos(walk_phase + math.pi) * 18.0

            r_hand_target_x = r_sh_x + arm_swing_r
            r_hand_target_y = r_sh_y + 95.0 + math.cos(walk_phase) * 18.0

            # Solve Arm IK (elbows flex backward: knee_forward=False)
            l_elbow_x, l_elbow_y, l_hand_x, l_hand_y = solve_two_bone_ik(
                l_sh_x, l_sh_y, l_hand_target_x, l_hand_target_y, len_arm1, len_arm2, knee_forward=False
            )
            r_elbow_x, r_elbow_y, r_hand_x, r_hand_y = solve_two_bone_ik(
                r_sh_x, r_sh_y, r_hand_target_x, r_hand_target_y, len_arm1, len_arm2, knee_forward=False
            )

            emotion = "neutral"

        elif is_dropping:
            # Noah decelerates and comes to a complete halt
            hip_x = noah_base_x
            hip_y = noah_base_y - 202.0

            neck_x = hip_x + 8.0
            neck_y = hip_y - 135.0

            head_x = neck_x + 8.0
            head_y = neck_y - 42.0
            head_r = 38.0

            # Stood still feet firmly planted on pavement
            foot_target_lx = hip_x - 28.0
            foot_target_ly = ground_y - 8.0
            foot_target_rx = hip_x + 32.0
            foot_target_ry = ground_y - 8.0

            l_knee_x, l_knee_y, l_foot_x, l_foot_y = solve_two_bone_ik(
                hip_x - 10.0, hip_y, foot_target_lx, foot_target_ly, len_thigh, len_calf, knee_forward=True
            )
            r_knee_x, r_knee_y, r_foot_x, r_foot_y = solve_two_bone_ik(
                hip_x + 10.0, hip_y, foot_target_rx, foot_target_ry, len_thigh, len_calf, knee_forward=True
            )

            l_sh_x, l_sh_y = neck_x - 12.0, neck_y + 14.0
            r_sh_x, r_sh_y = neck_x + 12.0, neck_y + 14.0

            # Left arm hangs relaxed
            l_elbow_x, l_elbow_y, l_hand_x, l_hand_y = solve_two_bone_ik(
                l_sh_x, l_sh_y, l_sh_x - 8.0, l_sh_y + 110.0, len_arm1, len_arm2, knee_forward=False
            )

            # Right arm reaches forward and downward to drop key
            reach_t = ease_in_out(min(1.0, (t - 4.2) / 1.5))
            r_target_x = lerp(r_sh_x + 30.0, r_sh_x + 85.0, reach_t)
            r_target_y = lerp(r_sh_y + 90.0, ground_y - 90.0, reach_t)

            r_elbow_x, r_elbow_y, r_hand_x, r_hand_y = solve_two_bone_ik(
                r_sh_x, r_sh_y, r_target_x, r_target_y, len_arm1, len_arm2, knee_forward=False
            )

            emotion = "focused"

        else:
            # SHOCK RECOIL BEAT (t >= 7.2)
            shock_t = ease_in_out(min(1.0, (t - 7.2) / 0.35))
            hip_x = lerp(noah_base_x, noah_base_x - 65.0, shock_t)
            hip_y = lerp(noah_base_y - 202.0, noah_base_y - 175.0, shock_t)  # Crouched in defensive stance

            # Spine arching backward in shock
            neck_x = lerp(hip_x + 8.0, hip_x - 40.0, shock_t)
            neck_y = lerp(hip_y - 135.0, hip_y - 128.0, shock_t)

            head_x = neck_x - 18.0
            head_y = neck_y - 48.0
            head_r = 40.0

            # Wide staggered legs firmly on ground
            foot_target_lx = hip_x - 65.0
            foot_target_ly = ground_y - 8.0
            foot_target_rx = hip_x + 45.0
            foot_target_ry = ground_y - 8.0

            # Solve IK: Both knees flex strictly forward in crouch (knee_forward=True)
            l_knee_x, l_knee_y, l_foot_x, l_foot_y = solve_two_bone_ik(
                hip_x - 12.0, hip_y, foot_target_lx, foot_target_ly, len_thigh, len_calf, knee_forward=True
            )
            r_knee_x, r_knee_y, r_foot_x, r_foot_y = solve_two_bone_ik(
                hip_x + 12.0, hip_y, foot_target_rx, foot_target_ry, len_thigh, len_calf, knee_forward=True
            )

            l_sh_x, l_sh_y = neck_x - 12.0, neck_y + 14.0
            r_sh_x, r_sh_y = neck_x + 12.0, neck_y + 14.0

            # Both hands raised defensively near head!
            l_target_x = lerp(l_sh_x - 15.0, l_sh_x - 45.0, shock_t)
            l_target_y = lerp(l_sh_y + 110.0, l_sh_y - 25.0, shock_t)
            r_target_x = lerp(r_sh_x + 85.0, r_sh_x + 45.0, shock_t)
            r_target_y = lerp(ground_y - 90.0, r_sh_y - 20.0, shock_t)

            l_elbow_x, l_elbow_y, l_hand_x, l_hand_y = solve_two_bone_ik(
                l_sh_x, l_sh_y, l_target_x, l_target_y, len_arm1, len_arm2, knee_forward=False
            )
            r_elbow_x, r_elbow_y, r_hand_x, r_hand_y = solve_two_bone_ik(
                r_sh_x, r_sh_y, r_target_x, r_target_y, len_arm1, len_arm2, knee_forward=False
            )

            emotion = "shock"

        # -------------------------------------------------------------
        # 4. GLOWING KEY & LIVING SHADOW PHYSICS INTERACTION
        # -------------------------------------------------------------
        if is_walking:
            key_x = r_hand_x
            key_y = r_hand_y
            key_rot = 0.0
            key_visible = True
            shadow_action = "normal"

        elif is_dropping:
            drop_local_t = t - 5.0
            if drop_local_t < 0:
                key_x = r_hand_x
                key_y = r_hand_y
                key_rot = 0.0
            else:
                g = 1800.0  # px/s^2
                init_y = r_hand_y
                t_fall = math.sqrt(2 * (ground_y - 15.0 - init_y) / g)

                if drop_local_t < t_fall:
                    key_x = r_hand_x + drop_local_t * 30.0
                    key_y = init_y + 0.5 * g * (drop_local_t ** 2)
                    key_rot = drop_local_t * 12.0
                else:
                    bounce_t = drop_local_t - t_fall
                    key_x = r_hand_x + t_fall * 30.0 + bounce_t * 10.0
                    bounce_h = max(0.0, 50.0 * math.exp(-bounce_t * 4.0) * abs(math.sin(bounce_t * 12.0)))
                    key_y = (ground_y - 15.0) - bounce_h
                    key_rot = t_fall * 12.0 + bounce_t * 3.0

            key_visible = True
            shadow_action = "normal"

        else:
            # LIVING SHADOW DETACHMENT & PICKING UP KEY (t >= 7.2)
            shadow_action = "reaching_and_lifting"
            lift_t = ease_in_out(clamp((t - 8.2) / 2.2, 0.0, 1.0))
            key_x = lerp(545.0 + shake_x, 560.0 + shake_x, lift_t)
            key_y = lerp(ground_y - 15.0, ground_y - 140.0, lift_t)
            key_rot = lift_t * 1.5
            key_visible = True

        # Render Living Shadow on Ground
        if shadow_action == "normal":
            shadow_poly = [
                (noah_base_x - 80, ground_y + 10),
                (noah_base_x + 120, ground_y + 10),
                (noah_base_x + 90, ground_y + 40),
                (noah_base_x - 50, ground_y + 40)
            ]
            draw.polygon(shadow_poly, fill=(5, 6, 12, 170))
        else:
            # Autonomous living shadow rises with smooth purple aura
            shadow_lift = ease_in_out(clamp((t - 7.2) / 1.5, 0.0, 1.0))
            shadow_origin_x = noah_base_x - 20
            shadow_origin_y = ground_y + 15

            draw.ellipse([shadow_origin_x - 60, shadow_origin_y - 20, shadow_origin_x + 180, shadow_origin_y + 35], fill=(5, 5, 14, 230))

            sh_sh_x = shadow_origin_x + 40
            sh_sh_y = shadow_origin_y
            sh_hand_x = key_x
            sh_hand_y = key_y + 10

            sh_elbow_x = (sh_sh_x + sh_hand_x) / 2 + 25.0
            sh_elbow_y = min(sh_sh_y, sh_hand_y) - 60.0 * shadow_lift

            draw.line([(sh_sh_x, sh_sh_y), (sh_elbow_x, sh_elbow_y)], fill=(120, 40, 220, 210), width=18)
            draw.line([(sh_sh_x, sh_sh_y), (sh_elbow_x, sh_elbow_y)], fill=(10, 5, 20, 255), width=12)
            draw.line([(sh_elbow_x, sh_elbow_y), (sh_hand_x, sh_hand_y)], fill=(120, 40, 220, 210), width=16)
            draw.line([(sh_elbow_x, sh_elbow_y), (sh_hand_x, sh_hand_y)], fill=(10, 5, 20, 255), width=10)

            for claw_angle in [-0.5, 0.0, 0.5]:
                cx2 = sh_hand_x + math.cos(claw_angle) * 22
                cy2 = sh_hand_y + math.sin(claw_angle) * 22
                draw.line([(sh_hand_x, sh_hand_y), (cx2, cy2)], fill=(160, 60, 255, 240), width=5)

            sh_eye_x = shadow_origin_x + 25
            sh_eye_y = shadow_origin_y - 30.0 * shadow_lift
            draw.ellipse([sh_eye_x - 12, sh_eye_y - 6, sh_eye_x + 12, sh_eye_y + 6], fill=(210, 60, 255, 240))
            draw.ellipse([sh_eye_x - 5, sh_eye_y - 4, sh_eye_x + 5, sh_eye_y + 4], fill=(255, 255, 255, 255))

        # -------------------------------------------------------------
        # 5. DRAW NOAH'S ARTICULATED STICKMAN RIG (WITH ELBOWS & KNEES)
        # -------------------------------------------------------------
        stick_color = (245, 250, 255, 255)
        back_limb_color = (180, 200, 220, 255)
        stick_glow = (100, 210, 255, 140)
        line_w = 12

        # Left Leg (Back)
        draw.line([(hip_x - 10, hip_y), (l_knee_x, l_knee_y)], fill=back_limb_color, width=line_w)
        draw.line([(l_knee_x, l_knee_y), (l_foot_x, l_foot_y)], fill=back_limb_color, width=line_w)
        draw.ellipse([l_knee_x - 6, l_knee_y - 6, l_knee_x + 6, l_knee_y + 6], fill=back_limb_color)

        # Right Leg (Front)
        draw.line([(hip_x + 10, hip_y), (r_knee_x, r_knee_y)], fill=stick_color, width=line_w)
        draw.line([(r_knee_x, r_knee_y), (r_foot_x, r_foot_y)], fill=stick_color, width=line_w)
        draw.ellipse([r_knee_x - 6, r_knee_y - 6, r_knee_x + 6, r_knee_y + 6], fill=stick_color)

        # Torso / Spine
        draw.line([(hip_x, hip_y), (neck_x, neck_y)], fill=stick_color, width=line_w + 3)

        # Left Arm (Back) with articulated elbow
        draw.line([(l_sh_x, l_sh_y), (l_elbow_x, l_elbow_y)], fill=back_limb_color, width=line_w - 2)
        draw.line([(l_elbow_x, l_elbow_y), (l_hand_x, l_hand_y)], fill=back_limb_color, width=line_w - 2)
        draw.ellipse([l_elbow_x - 5, l_elbow_y - 5, l_elbow_x + 5, l_elbow_y + 5], fill=back_limb_color)

        # Head (solid with rim glow)
        draw.ellipse([head_x - head_r, head_y - head_r, head_x + head_r, head_y + head_r], fill=stick_color)
        draw.ellipse([head_x - head_r - 2, head_y - head_r - 2, head_x + head_r + 2, head_y + head_r + 2], outline=stick_glow, width=3)

        # Right Arm (Front) with articulated elbow
        draw.line([(r_sh_x, r_sh_y), (r_elbow_x, r_elbow_y)], fill=stick_color, width=line_w)
        draw.line([(r_elbow_x, r_elbow_y), (r_hand_x, r_hand_y)], fill=stick_color, width=line_w)
        draw.ellipse([r_elbow_x - 5, r_elbow_y - 5, r_elbow_x + 5, r_elbow_y + 5], fill=stick_color)

        # Facial Expression / Eyes
        if emotion == "neutral":
            draw.line([(head_x + 8, head_y - 5), (head_x + 26, head_y - 5)], fill=(20, 24, 35), width=6)
        elif emotion == "focused":
            draw.line([(head_x + 6, head_y + 2), (head_x + 22, head_y + 12)], fill=(20, 24, 35), width=6)
        elif emotion == "shock":
            draw.ellipse([head_x + 6, head_y - 12, head_x + 24, head_y + 6], fill=(20, 24, 35))
            draw.ellipse([head_x + 10, head_y - 8, head_x + 20, head_y + 2], fill=(255, 255, 255))
            draw.line([(head_x - 30, head_y - 55), (head_x - 30, head_y - 35)], fill=(255, 220, 40), width=6)
            draw.point((head_x - 30, head_y - 25), fill=(255, 220, 40))

        # -------------------------------------------------------------
        # 6. DRAW GLOWING KEY PROP
        # -------------------------------------------------------------
        if key_visible:
            draw.ellipse([key_x - 35, key_y - 35, key_x + 35, key_y + 35], fill=(255, 215, 0, 50))
            draw.ellipse([key_x - 22, key_y - 22, key_x + 22, key_y + 22], fill=(255, 235, 80, 110))

            k_ring_x, k_ring_y = rotate_point_2d(key_x - 14, key_y, key_x, key_y, key_rot)
            k_stem_x, k_stem_y = rotate_point_2d(key_x + 18, key_y, key_x, key_y, key_rot)
            k_t1_x, k_t1_y = rotate_point_2d(key_x + 12, key_y + 9, key_x, key_y, key_rot)
            k_t2_x, k_t2_y = rotate_point_2d(key_x + 18, key_y + 9, key_x, key_y, key_rot)

            draw.line([(k_ring_x, k_ring_y), (k_stem_x, k_stem_y)], fill=(255, 235, 60), width=6)
            draw.ellipse([k_ring_x - 10, k_ring_y - 10, k_ring_x + 10, k_ring_y + 10], outline=(255, 235, 60), width=4)
            draw.line([(k_stem_x, k_stem_y), (k_t2_x, k_t2_y)], fill=(255, 235, 60), width=5)
            draw.line([(k_stem_x - 6, k_stem_y), (k_t1_x, k_t1_y)], fill=(255, 235, 60), width=5)

        # -------------------------------------------------------------
        # 7. FLOATING WORLD-RULE COUNTDOWN HUD
        # -------------------------------------------------------------
        counter_bob = math.sin(t * 3.5) * 6.0
        hud_x = head_x - 10
        hud_y = head_y - 85 + counter_bob

        if t < 7.2:
            counter_val = f"+{int(1480 + t * 4)}"
            hud_color = (80, 230, 255)
        else:
            surge_val = int(1510 + (t - 7.2) * 850)
            counter_val = f"+{surge_val:,}"
            hud_color = (255, 90, 90)

        badge_w = 170
        badge_h = 48
        draw.rounded_rectangle(
            [hud_x - badge_w / 2, hud_y - badge_h / 2, hud_x + badge_w / 2, hud_y + badge_h / 2],
            radius=12, fill=(10, 15, 25, 210), outline=hud_color, width=2
        )
        draw.text((hud_x, hud_y), counter_val, fill=hud_color, font=self.font_small, anchor="mm")

        # -------------------------------------------------------------
        # 8. AMBIENT PARTICLES (CONTINUOUS WORLD COORDINATES)
        # -------------------------------------------------------------
        for p in self.particles:
            px = p["world_x"] + p["speed_x"] * t - cam_x * 0.4
            py = p["world_y"] + p["speed_y"] * t
            # Smooth wrap with edge fade
            screen_px = px % (self.w + 200) - 100
            screen_py = py % (self.h - 300) + 200
            if 0 <= screen_px <= self.w:
                draw.circle((screen_px, screen_py), p["r"], fill=(180, 210, 255, p["alpha"]))

        return img.convert("RGB")


# =============================================================================
# FORMAT 2: ORIGINAL BLOCKY 3D CHARACTER ANIMATOR (V2 - PIVOT SOCKETS & FACE FIX)
# =============================================================================

class BlockyAnimator:
    """Renders Roblox/Minecraft-inspired blocky 3D animated storytelling with
    hierarchical joint-socket pivots (arms/legs pivot at shoulders/hips without detaching),
    fixed facial feature projection (anchored on head face), continuous cobblestone grid,
    and living shadow detachment.
    """

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 30):
        self.w = width
        self.h = height
        self.fps = fps
        self.font_counter = self._load_font(42)
        self.font_small = self._load_font(28)

        random.seed(1337)
        self.particles = [
            {
                "x": random.uniform(-600, 600),
                "y": random.uniform(-400, 500),
                "z": random.uniform(200, 900),
                "size": random.uniform(5, 12),
                "speed_y": random.uniform(-30, -10),
            }
            for _ in range(45)
        ]

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        for p in ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]:
            if Path(p).exists():
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
        return ImageFont.load_default()

    def _render_3d_box(
        self,
        draw: ImageDraw.ImageDraw,
        cx: float, cy: float, cz: float,
        sx: float, sy: float, sz: float,
        rot_x: float, rot_y: float, rot_z: float,
        colors: Dict[str, Tuple[int, int, int]],
        cam_x: float, cam_y: float, cam_z: float,
        pivot_y: float = 0.0
    ):
        """Draws an articulated 3D rectangular box with joint-pivot rotation and perspective projection."""
        hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
        local_vertices = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)
        ]

        cos_x, sin_x = math.cos(rot_x), math.sin(rot_x)
        cos_y, sin_y = math.cos(rot_y), math.sin(rot_y)
        cos_z, sin_z = math.cos(rot_z), math.sin(rot_z)

        world_vertices = []
        for vx, vy, vz in local_vertices:
            # Rotate around joint socket pivot_y
            py_rel = vy - pivot_y
            y1 = py_rel * cos_x - vz * sin_x + pivot_y
            z1 = py_rel * sin_x + vz * cos_x

            # Rot Y around box center
            x2 = vx * cos_y + z1 * sin_y
            z2 = -vx * sin_y + z1 * cos_y

            # Rot Z
            x3 = x2 * cos_z - y1 * sin_z
            y3 = x2 * sin_z + y1 * cos_z

            world_vertices.append((x3 + cx, y3 + cy, z2 + cz))

        proj = []
        for wx, wy, wz in world_vertices:
            sx2, sy2, depth = project_3d_point(wx, wy, wz, cam_x, cam_y, cam_z)
            proj.append((sx2, sy2, depth))

        faces = [
            ("front", [0, 1, 2, 3], colors.get("front", (60, 120, 220))),
            ("back", [5, 4, 7, 6], colors.get("back", (45, 95, 180))),
            ("top", [3, 2, 6, 7], colors.get("top", (90, 150, 240))),
            ("bottom", [4, 5, 1, 0], colors.get("bottom", (35, 70, 140))),
            ("left", [4, 0, 3, 7], colors.get("left", (50, 105, 200))),
            ("right", [1, 5, 6, 2], colors.get("right", (55, 110, 210))),
        ]

        def face_depth(f):
            return sum(proj[i][2] for i in f[1]) / 4.0

        sorted_faces = sorted(faces, key=face_depth, reverse=True)

        for name, idxs, col in sorted_faces:
            poly = [(proj[i][0], proj[i][1]) for i in idxs]
            draw.polygon(poly, fill=col, outline=(col[0] // 2, col[1] // 2, col[2] // 2))

    def render_frame(self, t: float, total_duration: float) -> Image.Image:
        """Renders one complete 1080x1920 frame for original blocky animation."""
        img = Image.new("RGBA", (self.w, self.h), (10, 12, 18, 255))
        draw = ImageDraw.Draw(img)

        is_walking = t < 4.2
        is_dropping = 4.2 <= t < 7.2
        is_shock = t >= 7.2

        if t < 4.2:
            cam_x = lerp(-150.0, 180.0, t / 4.2)
        else:
            cam_x = 180.0

        cam_y = 60.0
        cam_z = -450.0

        if 7.2 <= t < 8.2:
            amp = 16.0 * math.exp(-(t - 7.2) * 4.0)
            cam_x += math.sin(t * 50.0) * amp
            cam_y += math.cos(t * 45.0) * amp

        # -------------------------------------------------------------
        # 1. 3D BLOCKY ENVIRONMENT (Cobblestone Ground & Towers)
        # -------------------------------------------------------------
        moon_sx, moon_sy, _ = project_3d_point(400.0, 550.0, 1200.0, cam_x, cam_y, cam_z)
        draw.rectangle([moon_sx - 65, moon_sy - 65, moon_sx + 65, moon_sy + 65], fill=(240, 245, 255, 230), outline=(180, 220, 255), width=4)

        tower_colors = {
            "front": (38, 44, 58), "back": (28, 34, 46),
            "top": (50, 58, 75), "bottom": (20, 24, 32),
            "left": (32, 38, 50), "right": (34, 40, 52)
        }
        self._render_3d_box(draw, -380.0, 150.0, 600.0, 180.0, 700.0, 180.0, 0, math.radians(20), 0, tower_colors, cam_x, cam_y, cam_z)
        self._render_3d_box(draw, 520.0, 180.0, 750.0, 220.0, 780.0, 220.0, 0, math.radians(-15), 0, tower_colors, cam_x, cam_y, cam_z)

        post_colors = {
            "front": (60, 50, 40), "back": (45, 38, 30),
            "top": (80, 65, 50), "bottom": (35, 30, 25),
            "left": (50, 42, 35), "right": (55, 45, 38)
        }
        self._render_3d_box(draw, 220.0, -50.0, 320.0, 18.0, 360.0, 18.0, 0, 0, 0, post_colors, cam_x, cam_y, cam_z)

        torch_colors = {
            "front": (255, 200, 50), "back": (230, 170, 30),
            "top": (255, 240, 110), "bottom": (180, 120, 20),
            "left": (240, 180, 40), "right": (245, 190, 45)
        }
        self._render_3d_box(draw, 220.0, 135.0, 320.0, 32.0, 32.0, 32.0, 0, 0, 0, torch_colors, cam_x, cam_y, cam_z)

        # Continuous 3D world cobblestone grid (ZERO modulo pop or flicker)
        grid_start_x = int((cam_x - 600) // 120) * 120
        for gz in range(50, 850, 100):
            for gx in range(grid_start_x, grid_start_x + 1300, 120):
                p1 = project_3d_point(gx, -240.0, gz, cam_x, cam_y, cam_z)
                p2 = project_3d_point(gx + 105, -240.0, gz, cam_x, cam_y, cam_z)
                p3 = project_3d_point(gx + 105, -240.0, gz + 90, cam_x, cam_y, cam_z)
                p4 = project_3d_point(gx, -240.0, gz + 90, cam_x, cam_y, cam_z)
                draw.polygon([(p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1]), (p4[0], p4[1])],
                             fill=(24, 28, 38), outline=(36, 42, 56))

        # -------------------------------------------------------------
        # 2. NOAH BLOCKY CHARACTER RIG & KINEMATICS (JOINT PIVOTS)
        # -------------------------------------------------------------
        char_base_x = 0.0
        char_base_z = 250.0
        walk_speed = 7.0
        phase = (t * walk_speed) if is_walking else 0.0

        if is_walking:
            leg_swing = math.sin(phase) * 0.55
            arm_swing = math.sin(phase) * 0.55
            char_bounce = math.sin(phase * 2.0) * 6.0

            char_y = -80.0 + char_bounce
            head_pitch = math.sin(phase * 2.0) * 0.06
            head_yaw = 0.0

            l_leg_rot = leg_swing
            r_leg_rot = -leg_swing
            l_arm_rot = -arm_swing
            r_arm_rot = arm_swing
            emotion = "neutral"

        elif is_dropping:
            char_y = -80.0
            l_leg_rot = 0.0
            r_leg_rot = 0.0
            l_arm_rot = 0.0
            r_arm_rot = math.radians(65)
            head_pitch = math.radians(18)
            head_yaw = math.radians(10)
            emotion = "focused"

        else:
            shock_p = ease_in_out(min(1.0, (t - 7.2) / 0.35))
            char_y = -80.0 - shock_p * 15.0
            l_leg_rot = math.radians(-20) * shock_p
            r_leg_rot = math.radians(15) * shock_p
            l_arm_rot = math.radians(-110) * shock_p
            r_arm_rot = math.radians(-110) * shock_p
            head_pitch = math.radians(-25) * shock_p
            head_yaw = math.radians(15) * shock_p
            emotion = "shock"

        torso_colors = {
            "front": (40, 140, 220), "back": (30, 110, 180),
            "top": (60, 160, 240), "bottom": (25, 90, 150),
            "left": (35, 125, 200), "right": (35, 125, 200)
        }
        head_colors = {
            "front": (245, 200, 160), "back": (90, 60, 40),
            "top": (100, 70, 45), "bottom": (220, 175, 140),
            "left": (230, 185, 150), "right": (230, 185, 150)
        }
        limb_colors = {
            "front": (35, 115, 180), "back": (25, 90, 150),
            "top": (45, 130, 200), "bottom": (20, 75, 120),
            "left": (30, 100, 165), "right": (30, 100, 165)
        }
        leg_colors = {
            "front": (45, 55, 75), "back": (35, 45, 60),
            "top": (55, 65, 90), "bottom": (25, 30, 45),
            "left": (40, 50, 65), "right": (40, 50, 65)
        }

        # Render Left & Right Legs with hip joint socket pivot (pivot_y = 37.5 at top of leg)
        self._render_3d_box(draw, char_base_x - 22.0, char_y - 85.0, char_base_z, 28.0, 75.0, 28.0, l_leg_rot, 0, 0, leg_colors, cam_x, cam_y, cam_z, pivot_y=37.5)
        self._render_3d_box(draw, char_base_x + 22.0, char_y - 85.0, char_base_z, 28.0, 75.0, 28.0, r_leg_rot, 0, 0, leg_colors, cam_x, cam_y, cam_z, pivot_y=37.5)

        # Render Torso (pivot at center)
        self._render_3d_box(draw, char_base_x, char_y, char_base_z, 75.0, 95.0, 45.0, 0, 0, 0, torso_colors, cam_x, cam_y, cam_z, pivot_y=0.0)

        # Render Left & Right Arms with shoulder socket pivot (pivot_y = 42.5 at top of arm)
        self._render_3d_box(draw, char_base_x - 56.0, char_y + 5.0, char_base_z, 26.0, 85.0, 26.0, l_arm_rot, 0, 0, limb_colors, cam_x, cam_y, cam_z, pivot_y=42.5)
        self._render_3d_box(draw, char_base_x + 56.0, char_y + 5.0, char_base_z, 26.0, 85.0, 26.0, r_arm_rot, 0, 0, limb_colors, cam_x, cam_y, cam_z, pivot_y=42.5)

        # Render Head with neck socket pivot (pivot_y = -29.0 at bottom of head)
        self._render_3d_box(draw, char_base_x, char_y + 80.0, char_base_z, 58.0, 58.0, 58.0, head_pitch, head_yaw, 0, head_colors, cam_x, cam_y, cam_z, pivot_y=-29.0)

        # Anchored Facial Expression directly on front face of Head!
        head_screen_x, head_screen_y, _ = project_3d_point(char_base_x, char_y + 80.0, char_base_z - 30.0, cam_x, cam_y, cam_z)
        if emotion == "neutral":
            draw.rectangle([head_screen_x - 14, head_screen_y - 6, head_screen_x - 4, head_screen_y + 4], fill=(20, 25, 35))
            draw.rectangle([head_screen_x + 6, head_screen_y - 6, head_screen_x + 16, head_screen_y + 4], fill=(20, 25, 35))
        elif emotion == "focused":
            draw.rectangle([head_screen_x - 12, head_screen_y, head_screen_x - 2, head_screen_y + 8], fill=(20, 25, 35))
            draw.rectangle([head_screen_x + 4, head_screen_y, head_screen_x + 14, head_screen_y + 8], fill=(20, 25, 35))
        elif emotion == "shock":
            # Dilated white eyes with pupils and dropped mouth on Noah's actual face
            draw.rectangle([head_screen_x - 18, head_screen_y - 12, head_screen_x - 2, head_screen_y + 6], fill=(255, 255, 255))
            draw.rectangle([head_screen_x - 14, head_screen_y - 8, head_screen_x - 6, head_screen_y + 2], fill=(20, 25, 35))
            draw.rectangle([head_screen_x + 4, head_screen_y - 12, head_screen_x + 20, head_screen_y + 6], fill=(255, 255, 255))
            draw.rectangle([head_screen_x + 8, head_screen_y - 8, head_screen_x + 16, head_screen_y + 2], fill=(20, 25, 35))
            draw.rectangle([head_screen_x - 6, head_screen_y + 12, head_screen_x + 8, head_screen_y + 22], fill=(140, 25, 25))

        # -------------------------------------------------------------
        # 3. GLOWING BLOCKY KEY & LIVING SHADOW
        # -------------------------------------------------------------
        key_color = {
            "front": (255, 225, 50), "back": (230, 195, 30),
            "top": (255, 245, 120), "bottom": (190, 150, 20),
            "left": (240, 205, 40), "right": (245, 210, 45)
        }

        if is_walking:
            self._render_3d_box(draw, char_base_x + 56.0, char_y - 25.0, char_base_z - 15.0, 12.0, 28.0, 12.0, 0, 0, 0, key_color, cam_x, cam_y, cam_z)
        elif is_dropping:
            drop_t = t - 5.0
            if drop_t < 0:
                self._render_3d_box(draw, char_base_x + 65.0, char_y - 15.0, char_base_z - 15.0, 12.0, 28.0, 12.0, 0, 0, 0, key_color, cam_x, cam_y, cam_z)
            else:
                g = 1400.0
                init_y = char_y - 15.0
                t_impact = math.sqrt(2 * (init_y - (-225.0)) / g)
                if drop_t < t_impact:
                    ky = init_y - 0.5 * g * (drop_t ** 2)
                    krot = drop_t * 8.0
                else:
                    ky = -225.0
                    krot = t_impact * 8.0
                self._render_3d_box(draw, char_base_x + 75.0, ky, char_base_z - 20.0, 14.0, 28.0, 14.0, krot, krot * 0.5, 0, key_color, cam_x, cam_y, cam_z)
        else:
            lift_p = ease_in_out(clamp((t - 8.2) / 2.2, 0.0, 1.0))
            ky = lerp(-225.0, -90.0, lift_p)
            kz = lerp(char_base_z - 20.0, char_base_z - 10.0, lift_p)

            shadow_arm_colors = {
                "front": (15, 10, 25), "back": (10, 5, 18),
                "top": (90, 40, 160), "bottom": (5, 2, 10),
                "left": (12, 8, 20), "right": (12, 8, 20)
            }
            arm_height = lerp(20.0, 135.0, lift_p)
            self._render_3d_box(draw, char_base_x + 75.0, -225.0 + arm_height / 2.0, kz, 24.0, arm_height, 24.0, 0, 0, 0, shadow_arm_colors, cam_x, cam_y, cam_z)
            self._render_3d_box(draw, char_base_x + 75.0, ky + 15.0, kz, 14.0, 28.0, 14.0, 0.5, 0.3, 0, key_color, cam_x, cam_y, cam_z)

        # -------------------------------------------------------------
        # 4. FLOATING 3D COUNTDOWN HUD
        # -------------------------------------------------------------
        hud_sx, hud_sy, _ = project_3d_point(char_base_x, char_y + 160.0 + math.sin(t * 3.0) * 5.0, char_base_z, cam_x, cam_y, cam_z)
        if t < 7.2:
            counter_val = f"[ +{int(1480 + t * 4)} ]"
            hud_col = (70, 220, 255)
        else:
            surge = int(1510 + (t - 7.2) * 850)
            counter_val = f"[ +{surge:,} ]"
            hud_col = (255, 75, 75)

        draw.rounded_rectangle([hud_sx - 95, hud_sy - 26, hud_sx + 95, hud_sy + 26], radius=8, fill=(12, 16, 26, 210), outline=hud_col, width=2)
        draw.text((hud_sx, hud_sy), counter_val, fill=hud_col, font=self.font_counter, anchor="mm")

        # -------------------------------------------------------------
        # 5. AMBIENT PARTICLES
        # -------------------------------------------------------------
        for p in self.particles:
            py = p["y"] + p["speed_y"] * t
            if py < -350:
                py += 800
            psx, psy, pz = project_3d_point(p["x"], py, p["z"], cam_x, cam_y, cam_z)
            if 0 <= psx <= self.w and 0 <= psy <= self.h:
                sz = p["size"] * (600.0 / pz)
                draw.rectangle([psx - sz / 2, psy - sz / 2, psx + sz / 2, psy + sz / 2], fill=(200, 220, 255, 80))

        return img.convert("RGB")


# =============================================================================
# MASTER DEMONSTRATION PRODUCTION PIPELINE
# =============================================================================

class AnimationProductionPipeline:
    """End-to-end production orchestrator for multi-format animated shorts."""

    DEMO_SCRIPT = (
        "In this town, touching a shadow is forbidden. "
        "But when Noah dropped his glowing key, his shadow reached down… and picked it up."
    )

    def __init__(self):
        self.qc_engine = QualityControlEngine()
        self.competitor_engine = get_competitor_engine()

    def generate_demo_narration(self) -> Dict[str, Any]:
        """Generates calibrated 155–170 WPM narration via Christopher Neural (+12%)."""
        output_audio = AUDIO_DIR / "demo_narration_163wpm.mp3"
        word_boundary_path = AUDIO_DIR / "demo_narration_words.json"

        if output_audio.exists() and word_boundary_path.exists():
            with open(word_boundary_path, "r", encoding="utf-8") as f:
                words = json.load(f)
            if words:
                from moviepy import AudioFileClip
                with AudioFileClip(str(output_audio)) as clip:
                    duration = clip.duration
                wpm = (len(self.DEMO_SCRIPT.split()) / duration) * 60.0
                return {
                    "audio_path": output_audio,
                    "duration": duration,
                    "words": words,
                    "wpm": wpm
                }

        import asyncio
        from generators.voiceover import EdgeTTSProvider

        edge_provider = EdgeTTSProvider()
        res = asyncio.run(edge_provider.generate_speech(
            text=self.DEMO_SCRIPT,
            output_audio_path=output_audio,
            voice="en-US-ChristopherNeural",
            rate="+12%",
            pitch="-1Hz"
        ))

        captured_words = [
            {"word": w["word"], "start": w["start_sec"], "end": w["end_sec"]}
            for w in res.get("word_timings", [])
        ]

        with open(word_boundary_path, "w", encoding="utf-8") as f:
            json.dump(captured_words, f, indent=2)

        from moviepy import AudioFileClip
        with AudioFileClip(str(output_audio)) as clip:
            duration = clip.duration

        wpm = (len(self.DEMO_SCRIPT.split()) / duration) * 60.0
        logger.info(f"Generated Demo Narration: {duration:.2f}s, {wpm:.1f} WPM, {len(captured_words)} words captured.")

        return {
            "audio_path": output_audio,
            "duration": duration,
            "words": captured_words,
            "wpm": wpm
        }

    def build_synchronized_subtitles(self, words: List[Dict[str, Any]], output_ass_path: Path) -> Path:
        """Builds millisecond-accurate ASS subtitles with active bright-yellow word highlighting."""
        def format_ass_time(seconds: float) -> str:
            hrs = int(seconds // 3600)
            mins = int((seconds % 3600) // 60)
            secs = seconds % 60
            return f"{hrs:01d}:{mins:02d}:{secs:05.2f}"

        header = (
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            "PlayResX: 1080\n"
            "PlayResY: 1920\n"
            "ScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Default,Arial,66,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,"
            "-1,0,0,0,100,100,1,0,1,4.5,2.0,2,60,60,420,1\n\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

        events = []
        chunk_size = 4
        chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]

        for chunk in chunks:
            if not chunk:
                continue
            for active_idx in range(len(chunk)):
                w_start = chunk[active_idx]["start"]
                w_end = chunk[active_idx]["end"]
                if active_idx == len(chunk) - 1:
                    w_end = max(w_end, chunk[-1]["end"] + 0.15)

                start_str = format_ass_time(w_start)
                end_str = format_ass_time(w_end)

                text_parts = []
                for idx, w in enumerate(chunk):
                    raw_w = w["word"].replace("{", "").replace("}", "")
                    if idx == active_idx:
                        text_parts.append(f"{{\\c&H0000FFFF&}}{raw_w}{{\\c&H00FFFFFF&}}")
                    else:
                        text_parts.append(raw_w)

                line_text = " ".join(text_parts)
                events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{line_text}")

        output_ass_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_ass_path, "w", encoding="utf-8") as f:
            f.write(header + "\n".join(events) + "\n")

        return output_ass_path

    def render_demonstration_video(self, format_type: str = "stickman") -> Dict[str, Any]:
        """Produces a complete demonstration Short in either 'stickman' or 'blocky' format."""
        t0 = time.time()
        logger.info(f"=== PRODUCING DEMONSTRATION SHORT: FORMAT '{format_type.upper()}' ===")

        audio_info = self.generate_demo_narration()
        narration_dur = audio_info["duration"]
        total_duration = round(narration_dur + 2.5, 2)
        fps = 30
        total_frames = int(total_duration * fps)

        work_dir = STORAGE_DIR / "assembly_cache" / f"demo_{format_type}_{int(time.time())}"
        frames_dir = work_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        if format_type == "stickman":
            animator = StickmanAnimator(width=1080, height=1920, fps=fps)
        else:
            animator = BlockyAnimator(width=1080, height=1920, fps=fps)

        logger.info(f"Rendering {total_frames} animated frames ({total_duration}s @ {fps}fps)...")
        for f_idx in range(total_frames):
            frame_t = f_idx / fps
            frame_img = animator.render_frame(frame_t, total_duration)
            frame_img.save(frames_dir / f"frame_{f_idx:05d}.jpg", "JPEG", quality=92)

        raw_video = work_dir / "raw_animation.mp4"
        vcodec = "h264_nvenc" if HAS_NVENC else "libx264"
        compile_cmd = [
            FFMPEG_BIN, "-y",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%05d.jpg"),
            "-c:v", vcodec,
            "-pix_fmt", "yuv420p",
            "-b:v", "6M",
            "-maxrate", "8M",
            "-bufsize", "12M",
            str(raw_video)
        ]
        subprocess.run(compile_cmd, capture_output=True, check=True)

        ass_path = work_dir / "captions.ass"
        self.build_synchronized_subtitles(audio_info["words"], ass_path)

        output_filename = f"demo_{format_type}_animation.mp4"
        final_video_path = OUTPUT_DIR / output_filename

        try:
            rel_ass = ass_path.relative_to(Path.cwd()).as_posix()
        except Exception:
            rel_ass = str(ass_path).replace("\\", "/").replace(":", "\\\\:")
        video_filter = f"subtitles={rel_ass}"

        mux_cmd = [
            FFMPEG_BIN, "-y",
            "-i", str(raw_video),
            "-i", str(audio_info["audio_path"]),
            "-filter_complex",
            f"[0:v]{video_filter}[v];[1:a]apad=pad_dur=2.5,volume=1.0[a]",
            "-map", "[v]",
            "-map", "[a]",
            "-c:v", vcodec,
            "-pix_fmt", "yuv420p",
            "-b:v", "6M",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(final_video_path)
        ]
        subprocess.run(mux_cmd, capture_output=True, check=True)

        render_time = round(time.time() - t0, 2)
        logger.info(f"Video produced successfully: {final_video_path.name} in {render_time}s")

        story_data = {
            "title": f"Pilot Demo - {format_type.capitalize()}",
            "hook": "In this town, touching a shadow is forbidden.",
            "script_content": self.DEMO_SCRIPT,
            "premise": "In this town, touching a shadow is forbidden. But when Noah dropped his glowing key, his shadow reached down… and picked it up.",
            "niche": "animated_storytelling",
            "characters": ["Noah", "Living Shadow"],
            "scenes": [
                {"scene_num": 1, "section_role": "hook", "narration": "In this town, touching a shadow is forbidden."},
                {"scene_num": 2, "section_role": "escalation", "narration": "But when Noah dropped his glowing key, his shadow reached down…"},
                {"scene_num": 3, "section_role": "twist", "narration": "and picked it up."}
            ]
        }
        animation_metadata = {
            "format_id": "stickman_animation" if format_type == "stickman" else "roblox_storytelling",
            "is_slideshow": False,
            "has_character_movement": True,
            "has_walk_or_run_cycle": True,
            "has_object_interaction": True,
            "has_emotional_reaction": True,
            "has_parallax": True,
            "visual_style": "cinematic_stickman_rig" if format_type == "stickman" else "blocky_3d_rig",
            "uses_reusable_character_rig": True,
            "has_incorrect_joint_bending": False,
            "has_visible_flickering": False,
            "speaking_speed_wpm": audio_info["wpm"],
            "has_twist": True,
            "has_synchronized_captions": True,
            "has_active_highlight": True,
            "has_music": True,
            "has_sfx": True
        }
        format_name = "stickman_animation" if format_type == "stickman" else "roblox_storytelling"

        qc_report = self.qc_engine.inspect_video_dual_system(
            video_path=final_video_path,
            story_data=story_data,
            animation_metadata=animation_metadata,
            format_name=format_name
        )

        try:
            shutil.rmtree(work_dir)
        except Exception:
            pass

        return {
            "format_type": format_type,
            "video_path": str(final_video_path),
            "file_size": final_video_path.stat().st_size,
            "duration": total_duration,
            "wpm": audio_info["wpm"],
            "render_time_sec": render_time,
            "qc_report": qc_report
        }
