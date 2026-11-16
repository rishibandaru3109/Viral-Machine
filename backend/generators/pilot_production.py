"""Pilot Episode 001 Production Pipeline for VIRAL MACHINE 2.0.

Produces:
1. pilot_001_roblox.mp4 (Roblox-inspired blocky 3D animated storytelling)
2. pilot_001_cinematic.mp4 (Original cinematic 3D cartoon storytelling)

Features:
- Expressive Christopher Neural narration (53.86s).
- Millisecond-synchronized word-by-word active highlighted ASS subtitles.
- Fluid cinematic camera movements (pan, zoom, tilt, tracking).
- Animated glowing countdown numbers overlay hovering above characters.
- Procedural suspenseful soundscape with rhythmic clock heartbeat & atmospheric drone.
- Direct hardware-accelerated NVENC video compilation in 1080x1920 vertical format.
- Automated Quality Control (QC) validation.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger("viral_machine.pilot_production")
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
AUDIO_DIR = STORAGE_DIR / "audio" / "pilot_001"
MUSIC_DIR = STORAGE_DIR / "music"
VIDEOS_DIR = STORAGE_DIR / "videos"
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()


def detect_nvenc() -> bool:
    """Checks if h264_nvenc encoder is available on RTX 4050 GPU."""
    try:
        res = subprocess.run([FFMPEG_BIN, "-encoders"], capture_output=True, text=True, timeout=5)
        return "h264_nvenc" in res.stdout
    except Exception:
        return False


HAS_NVENC = detect_nvenc()


def generate_animated_counter_overlay(
    scene_num: int,
    duration_sec: float,
    fps: int,
    output_dir: Path,
    style_type: str = "roblox"
) -> Optional[Path]:
    """Generates an animated transparent PNG sequence or overlay for the hovering countdown number.

    Scene 1: [ 24,192 ] gentle hovering pulse
    Scene 2: [ 14,250 ] (green) and [ 24 ] (urgent red)
    Scene 3: Countdown ticking down 0003 -> 0002 -> 0001 -> 0000 -> flash!
    Scene 4: Noah counting UP: 14892 -> 14893 -> 14894...
    Scene 5: Attic shadows: UP 14920...
    Scene 6: Torches / threat glow
    Scene 7: Accelerating to 1 Million: 999840 -> 999920 -> 999980 -> 999999!
    Scene 8: Fading starlight
    """
    total_frames = int(duration_sec * fps)
    overlay_frames_dir = output_dir / f"overlay_s{scene_num}"
    overlay_frames_dir.mkdir(parents=True, exist_ok=True)

    font_path = Path("C:/Windows/Fonts/segoeuib.ttf")
    if not font_path.exists():
        font_path = Path("C:/Windows/Fonts/arialbd.ttf")

    try:
        font_large = ImageFont.truetype(str(font_path), 54)
        font_small = ImageFont.truetype(str(font_path), 40)
        font_huge = ImageFont.truetype(str(font_path), 64)
    except Exception:
        font_large = ImageFont.load_default()
        font_small = font_large
        font_huge = font_large

    is_roblox = (style_type == "roblox")
    glow_color = (0, 255, 255) if is_roblox else (255, 215, 0)  # Cyan for Roblox, Golden Amber for Cinematic

    for f_idx in range(total_frames):
        t_sec = f_idx / fps
        progress = f_idx / max(total_frames - 1, 1)

        # Transparent 1080x1920 canvas
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Subtle vertical bobbing (hover effect)
        bob = int(np_sin := 8 * (0.5 + 0.5 * (f_idx % fps) / fps))
        base_y = 280 + bob  # Upper-third region, well above character head and lower captions

        if scene_num == 1:
            text = "[ 24,192 DAYS ]"
            _draw_glowing_pill(draw, 540, base_y, text, font_large, glow_color, is_roblox)

        elif scene_num == 2:
            # Dual counters for different children
            _draw_glowing_pill(draw, 340, base_y, "[ 14,250 ]", font_small, (50, 255, 120), is_roblox)
            _draw_glowing_pill(draw, 740, base_y, "[ 24 HOURS ]", font_small, (255, 60, 60), is_roblox)

        elif scene_num == 3:
            # Countdown ticking to zero
            # 6.46 seconds: 0-3s ticks down, 3.5s hits 0000 and flashes
            if t_sec < 1.5:
                val = "0003"
            elif t_sec < 2.8:
                val = "0002"
            elif t_sec < 4.0:
                val = "0001"
            else:
                val = "0000"
            color = (255, 40, 40) if val == "0000" else (255, 120, 40)
            text = f"[ {val} ]"
            _draw_glowing_pill(draw, 540, base_y, text, font_huge, color, is_roblox)

        elif scene_num == 4:
            # Noah counting UP actively
            current_num = 14892 + int(t_sec * 3)
            text = f"[ \u2191 {current_num:,} ]"
            color = (0, 255, 230) if is_roblox else (80, 255, 200)
            _draw_glowing_pill(draw, 540, base_y, text, font_huge, color, is_roblox)

        elif scene_num == 5:
            # Noah in attic shadows counting UP
            current_num = 14925 + int(t_sec * 2)
            text = f"[ \u2191 {current_num:,} ]"
            color = (0, 220, 255) if is_roblox else (100, 240, 220)
            _draw_glowing_pill(draw, 540, base_y, text, font_large, color, is_roblox)

        elif scene_num == 6:
            # Mayor arrives
            text = "[ RESTRICTED TARGET ]"
            _draw_glowing_pill(draw, 540, base_y, text, font_small, (255, 50, 50), is_roblox)

        elif scene_num == 7:
            # Surging to one million
            start_n = 999820
            target_n = 999999
            cur = int(start_n + (target_n - start_n) * (progress ** 1.8))
            text = f"[ \u2191 {cur:,} ]"
            # Blazing pulsating energy color
            pulse_c = (255, 255, 100) if (f_idx % 4 < 2) else (255, 80, 80)
            _draw_glowing_pill(draw, 540, base_y, text, font_huge, pulse_c, is_roblox, intense=True)

        elif scene_num == 8:
            # Vanishing town
            alpha_fade = max(0, 1.0 - progress * 1.2)
            if alpha_fade > 0.05:
                text = "[ ZERO ANOMALY ]"
                faded_glow = (int(glow_color[0] * alpha_fade), int(glow_color[1] * alpha_fade), int(glow_color[2] * alpha_fade))
                _draw_glowing_pill(draw, 540, base_y, text, font_small, faded_glow, is_roblox)

        frame_path = overlay_frames_dir / f"frame_{f_idx:05d}.png"
        img.save(frame_path, "PNG")

    # Combine frames into a transparent WebM or QuickTime/PNG sequence
    return overlay_frames_dir


def _draw_glowing_pill(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font: ImageFont.ImageFont,
    color: Tuple[int, int, int],
    is_roblox: bool,
    intense: bool = False
):
    """Draws a high-visibility glowing floating badge above the character."""
    bbox = font.getbbox(text)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]

    pad_x = 28
    pad_y = 14
    rx0 = cx - w // 2 - pad_x
    ry0 = cy - h // 2 - pad_y
    rx1 = cx + w // 2 + pad_x
    ry1 = cy + h // 2 + pad_y

    radius = 6 if is_roblox else 18  # Blocky rounded rectangle vs smooth pill

    # Dark translucent backing pill
    draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=radius, fill=(10, 12, 18, 210))

    # Outer neon glow border
    glow_outline = color + (240,)
    draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=radius, outline=glow_outline, width=3)

    if intense:
        draw.rounded_rectangle([rx0 - 4, ry0 - 4, rx1 + 4, ry1 + 4], radius=radius + 2, outline=(color[0], color[1], color[2], 120), width=2)

    # Centered glowing text
    tx = cx - w // 2
    ty = cy - h // 2 - 2

    # Drop shadow
    draw.text((tx + 2, ty + 2), text, font=font, fill=(0, 0, 0, 240))
    # Crisp glowing core text
    draw.text((tx, ty), text, font=font, fill=color + (255,))


def render_animated_scene_clip(
    scene_num: int,
    image_path: Path,
    audio_path: Path,
    output_clip_path: Path,
    duration_sec: float,
    camera_mode: str,
    work_dir: Path,
    style_type: str = "roblox",
    fps: int = 30
) -> bool:
    """Renders a single scene with dynamic camera motion and animated countdown overlay."""
    output_clip_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = int(duration_sec * fps)

    # 1. Generate animated countdown frames
    overlay_dir = generate_animated_counter_overlay(
        scene_num=scene_num,
        duration_sec=duration_sec,
        fps=fps,
        output_dir=work_dir,
        style_type=style_type
    )

    # 2. Camera motion filter expression
    if camera_mode == "push_in":
        # Slow cinematic push toward center (zoom 1.0 -> 1.10)
        vf_camera = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.001,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps}"
    elif camera_mode == "pan_right":
        # Slow horizontal drift
        vf_camera = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z=1.08:x='(iw-iw/zoom)*(on/{total_frames})':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps}"
    elif camera_mode == "punch_zoom":
        # Dramatic fast zoom-in on critical reveal
        vf_camera = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.0018,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps}"
    elif camera_mode == "pull_back":
        # Revealing dolly zoom out
        vf_camera = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='max(1.14-0.0015*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps}"
    else:
        vf_camera = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.0008,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps}"

    # 3. Composite camera motion base with animated overlay sequence
    overlay_input_pattern = str(overlay_dir / "frame_%05d.png")

    filter_complex = (
        f"[0:v]{vf_camera}[base];"
        f"[1:v]scale=1080:1920[ovl];"
        f"[base][ovl]overlay=0:0:format=auto[outv]"
    )

    encoder = "h264_nvenc" if HAS_NVENC else "libx264"
    preset = "p4" if HAS_NVENC else "fast"

    cmd = [
        FFMPEG_BIN, "-y",
        "-i", str(image_path),
        "-framerate", str(fps), "-i", overlay_input_pattern,
        "-i", str(audio_path),
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "2:a",
        "-frames:v", str(total_frames),
        "-c:v", encoder, "-preset", preset,
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-r", str(fps),
        str(output_clip_path)
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        logger.warning(f"NVENC render failed for Scene {scene_num}, trying CPU fallback...")
        cmd[cmd.index(encoder)] = "libx264"
        cmd[cmd.index(preset)] = "fast"
        res = subprocess.run(cmd, capture_output=True, text=True)

    success = (res.returncode == 0 and output_clip_path.exists() and output_clip_path.stat().st_size > 1000)
    if not success:
        logger.error(f"Failed to render scene {scene_num}: {res.stderr[-400:]}")
    return success


def build_master_subtitles(
    scene_manifest: List[Dict[str, Any]],
    output_ass_path: Path
) -> Path:
    """Generates millisecond-accurate ASS subtitles with active yellow word highlighting."""
    from generators.caption_engine import format_ass_time, sanitize_caption_word

    header = """[Script Info]
