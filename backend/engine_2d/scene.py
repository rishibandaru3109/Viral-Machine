"""Scene, Multi-Plane Parallax & Camera Engine for Viral Machine 2D Engine.

Implements:
- Multi-plane parallax environment layers (Sky, Celestial Moon, Mid-ground Arch, Floor).
- Physical story props with real-time interactive states:
  * Heavy Observatory Arch & Iron-Banded Door (dynamic door_open swing parameter).
  * Ornate Brass Key with golden aura.
  * Quantum Scanner with pulsing alarm LED.
  * Gothic Obsidian Mirror with expanding violet ripple rings.
- Cinematic Camera with zoom easing, pan tracking, and directional camera shake.
"""

import math
from typing import Any, Dict, Optional, Tuple
from PIL import Image, ImageDraw
from .character import hex_to_rgb
from .math_utils import Vec2, ease_in_out_cubic


class Camera2D:
    """Cinematic camera with framing, zooming, panning, and trauma shake."""

    def __init__(self, width: int = 1080, height: int = 1920):
        self.width = width
        self.height = height
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.trauma = 0.0

    def evaluate(self, progress: float, start_zoom: float, end_zoom: float, pan_distance: float, shake_amount: float, t: float) -> Tuple[float, float, float]:
        """Calculates current camera zoom, pan_x, and shake offsets."""
        ease_p = ease_in_out_cubic(progress)
        self.zoom = start_zoom + (end_zoom - start_zoom) * ease_p
        self.pan_x = (ease_p - 0.5) * pan_distance

        shake_x = 0.0
        shake_y = 0.0
        if shake_amount > 0.0:
            shake_x = math.sin(t * 18.0) * shake_amount * 6.0
            shake_y = math.cos(t * 14.0) * shake_amount * 4.0

        return self.zoom, self.pan_x + shake_x, shake_y


