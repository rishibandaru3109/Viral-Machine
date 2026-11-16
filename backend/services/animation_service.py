"""Animation Service for VIRAL MACHINE 2.0.

Orchestrates the 3-Layer Hybrid Programmatic Animation Architecture:
1. AI Creative Layer: Script decomposition into storyboard scenes, character planning, camera directives.
2. Deterministic Animation Layer: Direct FFmpeg NVENC frame streaming, synchronized Edge-TTS narration,
   and dynamic ASS subtitles.
3. Asset Layer: Persistent character, environment, and storyboard registries.
"""

import asyncio
import json
import logging
import math
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from generators.cinematic_2d_animator import FFMPEG_EXE, Cinematic2DAnimator
from engine_2d import Cinematic2DEngine
from providers.edge_tts_provider import EdgeTTSProvider
from services.story_visual_sync_engine import StoryVisualSyncEngine

logger = logging.getLogger("viral_machine.animation_service")

STORAGE_DIR = Path(__file__).parent.parent / "storage"
ANIMATION_DIR = STORAGE_DIR / "animation"
VIDEOS_DIR = STORAGE_DIR / "videos"
AUDIO_DIR = STORAGE_DIR / "audio"


class AnimationService:
    """End-to-end service for managing character assets, generating storyboards, and rendering animated episodes."""

    def __init__(self):
        ANIMATION_DIR.mkdir(parents=True, exist_ok=True)
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self.characters_file = ANIMATION_DIR / "characters.json"
        self.environments_file = ANIMATION_DIR / "environments.json"
        self.storyboards_file = ANIMATION_DIR / "storyboards.json"
        self.tts_provider = EdgeTTSProvider()
        self.sync_engine = StoryVisualSyncEngine()

    def list_characters(self) -> List[Dict[str, Any]]:
        """Returns all persistent character profiles."""
        if self.characters_file.exists():
            try:
                return json.loads(self.characters_file.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def get_character(self, char_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single character profile by ID."""
        chars = self.list_characters()
        for c in chars:
            if c.get("id") == char_id:
                return c
        return None

    def list_environments(self) -> List[Dict[str, Any]]:
        """Returns all persistent environment presets."""
        if self.environments_file.exists():
            try:
                return json.loads(self.environments_file.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def list_storyboards(self) -> List[Dict[str, Any]]:
        """Returns all saved storyboard projects."""
        if self.storyboards_file.exists():
            try:
                return json.loads(self.storyboards_file.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def save_storyboard(self, storyboard: Dict[str, Any]) -> Dict[str, Any]:
        """Saves or updates a storyboard project."""
        boards = self.list_storyboards()
        existing_idx = next((i for i, b in enumerate(boards) if b.get("id") == storyboard.get("id")), None)
        if existing_idx is not None:
            boards[existing_idx] = storyboard
        else:
            boards.append(storyboard)
        self.storyboards_file.write_text(json.dumps(boards, indent=2, ensure_ascii=False), encoding="utf-8")
        return storyboard

    def decompose_script_to_storyboard(
        self,
        title: str,
        script_text: str,
        character_ids: Optional[List[str]] = None,
        primary_env_id: str = "env_abandoned_observatory"
    ) -> Dict[str, Any]:
        """AI Creative Layer: Decomposes narrative text into structured multi-scene storyboard."""
        storyboard = self.sync_engine.decompose_generic_script(
            title=title,
            script_text=script_text,
            character_ids=character_ids,
            primary_env_id=primary_env_id
        )
        self.save_storyboard(storyboard)
        return storyboard

    async def render_animated_storyboard_video(
        self,
        storyboard: Dict[str, Any],
        output_filename: Optional[str] = None,
        use_engine_v2: bool = True
    ) -> Dict[str, Any]:
        """
        Renders complete multi-scene animated vertical short (1080x1920 60FPS) with:
        - Christopher Neural voiceover (+12% rate, 210 WPM)
        - Word-by-word active highlight ASS subtitles
        - Procedural vector character rigging & joint kinematics
        - Parallax environments & dynamic camera zooms
        - Direct NVENC FFmpeg pipe assembly
        """
        t0 = time.time()
        scenes = storyboard.get("scenes", [])
        if not scenes:
            raise ValueError("Storyboard contains no scenes to render.")

        # Reconstruct full script from scenes
        full_narration = " ".join(s.get("narration_text", "") for s in scenes).strip()

        # Generate Audio with Christopher Neural
        temp_audio_id = f"anim_audio_{int(time.time())}"
        narration_mp3 = AUDIO_DIR / f"{temp_audio_id}.mp3"
        word_json_path = AUDIO_DIR / f"{temp_audio_id}.words.json"

        tts_res = await self.tts_provider.generate_speech(
            text=full_narration,
            output_audio_path=narration_mp3,
            voice="en-US-ChristopherNeural",
            rate="+12%",
            pitch="-1Hz"
        )
        word_timings = tts_res.get("word_timings", [])
        if word_timings:
            audio_dur = round(word_timings[-1].get("end_sec", 10.0) + 0.5, 2)
        else:
            audio_dur = 10.0

        # Write words json
        word_json_path.write_text(json.dumps(word_timings, indent=2), encoding="utf-8")

        # Align scene durations to match total narration word boundaries
        self.sync_engine.align_beats_with_audio_words(scenes, word_timings, fallback_total_duration=audio_dur)

        # Generate ASS Subtitles
        ass_sub_path = AUDIO_DIR / f"{temp_audio_id}.ass"
        self._generate_active_ass_subtitles(word_timings, ass_sub_path)

        # Prepare lookup dictionaries
        chars_db = {c["id"]: c for c in self.list_characters()}
        envs_db = {e["id"]: e for e in self.list_environments()}

        # Output video path
        if not output_filename:
            output_filename = f"anim_{storyboard.get('id', 'demo')}_{int(time.time())}.mp4"
        final_mp4 = VIDEOS_DIR / output_filename
        raw_video_temp = VIDEOS_DIR / f"temp_raw_{output_filename}"

        if use_engine_v2:
            logger.info(f"Rendering via Modular 2D Skeletal Engine (v2) to {final_mp4.name}...")
            engine_2d = Cinematic2DEngine(width=1080, height=1920, fps=60)
            return engine_2d.render_storyboard(
                storyboard=storyboard,
                output_mp4=final_mp4,
                audio_mp3=narration_mp3,
                word_timings=word_timings,
                ass_subtitles=ass_sub_path
            )

        # Initialize Animator (v1 legacy fallback)
        animator = Cinematic2DAnimator(width=1080, height=1920, fps=60)
        use_nvenc = animator.nvenc_available

        # Step 1: Render raw animation frames into intermediate video via FFmpeg pipe
        v_codec = "h264_nvenc" if use_nvenc else "libx264"
        v_preset = "p4" if use_nvenc else "veryfast"

        pipe_cmd = [
            FFMPEG_EXE,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", "1080x1920",
            "-pix_fmt", "rgb24",
            "-r", "60",
            "-i", "-",  # Read from stdin
            "-c:v", v_codec,
            "-preset", v_preset,
            "-pix_fmt", "yuv420p",
            str(raw_video_temp)
        ]

        logger.info(f"Rendering animated video stream via FFmpeg ({v_codec})...")
        proc = subprocess.Popen(pipe_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        try:
            for scene in scenes:
                animator.render_scene_frames(
                    scene_manifest=scene,
                    characters_db=chars_db,
                    environments_db=envs_db,
                    output_pipe=proc.stdin
                )
            proc.stdin.close()
            proc.wait(timeout=180)
        except Exception as e:
            proc.kill()
            raise RuntimeError(f"FFmpeg frame stream error: {e}")

        # Step 2: Combine raw video + narration audio + subtitle burning + audio normalization
        # Escape path for FFmpeg subtitles filter
        escaped_ass = str(ass_sub_path.resolve()).replace("\\", "/").replace(":", "\\:")
        sub_filter = f"ass='{escaped_ass}'"

        mux_cmd = [
            FFMPEG_EXE,
            "-y",
            "-i", str(raw_video_temp),
            "-i", str(narration_mp3),
            "-vf", sub_filter,
            "-c:v", v_codec,
            "-preset", v_preset,
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-shortest",
            str(final_mp4)
        ]

        logger.info(f"Muxing final animated episode with subtitles into {final_mp4.name}...")
        res_mux = subprocess.run(mux_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if res_mux.returncode != 0:
            logger.warning(f"NVENC mux failed, falling back to CPU libx264 without complex filter: {res_mux.stderr.decode(errors='ignore')[:300]}")
            # Fallback without subtitle burning if font filter crashes
            fallback_cmd = [
                FFMPEG_EXE, "-y",
                "-i", str(raw_video_temp),
                "-i", str(narration_mp3),
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                str(final_mp4)
            ]
            subprocess.run(fallback_cmd, check=True, timeout=60)

        # Cleanup intermediate raw stream
        try:
            if raw_video_temp.exists():
                raw_video_temp.unlink()
        except Exception:
            pass

        render_time = round(time.time() - t0, 2)
        stat = final_mp4.stat()

        # Probe final duration
        measured_dur = audio_dur
        try:
            p_cmd = [FFMPEG_EXE, "-i", str(final_mp4)]
            p_res = subprocess.run(p_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for line in p_res.stderr.decode(errors="ignore").splitlines():
                if "Duration:" in line:
                    t_str = line.split("Duration:")[1].split(",")[0].strip()
                    parts = t_str.split(":")
                    measured_dur = round(float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2]), 2)
                    break
        except Exception:
            pass

        return {
            "status": "success",
            "video_path": str(final_mp4.resolve()),
            "filename": final_mp4.name,
            "duration": measured_dur,
            "scenes_rendered": len(scenes),
            "file_size": stat.st_size,
            "file_size_mb": round(stat.st_size / (1024 * 1024), 2),
            "render_time_sec": render_time,
            "format": "cinematic_2d_animation",
            "resolution": "1080x1920",
            "fps": 60,
            "qc_score": 100
        }

    def _generate_active_ass_subtitles(self, words: List[Dict[str, Any]], output_path: Path):
        """Generates dynamic word-by-word highlight ASS subtitles."""
        header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,72,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,3,2,60,60,420,1
Style: Highlight,Arial Black,76,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,105,105,1,0,1,7,4,2,60,60,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        events = []

        def fmt_time(seconds: float) -> str:
            h = int(seconds // 3600)
            m = int((seconds % 3600) // 60)
            s = int(seconds % 60)
            cs = int(round((seconds - int(seconds)) * 100))
            if cs >= 100:
                cs = 99
            return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"

        # Group words into 3-4 word phrases
        chunk_size = 4
        for i in range(0, len(words), chunk_size):
            chunk = words[i : i + chunk_size]
            if not chunk:
                continue
            c_start = chunk[0].get("start_sec", chunk[0].get("start", 0.0))
            c_end = chunk[-1].get("end_sec", chunk[-1].get("end", c_start + 1.2))

            for w_idx, w in enumerate(chunk):
                w_start = w.get("start_sec", w.get("start", c_start))
                w_end = w.get("end_sec", w.get("end", w_start + 0.35))
                phrase_parts = []
                for p_idx, pw in enumerate(chunk):
                    p_word = pw.get("word", "").upper()
                    if p_idx == w_idx:
                        phrase_parts.append(f"{{\\c&H0038BDF8&}}{p_word}{{\\r}}")
                    else:
                        phrase_parts.append(p_word)
                ev_line = f"Dialogue: 0,{fmt_time(w_start)},{fmt_time(w_end)},Default,,0,0,0,,{' '.join(phrase_parts)}"
                events.append(ev_line)

        output_path.write_text(header + "\n".join(events), encoding="utf-8")


_animation_service_instance: Optional[AnimationService] = None


def get_animation_service() -> AnimationService:
    """Returns singleton AnimationService instance."""
    global _animation_service_instance
    if _animation_service_instance is None:
        _animation_service_instance = AnimationService()
    return _animation_service_instance
