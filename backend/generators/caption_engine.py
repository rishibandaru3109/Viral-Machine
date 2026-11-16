"""Dynamic Synchronized Caption Engine for VIRAL MACHINE 0.2.0.

Generates high-retention, word-by-word highlighted ASS (Advanced SubStation Alpha)
subtitles synchronized with speech timestamps.
Features:
- Word-level active highlight (Default: Bright Yellow on White text).
- Smart chunking (2-4 words per display window) aligned with natural pauses.
- Lower-middle safe area placement (MarginV=420) avoiding TikTok/Shorts UI.
- Bold typography with deep black outlines and drop shadow.
- Graceful timestamp interpolation fallback when raw word boundaries are absent.
- 100% offline & ₹0 cost.
"""

from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger("viral_machine.captions")


# Color presets in ASS BGR format (&HAABBGGRR&)
CAPTION_COLORS: Dict[str, str] = {
    "yellow": "&H0000FFFF&",    # Bright Yellow (Default Shorts style)
    "green": "&H0000FF00&",     # Neon Green
    "cyan": "&H00FFFF00&",      # Electric Cyan
    "coral": "&H005080FF&",     # Hot Coral / Orange
    "magenta": "&H00FF00FF&",   # Vivid Magenta
    "white": "&H00FFFFFF&",     # Pure White
}


def format_ass_time(seconds: float) -> str:
    """Formats float seconds into ASS timestamp format: H:MM:SS.cs"""
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        s += 1
        cs -= 100
    if s >= 60:
        m += 1
        s -= 60
    if m >= 60:
        h += 1
        m -= 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def sanitize_caption_word(word: str) -> str:
    """Sanitizes text for safe ASS rendering, escaping or stripping control characters."""
    # Remove ASS control braces and backslashes
    clean = word.replace("{", "").replace("}", "").replace("\\", "")
    # Remove markdown asterisks or underscores
    clean = re.sub(r"[*_#`~]", "", clean).strip()
    return clean.upper()


def estimate_word_timings(
    narration: str,
    scene_start_sec: float,
    scene_duration_sec: float,
) -> List[Dict[str, Any]]:
    """Graceful fallback: interpolates word timestamps across scene duration when

    speech boundaries are unavailable.
    """
    raw_words = narration.split()
    if not raw_words:
        return []

    num_words = len(raw_words)
    # Give slightly more weight to words ending with punctuation
    weights = []
    for w in raw_words:
        clean_w = w.strip()
        if any(clean_w.endswith(p) for p in [".", "!", "?", ";", ":"]):
            weights.append(1.4)
        elif clean_w.endswith(","):
            weights.append(1.2)
        else:
            weights.append(1.0)

    total_weight = sum(weights)
    curr_t = scene_start_sec
    results = []

    for idx, (w, weight) in enumerate(zip(raw_words, weights)):
        w_dur = (weight / total_weight) * max(scene_duration_sec, 1.0)
        start_t = curr_t
        end_t = curr_t + w_dur
        results.append({
            "word": sanitize_caption_word(w),
            "start_sec": round(start_t, 3),
            "end_sec": round(end_t, 3),
            "duration_sec": round(w_dur, 3),
        })
        curr_t = end_t

    return results


def chunk_words_for_display(
    words: List[Dict[str, Any]],
    min_words: int = 2,
    max_words: int = 4,
) -> List[List[Dict[str, Any]]]:
    """Splits a sequence of timed words into readable 2-4 word visual chunks

    aligned with punctuation and natural sentence breaks.
    """
    chunks: List[List[Dict[str, Any]]] = []
    current_chunk: List[Dict[str, Any]] = []

    for w in words:
        current_chunk.append(w)
        text = str(w.get("word", "")).strip()

        # Check for sentence end or strong clause boundary
        is_sentence_end = any(text.endswith(p) for p in [".", "!", "?"])
        is_clause_break = any(text.endswith(p) for p in [",", ";", ":", "—", "-"])

        if is_sentence_end or (is_clause_break and len(current_chunk) >= min_words):
            chunks.append(current_chunk)
            current_chunk = []
        elif len(current_chunk) >= max_words:
            chunks.append(current_chunk)
            current_chunk = []

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def generate_ass_subtitles(
    words: List[Dict[str, Any]],
    output_path: Path,
    font_name: str = "Impact",
    font_size: int = 84,
    accent_color: str = "yellow",
    inactive_color: str = "white",
    outline_color_bgr: str = "&H00000000&",
    margin_v: int = 420,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
    max_chunk_words: int = 4,
) -> Path:
    """Generates an Advanced SubStation Alpha (.ass) subtitle file with word-by-word

    active accent highlighting.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    accent_bgr = CAPTION_COLORS.get(accent_color.lower(), CAPTION_COLORS["yellow"])
    inactive_bgr = CAPTION_COLORS.get(inactive_color.lower(), CAPTION_COLORS["white"])

    # Chunk words into natural display groups
    chunks = chunk_words_for_display(words, min_words=2, max_words=max_chunk_words)

    ass_header = f"""[Script Info]
Title: VIRAL MACHINE Dynamic Captions
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{inactive_bgr},&H000000FF,{outline_color_bgr},&H80000000,-1,0,0,0,100,100,0,0,1,6,3,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    dialogue_events: List[str] = []

    for c_idx, chunk in enumerate(chunks):
        if not chunk:
            continue

        chunk_start = chunk[0]["start_sec"]
        chunk_end = chunk[-1]["end_sec"]

        # Prevent gap between chunks
        if c_idx < len(chunks) - 1 and chunks[c_idx + 1]:
            next_start = chunks[c_idx + 1][0]["start_sec"]
            chunk_display_end = min(chunk_end + 0.12, next_start)
        else:
            chunk_display_end = chunk_end + 0.20

        # Generate a dialogue event for each word's active highlight window
        for w_idx, active_word in enumerate(chunk):
            w_start = active_word["start_sec"]

            # Highlight window lasts until next word starts, or until chunk ends
            if w_idx < len(chunk) - 1:
                w_end = chunk[w_idx + 1]["start_sec"]
            else:
                w_end = chunk_display_end

            # Guard against invalid durations
            if w_end <= w_start:
                w_end = w_start + 0.12

            # Render words: active word in accent color, inactive in base white
            rendered_words = []
            for j, w in enumerate(chunk):
                raw_text = sanitize_caption_word(str(w.get("word", "")))
                if not raw_text:
                    continue
                if j == w_idx:
                    # Highlighted currently spoken word
                    rendered_words.append(f"{{\\c{accent_bgr}}}{raw_text}{{\\r}}")
                else:
                    # Inactive word
                    rendered_words.append(raw_text)

            dialogue_text = " ".join(rendered_words)
            start_str = format_ass_time(w_start)
            end_str = format_ass_time(w_end)

            dialogue_events.append(
                f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{dialogue_text}"
            )

    full_ass_text = ass_header + "\n".join(dialogue_events) + "\n"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(full_ass_text)

    logger.info(
        f"Generated dynamic ASS subtitles: {output_path.name} "
        f"({len(dialogue_events)} dialogue events, {len(chunks)} chunks)"
    )
    return output_path


def validate_ass_file(ass_path: Path) -> Dict[str, Any]:
    """Inspects and validates an ASS subtitle file."""
    if not ass_path.exists():
        return {"valid": False, "error": "File does not exist"}

    with open(ass_path, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    dialogue_lines = [l for l in lines if l.startswith("Dialogue:")]

    return {
        "valid": len(dialogue_lines) > 0,
        "dialogue_events_count": len(dialogue_lines),
        "file_size": len(content),
        "path": str(ass_path),
    }