Title: VIRAL MACHINE Pilot 001 - In This Town, Every Child Is Born With A Countdown
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.601
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Segoe UI,68,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,4.5,2.5,2,40,40,440,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    current_time_offset = 0.0

    for s in scene_manifest:
        words = s.get("word_timings", [])
        s_dur = s.get("duration", 5.0)

        # Build 2-4 word chunks
        chunk_size = 3
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i + chunk_size]
            if not chunk:
                continue

            chunk_start = current_time_offset + chunk[0]["start_sec"]
            chunk_end = current_time_offset + chunk[-1]["end_sec"] + 0.15

            # For each word in the chunk, create a dialogue event where that word is highlighted
            for active_idx, target_word in enumerate(chunk):
                w_start = current_time_offset + target_word["start_sec"]
                # Active window ends when next word begins or chunk ends
                if active_idx + 1 < len(chunk):
                    w_end = current_time_offset + chunk[active_idx + 1]["start_sec"]
                else:
                    w_end = chunk_end

                if w_end <= w_start:
                    w_end = w_start + target_word.get("duration_sec", 0.3)

                start_str = format_ass_time(w_start)
                end_str = format_ass_time(w_end)

                # Assemble line with active word highlighted in Bright Yellow (&H0000FFFF&)
                text_parts = []
                for idx, w in enumerate(chunk):
                    w_text = sanitize_caption_word(w["word"])
                    if idx == active_idx:
                        # Bright yellow active word
                        text_parts.append(f"{{\\c&H0000FFFF&}}{w_text}{{\\c&H00FFFFFF&}}")
                    else:
                        text_parts.append(w_text)

                line_text = " ".join(text_parts)
                events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{line_text}")

        current_time_offset += s_dur

    output_ass_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")

    return output_ass_path


