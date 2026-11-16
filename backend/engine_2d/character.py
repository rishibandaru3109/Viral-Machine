"""Character Construction & Anatomical Rigging Engine for Viral Machine 2D Engine.

Defines the 7.5-head anatomical humanoid proportion standard:
- Head, neck, chest, pelvis, hips, thighs, calves, feet, shoulders, upper arms, forearms, hands.
- Guarantees strict joint connectivity and proportional consistency.
- Manages visual character palettes, layers, and silhouette parameters.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from PIL import ImageDraw

from .math_utils import Vec2


def hex_to_rgb(hex_code: str) -> Tuple[int, int, int]:
    """Converts #RRGGBB or #RGB to integer tuple (R, G, B)."""
    hex_clean = hex_code.lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join(c * 2 for c in hex_clean)
    return tuple(int(hex_clean[i : i + 2], 16) for i in (0, 2, 4))


@dataclass
class AnatomicalProportions:
    """Standardized 7.5-head anatomical proportion metrics (in base pixel units at scale 1.0)."""
    total_height: float = 700.0
    head_r: float = 44.0
    neck_len: float = 16.0
    torso_h: float = 135.0
    torso_w: float = 46.0
    shoulder_w: float = 44.0
    pelvis_w: float = 40.0
    thigh_len: float = 82.0
    calf_len: float = 78.0
    foot_len: float = 32.0
    foot_h: float = 10.0
    upper_arm_len: float = 66.0
    forearm_len: float = 62.0
    hand_r: float = 10.0


@dataclass
class CharacterPalette:
    """Color palette specifications for character visual rendering."""
    skin: Tuple[int, int, int] = (232, 184, 150)
    hair: Tuple[int, int, int] = (34, 28, 25)
    eyes: Tuple[int, int, int] = (56, 189, 248)
    coat: Tuple[int, int, int] = (30, 36, 43)
    shirt: Tuple[int, int, int] = (58, 74, 88)
    pants: Tuple[int, int, int] = (18, 21, 26)
    accent: Tuple[int, int, int] = (16, 185, 129)
    shoes: Tuple[int, int, int] = (12, 14, 20)

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> "CharacterPalette":
        return cls(
            skin=hex_to_rgb(data.get("skin", "#e8b896")),
            hair=hex_to_rgb(data.get("hair", "#221c19")),
            eyes=hex_to_rgb(data.get("eyes", "#38bdf8")),
            coat=hex_to_rgb(data.get("coat", "#1e242b")),
            shirt=hex_to_rgb(data.get("shirt", "#3a4a58")),
            pants=hex_to_rgb(data.get("pants", "#12151a")),
            accent=hex_to_rgb(data.get("accent", "#10b981")),
            shoes=hex_to_rgb(data.get("shoes", "#0c0e14")),
        )


class CharacterModel:
    """Instantiated character model with proportional geometry and visual styling."""

    def __init__(self, char_id: str, name: str, palette: CharacterPalette, proportions: Optional[AnatomicalProportions] = None, rig_type: str = "2d_biped"):
        self.char_id = char_id
        self.name = name
        self.palette = palette
        self.proportions = proportions or AnatomicalProportions()
        self.rig_type = rig_type

    @property
    def is_silhouette(self) -> bool:
        return self.rig_type == "2d_silhouette"

    @classmethod
    def create_noah_vance(cls) -> "CharacterModel":
        palette = CharacterPalette(
            skin=hex_to_rgb("#e8b896"),
            hair=hex_to_rgb("#221c19"),
            eyes=hex_to_rgb("#d49a37"),
            coat=hex_to_rgb("#1e242b"),
            shirt=hex_to_rgb("#3a4a58"),
            pants=hex_to_rgb("#12151a"),
            accent=hex_to_rgb("#10b981"),
            shoes=hex_to_rgb("#0c0e14")
        )
        return cls("char_noah_vance", "Noah Vance", palette)

    @classmethod
    def create_elena_cross(cls) -> "CharacterModel":
        palette = CharacterPalette(
            skin=hex_to_rgb("#f2cbaf"),
            hair=hex_to_rgb("#78281f"),
            eyes=hex_to_rgb("#38bdf8"),
            coat=hex_to_rgb("#e2e8f0"),
            shirt=hex_to_rgb("#0f172a"),
            pants=hex_to_rgb("#1e293b"),
            accent=hex_to_rgb("#0ea5e9"),
            shoes=hex_to_rgb("#0f172a")
        )
        props = AnatomicalProportions(
            total_height=680.0,
            head_r=42.0,
            torso_w=42.0,
            shoulder_w=40.0,
            thigh_len=78.0,
            calf_len=75.0
        )
        return cls("char_elena_cross", "Dr. Elena Cross", palette, proportions=props)

    @classmethod
    def create_mirror_presence(cls) -> "CharacterModel":
        palette = CharacterPalette(
            skin=hex_to_rgb("#05070a"),
            hair=hex_to_rgb("#020305"),
            eyes=hex_to_rgb("#f8fafc"),
            coat=hex_to_rgb("#090d14"),
            shirt=hex_to_rgb("#05070a"),
            pants=hex_to_rgb("#020305"),
            accent=hex_to_rgb("#8b5cf6"),
            shoes=hex_to_rgb("#020305")
        )
        props = AnatomicalProportions(
            total_height=740.0,
            head_r=46.0,
            torso_h=145.0,
            upper_arm_len=72.0,
            forearm_len=68.0
        )
        return cls("char_mirror_presence", "The Mirror Presence", palette, proportions=props, rig_type="2d_silhouette")


def draw_capsule_segment(
    draw: ImageDraw.ImageDraw,
    p1: Vec2,
    p2: Vec2,
    radius: float,
    color: Tuple[int, int, int]
):
    """Renders a continuous anatomical capsule limb segment between two joints with circular caps."""
    dx = p2.x - p1.x
    dy = p2.y - p1.y
    dist = (dx * dx + dy * dy) ** 0.5
    if dist < 1.0:
        draw.ellipse([p1.x - radius, p1.y - radius, p1.x + radius, p1.y + radius], fill=color)
        return

    nx = -dy / dist * radius
    ny = dx / dist * radius

    poly = [
        (p1.x + nx, p1.y + ny),
        (p2.x + nx, p2.y + ny),
        (p2.x - nx, p2.y - ny),
        (p1.x - nx, p1.y - ny),
    ]
    draw.polygon(poly, fill=color)
    draw.ellipse([p1.x - radius, p1.y - radius, p1.x + radius, p1.y + radius], fill=color)
    draw.ellipse([p2.x - radius, p2.y - radius, p2.x + radius, p2.y + radius], fill=color)
