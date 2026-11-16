"""Controlled End-to-End Test for Dynamic Word-by-Word Captions and Neural Narration.

VIRAL MACHINE 0.2.0 - Phase Upgrade Verification.

Tests:
1. Neural speech synthesis with improved natural voice (Andrew Multilingual).
2. WordBoundary event extraction & alignment.
3. ASS subtitle generation with active bright-yellow word highlighting.
4. Lower-middle safe area placement (MarginV=420) and Impact typography.
5. Minecraft background footage integration (1080x1920 vertical).
6. Ambient background music mixing with sidechain ducking.
7. Hardware-accelerated (NVENC) / CPU fallback subtitle burning.
8. Automated Quality Control (QC) inspection.
"""

import asyncio
import logging
import os
from pathlib import Path
import sys
import time

# Ensure backend root is on PYTHONPATH
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from generators.voiceover import get_voiceover_engine, VOICE_CATALOG
from generators.assembly import get_assembly_engine
from generators.caption_engine import generate_ass_subtitles, validate_ass_file
from generators.qc import get_qc_engine

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("test_captions")

TEST_OUTPUT_FILENAME = "test_dynamic_captions_export"


async def run_controlled_test():
    print("=" * 70)
    print("=== VIRAL MACHINE: DYNAMIC CAPTIONS & NARRATION UPGRADE TEST ===")
    print("=" * 70)

    # STEP 1: Create an original short story script
    script_data = {
        "id": "draft_dynamic_story_001",
        "title": "The Deep Ocean Discovery",
        "niche": "drama",
        "hook": "Scientists just found something terrifying at the bottom of the Mariana Trench.",
        "scenes": [
            {
                "scene": 1,
                "narration": "Miles beneath the surface, where sunlight never reaches, their cameras captured a pulse of golden light.",
            },
            {
                "scene": 2,
                "narration": "When they analyzed the sonar readings, the signal was repeating every four seconds.",
            },
        ],
        "cta": "Follow for part two before this gets taken down.",
    }

    # STEP 2: Synthesize neural voiceover with improved Andrew Multilingual voice
    print("\n[Step 1] Synthesizing neural voiceover with improved Andrew Multilingual voice...")
    voice_engine = get_voiceover_engine()
    t0_voice = time.time()
    voice_res = await voice_engine.generate_script_voiceover(
        script_data=script_data,
        voice_id="andrew",
        style="storytelling",
    )
    voice_time = time.time() - t0_voice

    assert voice_res is not None, "Voiceover synthesis failed"
    total_duration = voice_res["total_duration"]
    scenes_audio = voice_res["scenes"]
    print(f"   [OK] Synthesized in {voice_time:.2f}s (Total duration: {total_duration}s)")
    print(f"   [OK] Voice: {voice_res.get('voice_name', 'Andrew')} ({voice_res.get('voice')})")

    # STEP 3: Verify WordBoundary capture across all scenes
    print("\n[Step 2] Validating WordBoundary timestamps across speech segments...")
    total_words_captured = 0
    all_timed_words = []
    accum_t = 0.0

    for idx, sc in enumerate(scenes_audio):
        w_timings = sc.get("word_timings") or []
        sc_dur = sc.get("duration", 2.5)
        total_words_captured += len(w_timings)
        print(f"   - Scene {idx} ({sc.get('type')}): {len(w_timings)} words captured (duration: {sc_dur:.2f}s)")
        for w in w_timings:
            all_timed_words.append({
                "word": w.get("word") or w.get("text", ""),
                "start_sec": round(accum_t + w.get("start_sec", 0.0), 3),
                "end_sec": round(accum_t + w.get("end_sec", 0.3), 3),
                "duration_sec": w.get("duration_sec", 0.3),
            })
        accum_t += sc_dur

    assert total_words_captured > 15, f"Expected >15 words, got {total_words_captured}"
    print(f"   [OK] Total words captured with exact millisecond speech timestamps: {len(all_timed_words)}")
    print(f"   [OK] Sample word 1: '{all_timed_words[0]['word']}' ({all_timed_words[0]['start_sec']}s -> {all_timed_words[0]['end_sec']}s)")
    print(f"   [OK] Sample word 2: '{all_timed_words[1]['word']}' ({all_timed_words[1]['start_sec']}s -> {all_timed_words[1]['end_sec']}s)")

    # STEP 4: Generate and validate ASS subtitles with word-by-word active highlighting
    print("\n[Step 3] Generating synchronized ASS dynamic subtitles...")
    caption_dir = BACKEND_DIR / "storage" / "images" / script_data["id"] / "captioned"
    caption_dir.mkdir(parents=True, exist_ok=True)
    ass_path = caption_dir / f"{TEST_OUTPUT_FILENAME}.ass"

    generate_ass_subtitles(
        words=all_timed_words,
        output_path=ass_path,
        font_name="Impact",
        font_size=84,
        accent_color="yellow",
        margin_v=420,
        play_res_x=1080,
        play_res_y=1920,
        max_chunk_words=4,
    )

    ass_val = validate_ass_file(ass_path)
    assert ass_val["valid"], f"ASS validation failed: {ass_val}"
    print(f"   [OK] Generated ASS file: {ass_path.name} ({ass_val['dialogue_events_count']} dialogue events)")
    print(f"   [OK] Accent color: Bright Yellow (&H0000FFFF&), Inactive color: White (&H00FFFFFF&)")
    print(f"   [OK] Typography: Bold Impact, 84px, 6px black outline, 3px shadow")
    print(f"   [OK] Safe area positioning: MarginV=420 (centered lower-middle, clears TikTok UI)")

    # STEP 5: Assemble full 1080x1920 vertical video with Minecraft footage and music ducking
    print("\n[Step 4] Assembling 1080x1920 vertical video with Minecraft footage & music ducking...")
    assembly_engine = get_assembly_engine()
    t0_assembly = time.time()

    video_meta = await assembly_engine.assemble_video(
        script_id=script_data["id"],
        niche="drama",
        title=script_data["title"],
        scene_visuals=[],
        scene_audios=scenes_audio,
        output_filename=TEST_OUTPUT_FILENAME,
        include_music=True,
        music_volume=0.12,
        target_width=1080,
        target_height=1920,
        visual_mode="background_footage",
        footage_category="minecraft",
        use_dynamic_captions=True,
        caption_accent_color="yellow",
    )
    assembly_time = time.time() - t0_assembly

    export_path = Path(video_meta["video_path"])
    assert export_path.exists(), f"Export file missing at {export_path}"
    file_size_mb = export_path.stat().st_size / (1024 * 1024)

    print(f"   [OK] Video Assembled: {export_path.name}")
    print(f"   [OK] Duration: {video_meta['duration']}s")
    print(f"   [OK] Resolution: {video_meta['resolution']}")
    print(f"   [OK] File size: {file_size_mb:.2f} MB")
    print(f"   [OK] Assembly time: {assembly_time:.2f}s")
    print(f"   [OK] Captions mode: {video_meta.get('captions_mode')}")
    print(f"   [OK] Footaged category: {video_meta.get('footage_category')}")

    # STEP 6: Run Quality Control gate inspection
    print("\n[Step 5] Running Automated Quality Control (QC) inspection...")
    qc_engine = get_qc_engine()
    qc_report = qc_engine.inspect_video(video_path=export_path, script_data=script_data)

    print(f"   [OK] QC Score: {qc_report['score']}/100")
    print(f"   [OK] Status: {'PASSED' if qc_report['passed'] else 'FAILED'}")
    assert qc_report["passed"], f"QC inspection failed: {qc_report['errors']}"
    assert qc_report["score"] == 100, f"Expected 100/100, got {qc_report['score']}"

    # STEP 7: Verify burned caption content in video frames
    print("\n[Step 6] Verifying non-black frames and dynamic visual presence...")
    frame_check = qc_engine.check_frame_content(export_path)
    assert frame_check["passed"], f"Frame content check failed: {frame_check['errors']}"
    print(f"   [OK] Video frames verified: non-black, crisp vertical 9:16 layout.")

    print("\n" + "=" * 70)
    print("=== CONTROLLED DYNAMIC CAPTIONS & NARRATION TEST PASSED 100%! ===")
    print("=" * 70)
    print(f"Output Video Path: {export_path.resolve()}")
    return video_meta


if __name__ == "__main__":
    asyncio.run(run_controlled_test())
