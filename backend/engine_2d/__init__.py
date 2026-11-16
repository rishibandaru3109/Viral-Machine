"""Viral Machine 2D Cinematic Animation Engine Package.

Modular, Lightweight, Deterministic 2D Skeletal Animation & Storytelling Engine.
"""

from .acting import FacialActor
from .character import AnatomicalProportions, CharacterModel, CharacterPalette, draw_capsule_segment
from .director import StoryDirector
from .engine import Cinematic2DEngine
from .kinematics import LocomotionController, LocomotionState
from .math_utils import Mat3, Vec2, calculate_squash_stretch, ease_anticipation, ease_in_out_cubic, ease_out_cubic
from .renderer import DeterministicRenderer, FFMPEG_EXE
from .scene import Camera2D, EnvironmentScene
from .skeleton import Bone, HumanoidSkeleton

__all__ = [
    "Vec2",
    "Mat3",
    "ease_in_out_cubic",
    "ease_out_cubic",
    "ease_anticipation",
    "calculate_squash_stretch",
    "AnatomicalProportions",
    "CharacterPalette",
    "CharacterModel",
    "draw_capsule_segment",
    "Bone",
    "HumanoidSkeleton",
    "LocomotionState",
    "LocomotionController",
    "FacialActor",
    "Camera2D",
    "EnvironmentScene",
    "StoryDirector",
    "DeterministicRenderer",
    "FFMPEG_EXE",
    "Cinematic2DEngine",
]
