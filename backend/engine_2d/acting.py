"""Acting, Facial Rigging, Gaze Tracking & Speech Lip-Sync for Viral Machine 2D Engine.

Implements:
- Gaze tracking (eyes calculate 2D angle to targets, props, or other characters).
- Organic blinking cycle with deterministic pseudorandom timing.
- Expressive eyebrow tension rigs (shock, determination, fear, neutral).
- Speech mouth phoneme animation matching audio cadence.
"""

import math
from typing import Optional, Tuple
from PIL import ImageDraw
from .character import CharacterModel
from .math_utils import Vec2


class FacialActor:
    """Calculates dynamic facial expressions, gaze vectors, and mouth phonemes."""

    def __init__(self, character: CharacterModel):
        self.char = character
        self.props = character.proportions
        self.palette = character.palette

    @property
    def character(self) -> CharacterModel:
        return self.char

    def render_face(
        self,
        draw: ImageDraw.ImageDraw,
        head_center: Vec2,
        facing_right: bool,
        t: float,
        scale: float = 1.0,
        expression: str = "neutral",
        is_speaking: bool = False,
        gaze_target: Optional[Vec2] = None
    ):
        """Renders the complete facial rig with gaze, blinking, brows, and mouth."""
        dir_sign = 1.0 if facing_right else -1.0
        head_r = self.props.head_r * scale
        cx, cy = head_center.x, head_center.y

        # 1. Base Skull
        draw.ellipse([cx - head_r, cy - head_r, cx + head_r, cy + head_r], fill=self.palette.skin)

        # 2. Hair Rig
        hair_poly = [
            (cx - head_r - 6 * scale * dir_sign, cy),
            (cx - head_r * dir_sign, cy - head_r - 6 * scale),
            (cx + 12 * scale * dir_sign, cy - head_r - 12 * scale),
            (cx + (head_r + 8 * scale) * dir_sign, cy - head_r * 0.3),
            (cx + (head_r - 4 * scale) * dir_sign, cy + 14 * scale),
            (cx + 18 * scale * dir_sign, cy - 12 * scale),
            (cx - 15 * scale * dir_sign, cy - 20 * scale)
        ]
        draw.polygon(hair_poly, fill=self.palette.hair)

        # 3. Eye Coordinates
        eye_y = cy - 4 * scale
        eye_x = cx + 15 * scale * dir_sign

        # Gaze tracking calculation
        gaze_dx = 4.0 * scale * dir_sign
        gaze_dy = 0.0
        if gaze_target is not None:
            angle_to_target = math.atan2(gaze_target.y - eye_y, gaze_target.x - eye_x)
            gaze_dx = math.cos(angle_to_target) * 5.0 * scale
            gaze_dy = math.sin(angle_to_target) * 3.5 * scale

        # Organic Blinking Cycle (Every ~3.6 seconds, closes for 0.16s)
        char_seed = abs(hash(self.char.char_id)) % 7
        blink_phase = (t + char_seed) % 3.6
        is_blinking = blink_phase < 0.16

        is_silhouette = (self.char.rig_type == "2d_silhouette")

        if is_silhouette:
            # Supernatural spectral glow eyes
            draw.ellipse([eye_x - 14 * scale, eye_y - 10 * scale, eye_x + 14 * scale, eye_y + 10 * scale], fill=(139, 92, 246))
            draw.ellipse([eye_x - 8 * scale, eye_y - 6 * scale, eye_x + 8 * scale, eye_y + 6 * scale], fill=(255, 255, 255))
        elif is_blinking:
            draw.line([(eye_x - 14 * scale, eye_y), (eye_x + 14 * scale, eye_y)], fill=(15, 18, 22), width=int(3 * scale))
        else:
            # Sclera (White)
            draw.ellipse([eye_x - 14 * scale, eye_y - 11 * scale, eye_x + 14 * scale, eye_y + 11 * scale], fill=(255, 255, 255))
            # Iris
            draw.ellipse([eye_x - 7 * scale + gaze_dx, eye_y - 7 * scale + gaze_dy, eye_x + 7 * scale + gaze_dx, eye_y + 7 * scale + gaze_dy], fill=self.palette.eyes)
            # Pupil
            draw.ellipse([eye_x - 3 * scale + gaze_dx, eye_y - 3 * scale + gaze_dy, eye_x + 3 * scale + gaze_dx, eye_y + 3 * scale + gaze_dy], fill=(8, 10, 14))
            # Specular catchlight
            draw.ellipse([eye_x + gaze_dx - 1, eye_y + gaze_dy - 4 * scale, eye_x + gaze_dx + 3, eye_y + gaze_dy - 1 * scale], fill=(255, 255, 255))

        # 4. Eyebrow Rig
        brow_y = eye_y - 16 * scale
        if expression in ["shocked", "fear", "alert"]:
            # High arched tension
            draw.line([(eye_x - 16 * scale, brow_y - 6 * scale), (eye_x + 16 * scale, brow_y - 2 * scale)], fill=self.palette.hair, width=int(4 * scale))
        elif expression in ["determined", "tense", "angry"]:
            # Slanted down into stern focus
            draw.line([(eye_x - 16 * scale, brow_y + 4 * scale * dir_sign), (eye_x + 16 * scale, brow_y - 5 * scale * dir_sign)], fill=self.palette.hair, width=int(4 * scale))
        else:
            # Neutral arch
            draw.line([(eye_x - 14 * scale, brow_y), (eye_x + 14 * scale, brow_y)], fill=self.palette.hair, width=int(3 * scale))

        # 5. Phoneme Mouth Rig
        mouth_y = cy + 22 * scale
        mouth_x = cx + 14 * scale * dir_sign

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