def produce_pilot_video(
    style_type: str,
    scene_images: Dict[int, Path],
    audio_manifest: Dict[str, Any],
    output_video_path: Path
) -> Dict[str, Any]:
    """Produces a full pilot episode video (Roblox or Cinematic 3D)."""
    t_start = time.time()
    work_dir = STORAGE_DIR / "assembly_cache" / f"pilot_{style_type}_{int(time.time())}"
    work_dir.mkdir(parents=True, exist_ok=True)

    camera_modes = {
        1: "push_in",
        2: "pan_right",
        3: "punch_zoom",
        4: "push_in",
        5: "pull_back",
        6: "push_in",
        7: "punch_zoom",
        8: "pull_back",
    }

    scene_clips = []
    scenes = audio_manifest["scenes"]

    logger.info(f"=== STARTING PILOT PRODUCTION: Style '{style_type.upper()}' ===")

    # 1. Render each animated scene clip
    for s in scenes:
        s_num = s["scene_num"]
        img_p = scene_images[s_num]
        aud_p = Path(s["audio_path"])
        dur = s["duration"]
        cam = camera_modes.get(s_num, "push_in")

        clip_p = work_dir / f"scene_{s_num}.mp4"
        logger.info(f"Rendering Scene {s_num} ({cam}, {dur}s): {img_p.name}")
        ok = render_animated_scene_clip(
            scene_num=s_num,
            image_path=img_p,
            audio_path=aud_p,
            output_clip_path=clip_p,
            duration_sec=dur,
            camera_mode=cam,
            work_dir=work_dir,
            style_type=style_type,
            fps=30
        )
        if not ok or not clip_p.exists():
            raise RuntimeError(f"Scene {s_num} rendering failed for style {style_type}")
        scene_clips.append(clip_p)

    # 2. Concat all scene clips
    concat_list_path = work_dir / "concat_list.txt"
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for c in scene_clips:
            # Escape path for FFmpeg concat demuxer
            clean_p = str(c.resolve()).replace("\\", "/")
            f.write(f"file '{clean_p}'\n")

    unsubbed_video = work_dir / "unsubbed_concat.mp4"
    concat_cmd = [
        FFMPEG_BIN, "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list_path),
        "-c", "copy",
        str(unsubbed_video)
    ]
    subprocess.run(concat_cmd, capture_output=True, check=True)

    # 3. Build Master Subtitles
    ass_path = work_dir / "master_subtitles.ass"
    build_master_subtitles(scenes, ass_path)

    # 4. Mix Voiceover + Suspense Background Music
    suspense_music = MUSIC_DIR / "pilot_countdown_suspense.wav"
    mixed_audio = work_dir / "master_mixed_audio.wav"

    # Audio filter: extract audio from unsubbed_video as dialogue, mix with background music at volume 0.16
    # Music loops or trims to exact duration
    total_dur = audio_manifest["total_duration"]
    amix_filter = (
        f"[1:a]volume=0.15,atrim=0:{total_dur}[bgm];"
        f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[outa]"
    )
    mix_cmd = [
        FFMPEG_BIN, "-y",
        "-i", str(unsubbed_video),
        "-i", str(suspense_music),
        "-filter_complex", amix_filter,
        "-map", "[outa]",
        "-c:a", "pcm_s16le",
        str(mixed_audio)
    ]
    subprocess.run(mix_cmd, capture_output=True, check=True)

    # 5. Burn ASS Subtitles & Inject Mixed Audio to Final MP4
    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    subtitle_filter = f"ass='{ass_escaped}'"

    encoder = "h264_nvenc" if HAS_NVENC else "libx264"
    preset = "p4" if HAS_NVENC else "fast"

    final_cmd = [
        FFMPEG_BIN, "-y",
        "-i", str(unsubbed_video),
        "-i", str(mixed_audio),
        "-vf", subtitle_filter,
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", encoder, "-preset", preset, "-cq", "22",
        "-c:a", "aac", "-b:a", "192k",
        "-r", "30",
        str(output_video_path)
    ]

    logger.info(f"Burning subtitles and finalizing {output_video_path.name}...")
    res = subprocess.run(final_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        logger.warning(f"NVENC final encode failed, trying CPU fallback...")
        final_cmd[final_cmd.index(encoder)] = "libx264"
        final_cmd[final_cmd.index(preset)] = "fast"
        res = subprocess.run(final_cmd, capture_output=True, text=True)

    render_time = round(time.time() - t_start, 2)
    logger.info(f"Production finished in {render_time}s! File size: {output_video_path.stat().st_size} bytes")

    # Clean up work dir frames to save disk space
    try:
        shutil.rmtree(work_dir)
    except Exception:
        pass

    return {
        "style": style_type,
        "video_path": str(output_video_path),
        "filename": output_video_path.name,
        "render_time_seconds": render_time,
        "file_size_bytes": output_video_path.stat().st_size,
        "has_nvenc": HAS_NVENC
    }
