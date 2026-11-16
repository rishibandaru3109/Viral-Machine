"""Video Assembly Engine for VIRAL MACHINE 0.2.0.

Assembles scene visual assets, background footage, narration audio, background music,
and synchronized viral captions into vertical 9:16 MP4 videos.
Supports Background Footage, AI Visuals, Hybrid, and Automatic modes.
"""

from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import subprocess
from typing import Any, Dict, List, Optional
from uuid import uuid4

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from moviepy.audio.fx import AudioFadeIn, AudioFadeOut, AudioNormalize, MultiplyVolume
from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    concatenate_audioclips,
    concatenate_videoclips,
)

from .ambient_music import ensure_ambient_library
from .footage import get_footage_engine
from .caption_engine import generate_ass_subtitles, estimate_word_timings, validate_ass_file

logger = logging.getLogger("viral_machine.assembly")


class AssemblyEngine:
    """Orchestrates video rendering, caption burning, footage integration, and MP4 export."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage")
        self.videos_dir = self.storage_dir / "videos"
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        # Ensure ambient music tracks are available
        self.ambient_tracks = ensure_ambient_library(self.storage_dir)

    def _get_caption_font(self, size: int = 46) -> Any:
        """Loads a high-visibility bold system font with graceful fallback."""
        candidates = [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
        for f in candidates:
            p = Path(f)
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), size)
                except Exception:
                    pass
        return ImageFont.load_default()

    def burn_captions_on_image(
        self,
        base_image_path: Path,
        caption_text: str,
        output_image_path: Path,
        niche: str = "horror",
        width: int = 1080,
        height: int = 1920,
    ) -> Path:
        """Renders high-visibility viral styled captions on the lower-third retention zone."""
        output_image_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            img = Image.open(base_image_path).convert("RGB")
            if img.size != (width, height):
                img = img.resize((width, height), Image.Resampling.LANCZOS)
        except Exception:
            img = Image.new("RGB", (width, height), color=(15, 15, 20))

        draw = ImageDraw.Draw(img)
        font = self._get_caption_font(46)

        clean_text = caption_text.replace("\n", " ").strip()
        words = clean_text.split()
        lines: List[str] = []
        current_line: List[str] = []

        for word in words:
            current_line.append(word)
            if len(" ".join(current_line)) > 20:
                lines.append(" ".join(current_line))
                current_line = []
        if current_line:
            lines.append(" ".join(current_line))

        lines = lines[:4]

        line_height = 62
        measured_widths = []
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            measured_widths.append(bbox[2] - bbox[0])

        max_text_width = max(measured_widths) if measured_widths else 300
        total_block_height = len(lines) * line_height

        center_y = int(height * 0.72)
        start_y = center_y - (total_block_height // 2)

        niche_accents = {
            "horror": (239, 68, 68),
            "drama": (168, 85, 247),
            "brainrot": (34, 197, 94),
            "facts": (245, 158, 11),
            "urban_legends": (239, 68, 68),
            "paradoxes": (59, 130, 246),
            "cooking": (249, 115, 22),
        }
        accent_color = niche_accents.get(niche.lower(), (245, 158, 11))

        pad_x = 45
        pad_y = 22
        card_w = min(width - 120, max_text_width + (pad_x * 2))
        card_x1 = (width - card_w) // 2
        card_x2 = card_x1 + card_w
        card_y1 = start_y - pad_y
        card_y2 = start_y + total_block_height + pad_y

        draw.rounded_rectangle(
            [(card_x1, card_y1), (card_x2, card_y2)],
            radius=20,
            fill=(10, 10, 16),
            outline=accent_color,
            width=3,
        )

        curr_y = start_y
        for idx, line in enumerate(lines):
            line_w = measured_widths[idx]
            line_x = (width - line_w) // 2
            text_color = (255, 230, 20) if idx == 0 else (255, 255, 255)
            draw.text(
                (line_x, curr_y),
                line,
                fill=text_color,
                font=font,
                stroke_width=2,
                stroke_fill=(0, 0, 0),
            )
            curr_y += line_height

        img.save(output_image_path, "PNG")
        return output_image_path

    def burn_captions_on_transparent(
        self,
        caption_text: str,
        output_image_path: Path,
        niche: str = "horror",
        width: int = 1080,
        height: int = 1920,
    ) -> Path:
        """Renders high-visibility viral styled captions on a transparent RGBA canvas."""
        output_image_path.parent.mkdir(parents=True, exist_ok=True)
        img = Image.new("RGBA", (width, height), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = self._get_caption_font(46)

        clean_text = caption_text.replace("\n", " ").strip()
        words = clean_text.split()
        lines: List[str] = []
        current_line: List[str] = []

        for word in words:
            current_line.append(word)
            if len(" ".join(current_line)) > 20:
                lines.append(" ".join(current_line))
                current_line = []
        if current_line:
            lines.append(" ".join(current_line))

        lines = lines[:4]

        line_height = 62
        measured_widths = []
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            measured_widths.append(bbox[2] - bbox[0])

        max_text_width = max(measured_widths) if measured_widths else 300
        total_block_height = len(lines) * line_height

        center_y = int(height * 0.72)
        start_y = center_y - (total_block_height // 2)

        niche_accents = {
            "horror": (239, 68, 68),
            "drama": (168, 85, 247),
            "brainrot": (34, 197, 94),
            "facts": (245, 158, 11),
            "urban_legends": (239, 68, 68),
            "paradoxes": (59, 130, 246),
            "cooking": (249, 115, 22),
        }
        accent_color = niche_accents.get(niche.lower(), (245, 158, 11))

        pad_x = 45
        pad_y = 22
        card_w = min(width - 120, max_text_width + (pad_x * 2))
        card_x1 = (width - card_w) // 2
        card_x2 = card_x1 + card_w
        card_y1 = start_y - pad_y
        card_y2 = start_y + total_block_height + pad_y

        # Draw semi-translucent dark card with crisp border
        draw.rounded_rectangle(
            [(card_x1, card_y1), (card_x2, card_y2)],
            radius=20,
            fill=(10, 10, 16, 235),
            outline=accent_color + (255,),
            width=3,
        )

        curr_y = start_y
        for idx, line in enumerate(lines):
            line_w = measured_widths[idx]
            line_x = (width - line_w) // 2
            text_color = (255, 230, 20, 255) if idx == 0 else (255, 255, 255, 255)
            draw.text(
                (line_x, curr_y),
                line,
                fill=text_color,
                font=font,
                stroke_width=2,
                stroke_fill=(0, 0, 0, 255),
            )
            curr_y += line_height

        img.save(output_image_path, "PNG")
        return output_image_path

    def burn_ass_subtitles_to_video(
        self,
        input_video_path: Path,
        ass_path: Path,
        output_video_path: Path,
    ) -> bool:
        """Burns dynamic ASS word-by-word highlighted subtitles onto video using FFmpeg

        with NVENC hardware acceleration and automatic CPU fallback.
        """
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        clean_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")

        # 1. Try NVIDIA NVENC hardware acceleration (RTX 4050)
        nvenc_cmd = [
            ffmpeg_bin, "-y",
            "-i", str(input_video_path),
            "-vf", f"ass='{clean_ass}'",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "22",
            "-c:a", "copy",
            str(output_video_path),
        ]
        res = subprocess.run(nvenc_cmd, capture_output=True, text=True)
        if res.returncode == 0 and output_video_path.exists() and output_video_path.stat().st_size > 0:
            logger.info("Burned dynamic ASS subtitles with NVENC hardware acceleration.")
            return True

        logger.warning(
            f"NVENC subtitle burn failed or unsupported, falling back to libx264 CPU encoding: {res.stderr[:200]}"
        )
        # 2. Fallback to CPU libx264 encoding
        cpu_cmd = [
            ffmpeg_bin, "-y",
            "-i", str(input_video_path),
            "-vf", f"ass='{clean_ass}'",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "copy",
            str(output_video_path),
        ]
        res_cpu = subprocess.run(cpu_cmd, capture_output=True, text=True)
        if res_cpu.returncode == 0 and output_video_path.exists() and output_video_path.stat().st_size > 0:
            logger.info("Burned dynamic ASS subtitles with CPU libx264 encoding.")
            return True

        logger.error(f"FFmpeg ASS subtitle burn failed: {res_cpu.stderr[:300]}")
        return False

    async def assemble_video(
        self,
        script_id: str,
        niche: str,
        title: str,
        scene_visuals: List[Dict[str, Any]],
        scene_audios: List[Dict[str, Any]],
        output_filename: Optional[str] = None,
        include_music: bool = True,
        music_volume: float = 0.12,
        target_width: int = 1080,
        target_height: int = 1920,
        visual_mode: str = "background_footage",
        footage_category: Optional[str] = None,
        use_dynamic_captions: bool = True,
        caption_accent_color: str = "yellow",
        pacing_profile: str = "storytelling",
    ) -> Dict[str, Any]:
        """Combines visuals or footage, narration, music and captions into vertical MP4."""
        video_id = output_filename or f"video_{script_id}_{uuid4().hex[:8]}"
        final_mp4_path = self.videos_dir / f"{video_id}.mp4"

        # Temporary captions directory
        caption_dir = self.storage_dir / "images" / script_id / "captioned"
        caption_dir.mkdir(parents=True, exist_ok=True)

        num_segments = len(scene_audios)
        if num_segments == 0:
            raise ValueError("No audio segments provided for video assembly.")

        # Load narration audio clips and calculate durations
        audio_clips: List[Optional[AudioFileClip]] = []
        scene_durations: List[float] = []
        total_duration = 0.0

        for aud in scene_audios:
            audio_path = Path(aud.get("audio_path", ""))
            if audio_path.exists() and audio_path.stat().st_size > 500:
                a_clip = AudioFileClip(str(audio_path)).with_effects([AudioNormalize()])
                dur = max(a_clip.duration, 1.5)
            else:
                a_clip = None
                dur = aud.get("duration", 2.5)
            audio_clips.append(a_clip)
            scene_durations.append(dur)
            total_duration += dur

        # --- DYNAMIC WORD-BY-WORD CAPTIONS ALIGNMENT ---
        all_words: List[Dict[str, Any]] = []
        accum_t = 0.0
        for i in range(num_segments):
            dur = scene_durations[i]
            s_words = scene_audios[i].get("word_timings") or scene_audios[i].get("words") or []
            if s_words:
                for w in s_words:
                    w_start = w.get("start_sec", 0.0)
                    w_end = w.get("end_sec", w_start + 0.3)
                    w_dur = w.get("duration_sec", w_end - w_start)
                    all_words.append({
                        "word": w.get("word") or w.get("text", ""),
                        "start_sec": round(accum_t + w_start, 3),
                        "end_sec": round(accum_t + w_end, 3),
                        "duration_sec": round(w_dur, 3),
                    })
            else:
                # Fallback: interpolate word timestamps across scene duration
                narration_text = scene_audios[i].get("narration", "")
                est = estimate_word_timings(
                    narration=narration_text,
                    scene_start_sec=accum_t,
                    scene_duration_sec=dur,
                )
                all_words.extend(est)
            accum_t += dur

        ass_path: Optional[Path] = None
        if use_dynamic_captions and all_words:
            ass_file = caption_dir / f"{video_id}_dynamic_captions.ass"
            generate_ass_subtitles(
                words=all_words,
                output_path=ass_file,
                font_name="Impact",
                font_size=84,
                accent_color=caption_accent_color,
                margin_v=420,
                play_res_x=target_width,
                play_res_y=target_height,
            )
            if ass_file.exists() and validate_ass_file(ass_file).get("valid"):
                ass_path = ass_file
                logger.info(f"Prepared dynamic ASS subtitles with {len(all_words)} words: {ass_path.name}")

        # Track metadata for video record
        footage_used = False
        footage_category_used = None
        footage_source_file = None
        visual_mode_used = visual_mode

        # Determine assembly strategy:
        # Check if background footage is requested and available
        footage_engine = get_footage_engine()
        prepared_footage = None
        remote_footage_meta = None

        # Calibrate visual segment interval based on pacing profile (5-8 seconds)
        if pacing_profile in ["high_energy", "fast-paced"]:
            target_segment_dur = 5.5
        elif pacing_profile in ["suspense", "suspenseful"]:
            target_segment_dur = 7.0
        else:
            target_segment_dur = 6.5

        if visual_mode == "remote_footage":
            from generators.remote_footage import get_remote_footage_manager
            remote_mgr = get_remote_footage_manager()
            target_cat = footage_category or footage_engine.get_category_for_niche(niche)
            remote_res = await remote_mgr.acquire_footage_for_production(
                category=target_cat,
                niche=niche,
                required_duration=total_duration,
                job_id=video_id,
                target_width=target_width,
                target_height=target_height,
            )
            if remote_res is not None:
                prepared_footage = {
                    "clip": remote_res["clip"],
                    "parent_clips": remote_res["parent_clips"],
                    "category": remote_res["category"],
                    "source_file": remote_res.get("source_title") or remote_res.get("source_id"),
                    "source_path": remote_res.get("source_id"),
                    "duration": total_duration,
                    "width": target_width,
                    "height": target_height,
                }
                remote_footage_meta = remote_res
            else:
                logger.warning(f"Remote footage acquisition failed for category '{target_cat}', falling back to local library.")
                prepared_footage = footage_engine.prepare_paced_background_clip(
                    niche=niche,
                    required_duration=total_duration,
                    target_segment_duration=target_segment_dur,
                    category_override=footage_category,
                    target_width=target_width,
                    target_height=target_height,
                )
        elif visual_mode in ["background_footage", "auto", "hybrid"]:
            prepared_footage = footage_engine.prepare_paced_background_clip(
                niche=niche,
                required_duration=total_duration,
                target_segment_duration=target_segment_dur,
                category_override=footage_category,
                target_width=target_width,
                target_height=target_height,
            )

            # If local footage is not available, check Remote Footage Library for an AUTHORIZED source
            if prepared_footage is None:
                from generators.remote_footage import get_remote_footage_manager
                remote_mgr = get_remote_footage_manager()
                target_cat = footage_category or footage_engine.get_category_for_niche(niche)
                remote_res = await remote_mgr.acquire_footage_for_production(
                    category=target_cat,
                    niche=niche,
                    required_duration=total_duration,
                    job_id=video_id,
                    target_width=target_width,
                    target_height=target_height,
                )
                if remote_res is not None:
                    prepared_footage = {
                        "clip": remote_res["clip"],
                        "parent_clips": remote_res["parent_clips"],
                        "category": remote_res["category"],
                        "source_file": remote_res.get("source_title") or remote_res.get("source_id"),
                        "source_path": remote_res.get("source_id"),
                        "duration": total_duration,
                        "width": target_width,
                        "height": target_height,
                    }
                    remote_footage_meta = remote_res

        clips_to_close: List[Any] = []
        final_video = None
        if prepared_footage is not None:
            clips_to_close.extend(prepared_footage.get("parent_clips", []))

        try:
            if prepared_footage is not None and visual_mode in ["background_footage", "auto"]:
                # --- STRATEGY 1: CONTINUOUS BACKGROUND FOOTAGE + OVERLAY CAPTIONS ---
                logger.info(
                    f"Assembling video with background footage from category '{prepared_footage['category']}'"
                )
                bg_clip = prepared_footage["clip"]
                clips_to_close.append(bg_clip)

                footage_used = True
                footage_category_used = prepared_footage["category"]
                footage_source_file = prepared_footage["source_file"]
                visual_mode_used = "background_footage"

                # Combine voiceover audio track
                valid_audios = [a for a in audio_clips if a is not None]
                if valid_audios:
                    narration_audio = concatenate_audioclips(valid_audios)
                    clips_to_close.append(narration_audio)
                    bg_clip = bg_clip.with_audio(narration_audio)

                if ass_path is not None:
                    # Dynamic ASS captions will be burned via FFmpeg on clean footage
                    final_video = bg_clip.with_duration(total_duration)
                    clips_to_close.append(final_video)
                else:
                    # Fallback to static transparent overlay cards
                    overlay_clips = []
                    curr_start = 0.0
                    for i in range(num_segments):
                        dur = scene_durations[i]
                        narration = scene_audios[i].get("narration", "")
                        caption_png = caption_dir / f"overlay_{i}.png"
                        self.burn_captions_on_transparent(
                            caption_text=narration,
                            output_image_path=caption_png,
                            niche=niche,
                            width=target_width,
                            height=target_height,
                        )
                        o_clip = ImageClip(str(caption_png)).with_duration(dur).with_start(curr_start)
                        overlay_clips.append(o_clip)
                        clips_to_close.append(o_clip)
                        curr_start += dur

                    final_video = CompositeVideoClip(
                        [bg_clip, *overlay_clips],
                        size=(target_width, target_height),
                    )
                    clips_to_close.append(final_video)

            elif prepared_footage is not None and visual_mode == "hybrid":
                # --- STRATEGY 2: HYBRID (FOOTAGE HOOK + ALTERNATING SCENES) ---
                logger.info("Assembling video in HYBRID mode (alternating footage and visuals)")
                footage_used = True
                footage_category_used = prepared_footage["category"]
                footage_source_file = prepared_footage["source_file"]
                visual_mode_used = "hybrid"

                hybrid_clips = []
                curr_footage_start = 0.0
                bg_clip = prepared_footage["clip"]
                clips_to_close.append(bg_clip)

                for i in range(num_segments):
                    dur = scene_durations[i]
                    aud_clip = audio_clips[i]
                    narration = scene_audios[i].get("narration", "")

                    use_footage_for_scene = (i % 2 == 0) or (i >= len(scene_visuals))

                    if use_footage_for_scene:
                        f_slice = bg_clip.subclipped(curr_footage_start, curr_footage_start + dur)
                        curr_footage_start += dur

                        if ass_path is not None:
                            scene_comp = f_slice
                        else:
                            caption_png = caption_dir / f"overlay_{i}.png"
                            self.burn_captions_on_transparent(
                                caption_text=narration,
                                output_image_path=caption_png,
                                niche=niche,
                                width=target_width,
                                height=target_height,
                            )
                            o_clip = ImageClip(str(caption_png)).with_duration(dur)
                            clips_to_close.append(o_clip)
                            scene_comp = CompositeVideoClip([f_slice, o_clip], size=(target_width, target_height))
                    else:
                        vis = scene_visuals[i] if i < len(scene_visuals) else {}
                        img_path = Path(vis.get("image_path", ""))
                        if not img_path.exists():
                            img = Image.new("RGB", (target_width, target_height), color=(20, 15, 30))
                            img.save(img_path)

                        if ass_path is not None:
                            scene_comp = ImageClip(str(img_path)).with_duration(dur)
                        else:
                            captioned_img = caption_dir / f"captioned_{i}.png"
                            self.burn_captions_on_image(
                                base_image_path=img_path,
                                caption_text=narration,
                                output_image_path=captioned_img,
                                niche=niche,
                                width=target_width,
                                height=target_height,
                            )
                            scene_comp = ImageClip(str(captioned_img)).with_duration(dur)

                    if aud_clip is not None:
                        scene_comp = scene_comp.with_audio(aud_clip)

                    hybrid_clips.append(scene_comp)
                    clips_to_close.append(scene_comp)

                final_video = concatenate_videoclips(hybrid_clips, method="compose")
                clips_to_close.append(final_video)

            else:
                # --- STRATEGY 3: SCENE VISUALS (AI / PROCEDURAL FALLBACK) ---
                if visual_mode == "background_footage":
                    logger.warning(
                        "Background footage requested, but no valid clips found in library. "
                        "Falling back gracefully to AI visuals / procedural renderer."
                    )
                visual_mode_used = "ai_visuals"
                scene_clips = []

                for i in range(num_segments):
                    dur = scene_durations[i]
                    aud_clip = audio_clips[i]
                    vis = scene_visuals[i] if i < len(scene_visuals) else {}
                    img_path = Path(vis.get("image_path", ""))
                    narration = scene_audios[i].get("narration", "") or vis.get("prompt", "")

                    if not img_path.exists():
                        img = Image.new("RGB", (target_width, target_height), color=(20, 15, 30))
                        img.save(img_path)

                    if ass_path is not None:
                        v_clip = ImageClip(str(img_path)).with_duration(dur)
                    else:
                        captioned_img = caption_dir / f"captioned_{i}.png"
                        self.burn_captions_on_image(
                            base_image_path=img_path,
                            caption_text=narration,
                            output_image_path=captioned_img,
                            niche=niche,
                            width=target_width,
                            height=target_height,
                        )
                        v_clip = ImageClip(str(captioned_img)).with_duration(dur)

                    if aud_clip is not None:
                        v_clip = v_clip.with_audio(aud_clip)

                    scene_clips.append(v_clip)
                    clips_to_close.append(v_clip)

                final_video = concatenate_videoclips(scene_clips, method="compose")
                clips_to_close.append(final_video)

            # --- AMBIENT BACKGROUND MUSIC MIXING ---
            if include_music and total_duration > 0 and final_video is not None:
                music_path = self.ambient_tracks.get(niche.lower()) or self.ambient_tracks.get("horror")
                if music_path and music_path.exists():
                    try:
                        music_clip = AudioFileClip(str(music_path))
                        clips_to_close.append(music_clip)
                        music_clip = music_clip.with_duration(total_duration)
                        music_ducked = music_clip.with_effects([
                            MultiplyVolume(music_volume),
                            AudioFadeIn(0.4),
                            AudioFadeOut(0.6),
                        ])
                        clips_to_close.append(music_ducked)

                        if final_video.audio is not None:
                            mixed_audio = CompositeAudioClip([final_video.audio, music_ducked])
                            clips_to_close.append(mixed_audio)
                            final_video = final_video.with_audio(mixed_audio)
                    except Exception as exc:
                        logger.warning(f"Could not mix background music ({exc}), proceeding with narration.")

            # --- EXPORT 9:16 MP4 (WITH DYNAMIC ASS CAPTION BURNING) ---
            if ass_path is not None:
                uncaptioned_mp4_path = caption_dir / f"base_{video_id}.mp4"
                logger.info(f"Rendering clean base video to {uncaptioned_mp4_path.name}...")
                final_video.write_videofile(
                    str(uncaptioned_mp4_path),
                    fps=24,
                    codec="libx264",
                    preset="ultrafast",
                    threads=4,
                    audio_codec="aac",
                    bitrate="4000k",
                    logger=None,
                )
                logger.info("Burning dynamic word-by-word ASS subtitles onto final MP4...")
                burned = self.burn_ass_subtitles_to_video(
                    input_video_path=uncaptioned_mp4_path,
                    ass_path=ass_path,
                    output_video_path=final_mp4_path,
                )
                if burned:
                    try:
                        uncaptioned_mp4_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                else:
                    if uncaptioned_mp4_path.exists():
                        os.replace(uncaptioned_mp4_path, final_mp4_path)
            else:
                logger.info(f"Rendering final video directly to {final_mp4_path.name}...")
                final_video.write_videofile(
                    str(final_mp4_path),
                    fps=24,
                    codec="libx264",
                    preset="ultrafast",
                    threads=4,
                    audio_codec="aac",
                    bitrate="4000k",
                    logger=None,
                )

        finally:
            # Cleanly close all MoviePy clip handles
            for clip in clips_to_close:
                try:
                    clip.close()
                except Exception:
                    pass
            for a in audio_clips:
                if a is not None:
                    try:
                        a.close()
                    except Exception:
                        pass
            if remote_footage_meta and remote_footage_meta.get("source_id"):
                try:
                    from generators.remote_footage import get_remote_footage_manager
                    get_remote_footage_manager().release_job_from_source(remote_footage_meta["source_id"], video_id)
                except Exception:
                    pass

        file_size = final_mp4_path.stat().st_size

        return {
            "video_id": video_id,
            "title": title,
            "niche": niche,
            "video_path": str(final_mp4_path),
            "filename": final_mp4_path.name,
            "duration": round(total_duration, 2),
            "file_size": file_size,
            "resolution": f"{target_width}x{target_height}",
            "visual_mode": visual_mode_used,
            "footage_used": footage_used,
            "footage_category": footage_category_used,
            "footage_source_file": footage_source_file,
            "remote_footage": remote_footage_meta,
            "captions_mode": "dynamic_word_level" if ass_path is not None else "static_overlay",
            "ass_subtitles_path": str(ass_path) if ass_path is not None else None,
            "words_count": len(all_words),
            "accent_color": caption_accent_color,
            "pacing_profile": pacing_profile,
            "playback_speed": 1.0,
            "segment_duration": prepared_footage.get("segment_duration", target_segment_dur) if prepared_footage else None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }


# Global engine instance
_GLOBAL_ASSEMBLY_ENGINE: Optional[AssemblyEngine] = None


def get_assembly_engine() -> AssemblyEngine:
    global _GLOBAL_ASSEMBLY_ENGINE
    if _GLOBAL_ASSEMBLY_ENGINE is None:
        _GLOBAL_ASSEMBLY_ENGINE = AssemblyEngine()
    return _GLOBAL_ASSEMBLY_ENGINE
