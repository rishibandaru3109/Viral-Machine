"""Deterministic Frame Rendering & Direct FFmpeg Pipeline for Viral Machine 2D Engine.

Renders:
- Multi-layer parallax background and physical interactive props.
- Skeletal character limbs via solid anatomical capsules and dynamic Z-ordering.
- Facial acting (gaze, organic blinking, dynamic eyebrows, phoneme mouth shapes).
- Direct frame streaming to FFmpeg stdin (no intermediate image sequence dumps).
- Audio muxing and active word-highlight ASS subtitle burning.
"""

import math
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageDraw

from .acting import FacialActor
from .character import CharacterModel, draw_capsule_segment
from .kinematics import LocomotionController, LocomotionState
from .math_utils import Vec2, ease_in_out_cubic
from .scene import Camera2D, EnvironmentScene
from .skeleton import HumanoidSkeleton

try:
    import imageio_ffmpeg
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = "ffmpeg"


class DeterministicRenderer:
    """Headless 60 FPS frame compositor and direct FFmpeg pipe streamer."""

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 60):
        self.width = width
        self.height = height
        self.fps = fps
        self.camera = Camera2D(width, height)
        self.scene = EnvironmentScene(width, height)
        self.nvenc_available = self._detect_nvenc()

    def _detect_nvenc(self) -> bool:
        """Detects if NVIDIA NVENC hardware encoder is functional."""
        try:
            cmd = [FFMPEG_EXE, "-f", "lavfi", "-i", "nullsrc=s=128x128:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"]
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            return res.returncode == 0
        except Exception:
            return False

    def render_character_to_frame(
        self,
        draw: ImageDraw.ImageDraw,
        skel: HumanoidSkeleton,
        char_model: CharacterModel,
        actor: FacialActor,
        t: float,
        scale: float,
        facing_right: bool,
        expression: str = "neutral",
        is_speaking: bool = False,
        prop: Optional[str] = None,
        gaze_target: Optional[Vec2] = None
    ):
        """Renders solid anatomical capsules and facial rig with strict layer ordering."""
        dir_sign = 1.0 if facing_right else -1.0
        pal = char_model.palette
        bones = skel.bones
        is_silhouette = (char_model.rig_type == "2d_silhouette")

        coat_dark = (max(0, pal.coat[0] - 25), max(0, pal.coat[1] - 25), max(0, pal.coat[2] - 25))
        pants_dark = (max(0, pal.pants[0] - 20), max(0, pal.pants[1] - 20), max(0, pal.pants[2] - 20))

        # 1. Floor Drop-Shadow
        root_pt = bones["root"].start_pos
        shadow_w = 95.0 * scale
        shadow_h = 24.0 * scale
        draw.ellipse([root_pt.x - shadow_w, root_pt.y - shadow_h * 0.5, root_pt.x + shadow_w, root_pt.y + shadow_h * 0.5], fill=(3, 4, 7))

        if is_silhouette:
            # Ethereal violet smoky aura
            chest_pt = bones["chest"].start_pos
            aura_pulse = math.sin(t * 8.0) * 8.0 * scale
            draw.ellipse(
                [chest_pt.x - (75 * scale + aura_pulse), chest_pt.y - (75 * scale + aura_pulse),
                 chest_pt.x + (75 * scale + aura_pulse), chest_pt.y + (75 * scale + aura_pulse)],
                outline=(139, 92, 246), width=max(1, int(2 * scale))
            )

        # 2. LAYER A: Back Leg (Left Leg)
        thigh_rad = 14.0 * scale
        calf_rad = 11.0 * scale
        draw_capsule_segment(draw, bones["thigh_l"].start_pos, bones["thigh_l"].end_pos, thigh_rad, pants_dark)
        draw_capsule_segment(draw, bones["calf_l"].start_pos, bones["calf_l"].end_pos, calf_rad, pants_dark)
        draw.polygon([
            bones["calf_l"].end_pos.to_tuple(),
            (bones["calf_l"].end_pos.x, bones["calf_l"].end_pos.y + 8.0 * scale),
            bones["foot_l"].end_pos.to_tuple(),
            (bones["foot_l"].end_pos.x, bones["foot_l"].end_pos.y - 6.0 * scale)
        ], fill=(8, 10, 14))

        # 3. LAYER B: Back Arm (Left Arm)
        arm_rad = 12.0 * scale
        draw_capsule_segment(draw, bones["upper_arm_l"].start_pos, bones["upper_arm_l"].end_pos, arm_rad, coat_dark)
        draw_capsule_segment(draw, bones["forearm_l"].start_pos, bones["forearm_l"].end_pos, arm_rad * 0.85, coat_dark)
        hand_l_pt = bones["forearm_l"].end_pos
        draw.ellipse([hand_l_pt.x - 8 * scale, hand_l_pt.y - 8 * scale, hand_l_pt.x + 8 * scale, hand_l_pt.y + 8 * scale], fill=pal.skin)

        # 4. LAYER C: Torso & Pelvis
        pelvis_pt = bones["pelvis"].local_pos
        pelvis_w = char_model.proportions.pelvis_w * scale
        shoulder_w = char_model.proportions.shoulder_w * scale

        chest_pt = bones["chest"].start_pos
        pelvis_world = bones["pelvis"].start_pos

        torso_poly = [
            (chest_pt.x - shoulder_w * 0.5 * dir_sign, chest_pt.y - 4 * scale),
            (chest_pt.x + shoulder_w * 0.5 * dir_sign, chest_pt.y - 4 * scale),
            (pelvis_world.x + pelvis_w * 0.45 * dir_sign, pelvis_world.y + 10 * scale),
            (pelvis_world.x - pelvis_w * 0.45 * dir_sign, pelvis_world.y + 10 * scale)
        ]
        draw.polygon(torso_poly, fill=pal.coat)
        draw.line([chest_pt.to_tuple(), pelvis_world.to_tuple()], fill=coat_dark, width=int(4 * scale))
        draw.line([(chest_pt.x - 6 * scale * dir_sign, chest_pt.y + 10 * scale), (pelvis_world.x, pelvis_world.y - 20 * scale)], fill=pal.accent, width=int(3 * scale))

        # 5. LAYER D: Front Leg (Right Leg)
        draw_capsule_segment(draw, bones["thigh_r"].start_pos, bones["thigh_r"].end_pos, thigh_rad + 1.0, pal.pants)
        draw_capsule_segment(draw, bones["calf_r"].start_pos, bones["calf_r"].end_pos, calf_rad + 1.0, pal.pants)
        draw.polygon([
            bones["calf_r"].end_pos.to_tuple(),
            (bones["calf_r"].end_pos.x, bones["calf_r"].end_pos.y + 8.0 * scale),
            bones["foot_r"].end_pos.to_tuple(),
            (bones["foot_r"].end_pos.x, bones["foot_r"].end_pos.y - 6.0 * scale)
        ], fill=(12, 14, 20))

        # 6. LAYER E: Neck & Head Rig
        draw_capsule_segment(draw, bones["neck"].start_pos, bones["neck"].end_pos, 10.0 * scale, pal.skin)
        head_pt = bones["head"].start_pos
        actor.render_face(
            draw=draw,
            head_center=head_pt,
            facing_right=facing_right,
            t=t,
            scale=scale,
            expression=expression,
            is_speaking=is_speaking,
            gaze_target=gaze_target
        )

        # 7. LAYER F: Front Arm (Right Arm) & Hand
        draw_capsule_segment(draw, bones["upper_arm_r"].start_pos, bones["upper_arm_r"].end_pos, arm_rad + 1.0, pal.coat)
        draw_capsule_segment(draw, bones["forearm_r"].start_pos, bones["forearm_r"].end_pos, arm_rad * 0.85 + 1.0, pal.coat)
        hand_r_pt = bones["forearm_r"].end_pos
        draw.ellipse([hand_r_pt.x - 8 * scale, hand_r_pt.y - 8 * scale, hand_r_pt.x + 8 * scale, hand_r_pt.y + 8 * scale], fill=pal.skin)

        # 8. LAYER G: Held Prop Attachment
        if prop == "brass_key":
            key_x = hand_r_pt.x + 14 * scale * dir_sign
            key_y = hand_r_pt.y
            draw.ellipse([hand_r_pt.x - 6, hand_r_pt.y - 6, hand_r_pt.x + 6, hand_r_pt.y + 6], outline=(234, 179, 8), width=3)
            draw.line([(hand_r_pt.x, hand_r_pt.y), (key_x + 18 * dir_sign, key_y)], fill=(234, 179, 8), width=4)
            draw.line([(key_x + 10 * dir_sign, key_y), (key_x + 10 * dir_sign, key_y + 8)], fill=(234, 179, 8), width=3)
            draw.line([(key_x + 16 * dir_sign, key_y), (key_x + 16 * dir_sign, key_y + 8)], fill=(234, 179, 8), width=3)
            draw.ellipse([key_x - 15, key_y - 15, key_x + 25, key_y + 15], outline=(250, 204, 21), width=1)
        elif prop == "scanner":
            draw.rectangle([hand_r_pt.x - 8, hand_r_pt.y - 18, hand_r_pt.x + 18, hand_r_pt.y + 12], fill=(15, 23, 42), outline=(56, 189, 248), width=2)
            led_blink = (math.sin(t * 12.0) > 0)
            draw.ellipse([hand_r_pt.x + 2, hand_r_pt.y - 12, hand_r_pt.x + 8, hand_r_pt.y - 6], fill=(239, 68, 68) if led_blink else (127, 29, 29))

    def render_scene_frames(
        self,
        scene: Dict[str, Any],
        characters: Dict[str, CharacterModel],
        output_pipe: Any
    ):
        """Renders all frames for an individual storyboard scene into FFmpeg stdin."""
        duration_sec = scene.get("duration", 6.0)
        total_frames = int(duration_sec * self.fps)
        scene_type = scene.get("scene_type", "general")

        cam_moves = scene.get("camera", {})
        start_zoom = cam_moves.get("start_zoom", 1.0)
        end_zoom = cam_moves.get("end_zoom", 1.15)
        pan_dist = cam_moves.get("pan_distance", 50.0)
        shake_amt = cam_moves.get("shake", 0.0)

        # Instantiate rigs, skeletons, and locomotion controllers
        skels = {cid: HumanoidSkeleton(char) for cid, char in characters.items()}
        actors = {cid: FacialActor(char) for cid, char in characters.items()}
        controllers = {cid: LocomotionController(skels[cid]) for cid in characters}

        char_entries = scene.get("characters", [])
        transition_in = scene.get("transition_in", "none")
        transition_out = scene.get("transition_out", "none")
        fade_frames = int(0.35 * self.fps)

        for f_idx in range(total_frames):
            t = f_idx / self.fps
            progress = ease_in_out_cubic(f_idx / total_frames) if total_frames > 0 else 0.0

            # Evaluate Camera
            cur_zoom, cur_pan_x, shake_y = self.camera.evaluate(progress, start_zoom, end_zoom, pan_dist, shake_amt, t)

            # Interactive prop states
            door_open = 0.0
            if "door_open" in scene.get("actions", []):
                door_open = ease_in_out_cubic(max(0.0, (t - 1.5) / max(0.1, duration_sec - 1.5)))

            mirror_ripple = 0.0
            if "mirror_reach" in scene.get("actions", []):
                mirror_ripple = ease_in_out_cubic(min(1.0, t / 2.0))

            frame = Image.new("RGB", (self.width, self.height), (8, 9, 13))
            draw = ImageDraw.ImageDraw(frame)

            # 1. Background & Interactive Props
            self.scene.render_background(
                draw=draw,
                scene_type=scene_type,
                t=t,
                cam_pan_x=cur_pan_x,
                door_open=door_open,
                mirror_ripple=mirror_ripple
            )

            # 2. Characters Execution
            for c_entry in char_entries:
                cid = c_entry.get("character_id")
                char_model = characters.get(cid)
                skel = skels.get(cid)
                actor = actors.get(cid)
                controller = controllers.get(cid)
                if not char_model or not skel or not controller or not actor:
                    continue

                pos_x_start = c_entry.get("pos_x_start", 540)
                pos_x_end = c_entry.get("pos_x_end", pos_x_start)
                pos_y = c_entry.get("pos_y", 1480)
                scale = c_entry.get("scale", 1.8)
                pose_str = c_entry.get("pose", "idle")
                expression = c_entry.get("expression", "neutral")
                facing_right = c_entry.get("facing_right", True)
                is_speaking = c_entry.get("is_speaking", False)
                prop = c_entry.get("prop")
                gaze_tuple = c_entry.get("gaze_target")
                gaze_target = Vec2(gaze_tuple[0], gaze_tuple[1]) if gaze_tuple else None

                # World horizontal translation
                char_world_x = pos_x_start + (pos_x_end - pos_x_start) * progress
                char_render_x = char_world_x - cur_pan_x * 0.85

                loco_state = LocomotionState(pose_str) if pose_str in [s.value for s in LocomotionState] else LocomotionState.IDLE

                # Update locomotion & forward kinematics
                controller.update_pose(
                    t=t,
                    dt=1.0 / self.fps,
                    world_x=char_render_x,
                    facing_right=facing_right,
                    target_state=loco_state,
                    prop=prop
                )

                # Render character capsules and facial rig
                self.render_character_to_frame(
                    draw=draw,
                    skel=skel,
                    char_model=char_model,
                    actor=actor,
                    t=t,
                    scale=scale,
                    facing_right=facing_right,
                    expression=expression,
                    is_speaking=is_speaking,
                    prop=prop,
                    gaze_target=gaze_target
                )

            # 3. Camera Crop & Zoom / Shake
            if cur_zoom > 1.005 or shake_amt > 0.0:
                crop_w = int(self.width / cur_zoom)
                crop_h = int(self.height / cur_zoom)
                cx = int(self.width / 2)
                cy = int(self.height / 2 + shake_y)
                x1 = max(0, min(self.width - crop_w, cx - crop_w // 2))
                y1 = max(0, min(self.height - crop_h, cy - crop_h // 2))
                cropped = frame.crop((x1, y1, x1 + crop_w, y1 + crop_h))
                frame = cropped.resize((self.width, self.height), Image.Resampling.BILINEAR)

            # 4. Transitions
            if transition_in == "fade_from_black" and f_idx < fade_frames:
                alpha = 1.0 - (f_idx / fade_frames)
                black = Image.new("RGB", (self.width, self.height), (0, 0, 0))
                frame = Image.blend(frame, black, alpha)
            elif transition_out == "fade_to_black" and f_idx > total_frames - fade_frames:
                alpha = (f_idx - (total_frames - fade_frames)) / fade_frames
                black = Image.new("RGB", (self.width, self.height), (0, 0, 0))
                frame = Image.blend(frame, black, alpha)

            output_pipe.write(frame.tobytes())