class EnvironmentScene:
    """Renders multi-layer parallax environments and interactive story props."""

    def __init__(self, width: int = 1080, height: int = 1920):
        self.width = width
        self.height = height
        self.horizon_y = int(height * 0.68)

    def render_background(
        self,
        draw: ImageDraw.ImageDraw,
        scene_type: str,
        t: float,
        cam_pan_x: float = 0.0,
        door_open: float = 0.0,
        mirror_ripple: float = 0.0
    ):
        """Renders sky gradient, celestial bodies, ground floor, and dynamic scene props."""
        # 1. Sky Gradient
        top_rgb = (9, 9, 21)
        bot_rgb = (26, 22, 54)
        ground_rgb = (12, 13, 20)

        for y in range(0, self.horizon_y, 4):
            factor = y / self.horizon_y
            r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * factor)
            g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * factor)
            b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * factor)
            draw.rectangle([0, y, self.width, y + 4], fill=(r, g, b))

        # 2. Celestial Moon & Stars
        for i in range(35):
            sx = int((i * 103 + 27) % self.width - cam_pan_x * 0.04) % self.width
            sy = int((i * 149 + 13) % (self.horizon_y - 140))
            draw.rectangle([sx, sy, sx + 2, sy + 2], fill=(210, 220, 240))

        moon_x = int(self.width * 0.82 - cam_pan_x * 0.06)
        moon_y = int(self.height * 0.16)
        draw.ellipse([moon_x - 50, moon_y - 50, moon_x + 50, moon_y + 50], fill=(240, 244, 255))
        draw.ellipse([moon_x - 42, moon_y - 42, moon_x + 42, moon_y + 42], fill=(255, 255, 255))

        # 3. Ground / Floor Plane with Perspective Tile Lines
        draw.rectangle([0, self.horizon_y, self.width, self.height], fill=ground_rgb)
        for gx in range(-200, self.width + 400, 160):
            pt = gx - cam_pan_x * 0.5
            pb = (gx - self.width * 0.5) * 2.2 + self.width * 0.5 - cam_pan_x * 1.0
            draw.line([(pt, self.horizon_y), (pb, self.height)], fill=(ground_rgb[0] + 16, ground_rgb[1] + 16, ground_rgb[2] + 22), width=2)

        # 4. Interactive Scene Props
        if "door" in scene_type:
            # Massive Heavy Observatory Stone Arch & Iron-Banded Door
            door_x = int(720 - cam_pan_x * 0.75)
            door_y = self.horizon_y
            door_w = 340
            door_h = 720

            # Stone Door Frame & Arch
            draw.arc([door_x - door_w // 2 - 40, door_y - door_h - 40, door_x + door_w // 2 + 40, door_y - door_h + 120], start=180, end=0, fill=(35, 38, 50), width=50)
            draw.rectangle([door_x - door_w // 2 - 40, door_y - door_h + 40, door_x - door_w // 2, door_y], fill=(30, 32, 42))
            draw.rectangle([door_x + door_w // 2, door_y - door_h + 40, door_x + door_w // 2 + 40, door_y], fill=(30, 32, 42))

            # Dark Void behind door when opening
            draw.rectangle([door_x - door_w // 2, door_y - door_h + 40, door_x + door_w // 2, door_y], fill=(2, 3, 5))

            # Door Panel (Width narrows as it swings open)
            open_width = int(door_w * (1.0 - door_open * 0.85))
            draw.rectangle([door_x - door_w // 2, door_y - door_h + 40, door_x - door_w // 2 + open_width, door_y], fill=(22, 24, 30))
            # Iron bands across door
            for b_y in [door_y - door_h + 160, door_y - door_h + 380, door_y - 120]:
                draw.rectangle([door_x - door_w // 2, b_y, door_x - door_w // 2 + open_width, b_y + 16], fill=(50, 52, 65))

            # Heavy Brass Keyhole & Handle
            if door_open < 0.4:
                lock_x = door_x - door_w // 2 + open_width - 32
                lock_y = door_y - 280
                draw.rectangle([lock_x - 14, lock_y - 20, lock_x + 14, lock_y + 20], fill=(202, 138, 4))
                draw.ellipse([lock_x - 6, lock_y - 12, lock_x + 6, lock_y], fill=(10, 12, 16))
                draw.line([(lock_x, lock_y), (lock_x, lock_y + 8)], fill=(10, 12, 16), width=3)

        elif "mirror" in scene_type:
            # Towering Obsidian Mirror in Center of Hall
            mirror_x = int(540 - cam_pan_x * 0.6)
            mirror_y = self.horizon_y
            mirror_w = 460
            mirror_h = 880

            # Ornate Gothic Bronze Mirror Frame
            draw.rectangle([mirror_x - mirror_w // 2 - 25, mirror_y - mirror_h - 25, mirror_x + mirror_w // 2 + 25, mirror_y + 10], fill=(45, 35, 25))
            draw.rectangle([mirror_x - mirror_w // 2 - 16, mirror_y - mirror_h - 16, mirror_x + mirror_w // 2 + 16, mirror_y], fill=(70, 55, 35))

            # Obsidian Glass Surface (Dark violet reflective sheen)
            draw.rectangle([mirror_x - mirror_w // 2, mirror_y - mirror_h, mirror_x + mirror_w // 2, mirror_y], fill=(8, 10, 18))

            # Ripple Effect on Glass Boundary
            if mirror_ripple > 0.05:
                for r_idx in range(4):
                    r_rad = (t * 80 + r_idx * 60) % 220
                    draw.ellipse([mirror_x - r_rad, mirror_y - mirror_h // 2 - r_rad, mirror_x + r_rad, mirror_y - mirror_h // 2 + r_rad], outline=(139, 92, 246), width=3)

        # 5. Atmospheric Floating Dust / Mist Motes
        for p_idx in range(20):
            px = int((p_idx * 163 + t * 40) % self.width)
            py = int((self.horizon_y - 220 + math.sin(t * 1.6 + p_idx) * 70 + (p_idx * 37) % 380))
            draw.ellipse([px, py, px + 2, py + 2], fill=(210, 225, 255))
