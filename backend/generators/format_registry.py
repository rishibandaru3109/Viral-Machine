"""Multi-Format Visual Engine Registry for VIRAL MACHINE 2.0 (ViralVerse).

Provides a decoupled, extensible format registry supporting:
1. Minecraft Gameplay / Parkour (1080x1920 60FPS vertical footage)
2. 3D Blocky Character Animation (Isometric / Perspective IK locomotion)
3. Cinematic Stickman Animation (2D skeletal kinematics, living shadows, particle mist)
4. Stylized Cartoon Animation (Character-driven stylized visual storytelling)
5. Horror / Mystery Atmospheric Visuals (Procedural dark atmospheric pacing)
6. Kinetic Comedy / Action Storytelling (Rapid pacing and dynamic camera cuts)

Decouples story generation and narrative scripts from visual rendering,
allowing stories to be rendered across different formats while sharing:
- Calibrated 210 WPM Christopher Neural Voiceover
- Stutter-free synchronized word-highlight subtitles
- Dual QC evaluation (System 1 Technical + System 2 Creative)
- Draft staging and duplicate upload prevention
- Publishing safety gates
"""

from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("viral_machine.format_registry")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
FOOTAGE_DIR = STORAGE_DIR / "footage"


class FormatCategory(str, Enum):
    MINECRAFT = "minecraft"
    BLOCKY_3D = "blocky_3d"
    STICKMAN = "stickman"
    CINEMATIC_2D = "cinematic_2d"
    CARTOON = "cartoon"
    HORROR = "horror"
    GAMEPLAY = "gameplay"
    SATISFYING = "satisfying"
    NATURE = "nature"


@dataclass
class VisualFormatDefinition:
    format_id: str
    display_name: str
    category: str
    description: str
    recommended_genres: List[str]
    resolution: tuple = (1080, 1920)
    fps: int = 60
    is_procedural: bool = False
    is_available: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "format_id": self.format_id,
            "display_name": self.display_name,
            "category": self.category,
            "description": self.description,
            "recommended_genres": self.recommended_genres,
            "resolution": f"{self.resolution[0]}x{self.resolution[1]}",
            "fps": self.fps,
            "is_procedural": self.is_procedural,
            "is_available": self.is_available,
            "metadata": self.metadata
        }


