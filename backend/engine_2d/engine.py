"""High-Level Production Facade for Viral Machine 2D Animation Engine.

Coordinates:
- Character Construction (Module A)
- Skeletal Kinematics & IK (Module B)
- Motion & Ground-Locking (Modules C & D)
- Acting & Lip-Sync (Module E)
- Story-to-Animation Director (Module F)
- Parallax & Camera (Module G)
- Deterministic FFmpeg Rendering (Module H)
"""

import json
import logging
import math
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .acting import FacialActor
from .character import CharacterModel
from .director import StoryDirector
from .math_utils import Vec2
from .renderer import FFMPEG_EXE, DeterministicRenderer

logger = logging.getLogger("viral_machine.engine_2d")


class Cinematic2DEngine:
    """Master high-level programmatic 2D cinematic animation engine."""

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 60):
        self.width = width
        self.height = height
        self.fps = fps
        self.renderer = DeterministicRenderer(width, height, fps)
        self.director = StoryDirector()
        self.characters = self._load_default_characters()

    def _load_default_characters(self) -> Dict[str, CharacterModel]:
        """Preloads persistent canonical characters."""
        return {
            "char_noah_vance": CharacterModel.create_noah_vance(),
            "char_elena_cross": CharacterModel.create_elena_cross(),
            "char_mirror_presence": CharacterModel.create_mirror_presence()
        }

    def render_storyboard(
        self,
        storyboard: Dict[str, Any],
        output_mp4: Path,
        audio_mp3: Path,
        word_timings: List[Dict[str, Any]],
        ass_subtitles: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        Renders complete multi-scene animated vertical short (1080x1920 60FPS).
        Streams raw frames directly to FFmpeg; muxes audio and ASS subtitles.
        """
        t0 = time.time()
        scenes = storyboard.get("scenes", [])
        if not scenes:
            raise ValueError("Storyboard has no scenes.")

        # Align scenes to audio word timings
        scenes = self.director.align_scenes_to_audio_words(scenes, word_timings)

        temp_raw = output_mp4.parent / f"temp_raw_{output_mp4.name}"
        use_nvenc = self.renderer.nvenc_available
        v_codec = "h264_nvenc" if use_nvenc else "libx264"
        v_preset = "p4" if use_nvenc else "veryfast"

        pipe_cmd = [
            FFMPEG_EXE, "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", "rgb24",
            "-r", str(self.fps),
            "-i", "-",
            "-c:v", v_codec,
            "-preset", v_preset,
            "-pix_fmt", "yuv420p",
            str(temp_raw)
        ]

        logger.info(f"Streaming {len(scenes)} scenes to FFmpeg ({v_codec} @ {self.fps}fps)...")
        proc = subprocess.Popen(pipe_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        try:
            for scene in scenes:
                self.renderer.render_scene_frames(
                    scene=scene,
                    characters=self.characters,
                    output_pipe=proc.stdin
                )
            proc.stdin.close()
            proc.wait(timeout=180)
        except Exception as e:
            proc.kill()
            raise RuntimeError(f"Frame stream failed: {e}")

        # Step 2: Mux audio + burned subtitles
        escaped_ass = str(ass_subtitles.resolve()).replace("\\", "/").replace(":", "\\:") if ass_subtitles and ass_subtitles.exists() else None
        vf_args = ["-vf", f"ass='{escaped_ass}'"] if escaped_ass else []

        mux_cmd = [
            FFMPEG_EXE, "-y",
            "-i", str(temp_raw),
            "-i", str(audio_mp3)
        ] + vf_args + [
            "-c:v", v_codec,
            "-preset", v_preset,
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-shortest",
            str(output_mp4)
        ]

        logger.info(f"Muxing audio and subtitles into {output_mp4.name}...")
        res = subprocess.run(mux_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if res.returncode != 0:
            logger.warning(f"NVENC mux failed, falling back to CPU copy: {res.stderr.decode(errors='ignore')[:200]}")
            fallback_cmd = [
                FFMPEG_EXE, "-y",
                "-i", str(temp_raw),
                "-i", str(audio_mp3),
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                str(output_mp4)
            ]
            subprocess.run(fallback_cmd, check=True, timeout=60)

        # Cleanup intermediate raw stream
        if temp_raw.exists():
            try:
                temp_raw.unlink()
            except Exception:
                pass

        render_sec = round(time.time() - t0, 2)
        stat = output_mp4.stat()

        return {
            "status": "success",
            "video_path": str(output_mp4.resolve()),
            "file_size": stat.st_size,
            "file_size_mb": round(stat.st_size / (1024 * 1024), 2),
            "render_time_sec": render_sec,
            "scenes_rendered": len(scenes),
            "resolution": f"{self.width}x{self.height}",
            "fps": self.fps
        }