class FormatRegistry:
    """Central registry and factory for all visual production formats in ViralVerse."""

    def __init__(self):
        self._formats: Dict[str, VisualFormatDefinition] = {}
        self._register_default_formats()

    def _register_default_formats(self):
        # 1. Minecraft Parkour 60FPS (Production Primary)
        self.register(VisualFormatDefinition(
            format_id="minecraft_parkour_60fps",
            display_name="Minecraft Parkour (60 FPS)",
            category="minecraft",
            description="High-velocity 1080x1920 60FPS vertical parkour footage with zero slideshow and dynamic camera flow.",
            recommended_genres=["Storytime", "Mystery", "Thriller", "Sci-Fi", "Reddit Stories"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=False,
            is_available=True,
            metadata={
                "footage_folder": "storage/footage/minecraft",
                "default_audio_ducking_db": -19,
                "visual_style": "minecraft_parkour_60fps"
            }
        ))

        # 2. 3D Blocky Character Rig
        self.register(VisualFormatDefinition(
            format_id="blocky_3d_animation",
            display_name="3D Blocky Character Animation",
            category="blocky_3d",
            description="Multi-segment articulated blocky character rig with two-bone analytical IK, cobblestone world-space rendering, and anchored expressions.",
            recommended_genres=["Comedy", "Gaming Lore", "Action", "Drama"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=True,
            is_available=True,
            metadata={
                "engine_module": "generators.animation_engine",
                "rig_type": "BlockyCharacterRig",
                "visual_style": "blocky_3d_character_rig"
            }
        ))

        # 3. Cinematic Stickman Animation
        self.register(VisualFormatDefinition(
            format_id="stickman_cinematic",
            display_name="Cinematic Stickman Animation",
            category="stickman",
            description="2D skeletal kinematic stickman with analytical two-bone IK, living shadow interactions, volumetric lighting, and camera tracking.",
            recommended_genres=["Action", "Thriller", "Superhero", "Sci-Fi"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=True,
            is_available=True,
            metadata={
                "engine_module": "generators.animation_engine",
                "rig_type": "CinematicStickmanRig",
                "visual_style": "stickman_cinematic"
            }
        ))

        # 3B. Cinematic 2D Programmatic Animation
        self.register(VisualFormatDefinition(
            format_id="cinematic_2d_animation",
            display_name="Cinematic 2D Programmatic Animation",
            category="cinematic_2d",
            description="Multi-character 2D vector kinematics with expressive eyes, gaze tracking, organic blinking, phoneme mouths, parallax environments, and dynamic camera zooms.",
            recommended_genres=["Mystery", "Horror", "Sci-Fi", "Psychological Thriller", "Storytime"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=True,
            is_available=True,
            metadata={
                "engine_module": "generators.cinematic_2d_animator",
                "service": "services.animation_service",
                "visual_style": "cinematic_2d_vector_parallax"
            }
        ))

        # 4. Stylized Cartoon Animation
        self.register(VisualFormatDefinition(
            format_id="stylized_cartoon",
            display_name="Stylized 2D Cartoon",
            category="cartoon",
            description="Vibrant 2D character-driven animation with exaggerated squash-and-stretch anticipation.",
            recommended_genres=["Comedy", "Satire", "Relatable Stories", "Life Hacks"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=True,
            is_available=True,
            metadata={
                "visual_style": "stylized_cartoon"
            }
        ))

        # 5. Horror / Mystery Atmospheric Footage
        self.register(VisualFormatDefinition(
            format_id="horror_mystery_atmospheric",
            display_name="Atmospheric Horror & Mystery",
            category="horror",
            description="Dark, atmospheric mystery footage with subtle camera glides and suspense grading.",
            recommended_genres=["Horror", "Urban Legend", "Paranormal", "True Crime"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=False,
            is_available=(FOOTAGE_DIR / "horror").exists(),
            metadata={
                "footage_folder": "storage/footage/horror",
                "visual_style": "dark_suspense_atmospheric"
            }
        ))

        # 6. Satisfying Kinetic Visuals
        self.register(VisualFormatDefinition(
            format_id="satisfying_kinetic",
            display_name="Satisfying Kinetic Visuals",
            category="satisfying",
            description="Hypnotic mechanical and physics-based loops optimized for passive retention.",
            recommended_genres=["Philosophical", "Mind-Bending", "Did You Know", "Psychology"],
            resolution=(1080, 1920),
            fps=60,
            is_procedural=False,
            is_available=(FOOTAGE_DIR / "satisfying").exists(),
            metadata={
                "footage_folder": "storage/footage/satisfying",
                "visual_style": "satisfying_kinetic"
            }
        ))

    def register(self, format_def: VisualFormatDefinition):
        self._formats[format_def.format_id] = format_def
        logger.info(f"Registered visual format: {format_def.format_id} ({format_def.display_name})")

    def get_format(self, format_id: str) -> Optional[VisualFormatDefinition]:
        return self._formats.get(format_id)

    def resolve_format_for_genre(self, genre: str, category_hint: Optional[str] = None) -> VisualFormatDefinition:
        """Dynamically matches optimal visual format based on genre or category hint."""
        if category_hint:
            # Direct match by format_id or category
            if category_hint in self._formats:
                return self._formats[category_hint]
            for fmt in self._formats.values():
                if fmt.category.lower() == category_hint.lower():
                    return fmt

        genre_lower = genre.lower()
        if "horror" in genre_lower or "mystery" in genre_lower or "thriller" in genre_lower:
            if "horror" in genre_lower and self.get_format("horror_mystery_atmospheric"):
                return self._formats["horror_mystery_atmospheric"]
            return self._formats["minecraft_parkour_60fps"]
        elif "comedy" in genre_lower:
            return self._formats.get("blocky_3d_animation", self._formats["minecraft_parkour_60fps"])
        elif "action" in genre_lower:
            return self._formats.get("stickman_cinematic", self._formats["minecraft_parkour_60fps"])

        # Default standard format
        return self._formats["minecraft_parkour_60fps"]

    def list_formats(self) -> List[Dict[str, Any]]:
        return [f.to_dict() for f in self._formats.values()]


_registry_instance: Optional[FormatRegistry] = None

def get_format_registry() -> FormatRegistry:
    global _registry_instance
    if _registry_instance is None:
        _registry_instance = FormatRegistry()
    return _registry_instance
