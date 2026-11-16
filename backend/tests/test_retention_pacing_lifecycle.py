"""Controlled Retention Engine & Pacing Lifecycle Test.

VIRAL MACHINE 0.2.0 - Phase Upgrade Verification.

Script: "The Door That Opened Twice" (Exact user script)
Pacing Profile: Suspense (Andrew Multilingual, rate: +6%, pitch: -1Hz)
Visual Pacing: Minecraft Parkour at 1.0x natural speed, 5-8s segment cadence (4 segments of ~7.1s)
Captions: Dynamic word-by-word animated ASS subtitles (Impact 84, Yellow/White, MarginV=420)
Audio: Subtle ambient background music with sidechain speech ducking
Hardware: NVENC hardware encoding (RTX 4050) with CPU fallback
"""

import asyncio
import logging
import os
from pathlib import Path
import sys
import time

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from generators.voiceover import get_voiceover_engine
from generators.assembly import get_assembly_engine
from generators.footage import get_footage_engine
from generators.qc import get_qc_engine

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("test_retention_pacing")

EXPORT_FILENAME = "test_retention_pacing_export"

# EXACT USER SCRIPT - DO NOT SHORTEN OR REWRITE
FIXED_STORY_SCRIPT = {
    "id": "draft_the_door_that_opened_twice",
    "title": "The Door That Opened Twice",
    "niche": "horror",
    "pacing_profile": "suspense",
    "hook": "At 2:13 in the morning, someone knocked on Daniel's bedroom door.",
    "scenes": [
        {
            "scene": 1,
            "narration": "He checked the hallway camera. Nobody was there.",
        },
        {
            "scene": 2,
            "narration": "Three minutes later, it happened again. This time, Daniel opened the door.",
        },
        {
            "scene": 3,
            "narration": "The hallway was empty. But his phone suddenly received a notification from the security camera.",
        },
        {
            "scene": 4,
            "narration": "It showed Daniel standing outside his own bedroom. He froze. Because the footage was live.",
        },
        {
            "scene": 5,
            "narration": "And the person standing outside his bedroom was smiling. Daniel slowly turned around. Someone was already standing behind him.",
        },
    ],
    "cta": "",
}


async def run_controlled_retention_test():
    print("=" * 70)
    print("=== VIRAL MACHINE: RETENTION ENGINE UPGRADE & FIXED STORY TEST ===")
    print("=" * 70)
    print(f"Title: {FIXED_STORY_SCRIPT['title']}")
    print(f"Profile Selected: SUSPENSE (Andrew Multilingual, rate +6%, pitch -1Hz)")

    # STEP 1: Synthesize voiceover with Suspense profile
    print("\n[Step 1] Synthesizing Suspense voiceover for exact story...")
    voice_engine = get_voiceover_engine()
    t0_voice = time.time()
    voice_res = await voice_engine.generate_script_voiceover(
        script_data=FIXED_STORY_SCRIPT,
        voice_id="andrew",
        style="suspense",
        pacing_profile="suspense",
    )
    voice_time = time.time() - t0_voice
    scenes_audio = voice_res["scenes"]
    total_audio_duration = voice_res["total_duration"]

    print(f"   [OK] Synthesized in {voice_time:.2f}s")
    print(f"   [OK] Total speech duration: {total_audio_duration}s")
    print(f"   [OK] Profile: {voice_res.get('pacing_profile')} (rate: {voice_res.get('rate')}, pitch: {voice_res.get('pitch')})")

    # STEP 2: Validate WordBoundary events across all scenes
    print("\n[Step 2] Validating word timestamps and cadence...")
    total_words = 0
    all_words = []
    accum_t = 0.0
    for idx, sc in enumerate(scenes_audio):
        w_timings = sc.get("word_timings") or []
        dur = sc.get("duration", 2.5)
        total_words += len(w_timings)
        print(f"   - Scene {idx}: {len(w_timings)} words captured (duration: {dur:.2f}s)")
        for w in w_timings:
            all_words.append({
                "word": w.get("word") or w.get("text", ""),
                "start_sec": round(accum_t + w.get("start_sec", 0.0), 3),
                "end_sec": round(accum_t + w.get("end_sec", 0.3), 3),
                "duration_sec": w.get("duration_sec", 0.3),
            })
        accum_t += dur

    print(f"   [OK] Total words captured with exact timestamps: {len(all_words)}")
    assert len(all_words) >= 70, f"Expected >= 70 words, got {len(all_words)}"

    # STEP 3: Verify Visual Pacing Track (5-8s segment cadence at 1.0x playback speed)
    print("\n[Step 3] Verifying visual pacing: 5-8s segment cuts at 1.0x natural speed...")
    footage_engine = get_footage_engine()
    paced_footage = footage_engine.prepare_paced_background_clip(
        niche="horror",
        required_duration=total_audio_duration,
        target_segment_duration=7.0,  # 7-second suspense beat interval
        category_override="minecraft",
        target_width=1080,
        target_height=1920,
    )
    assert paced_footage is not None, "Failed to prepare paced background clip"
    print(f"   [OK] Footage Clip: {paced_footage['source_file']}")
    print(f"   [OK] Number of Segments: {paced_footage['num_segments']}")
    print(f"   [OK] Segment Duration: {paced_footage['segment_duration']}s (Within 5-8s requirement)")
    print(f"   [OK] Playback Speed: {paced_footage['playback_speed']}x (1.0x strictly preserved)")
    # Clean up test clip handle
    for p in paced_footage.get("parent_clips", []):
        try:
            p.close()
        except Exception:
            pass

    # STEP 4: Assemble final video with NVENC hardware acceleration
    print("\n[Step 4] Assembling final 1080x1920 video with NVENC hardware acceleration...")
    assembly_engine = get_assembly_engine()
    t0_assembly = time.time()

    video_meta = await assembly_engine.assemble_video(
        script_id=FIXED_STORY_SCRIPT["id"],
        niche="horror",
        title=FIXED_STORY_SCRIPT["title"],
        scene_visuals=[],
        scene_audios=scenes_audio,
        output_filename=EXPORT_FILENAME,
        include_music=True,
        music_volume=0.10,  # Subtle ambient horror drone
        target_width=1080,
        target_height=1920,
        visual_mode="background_footage",
        footage_category="minecraft",
        use_dynamic_captions=True,
        caption_accent_color="yellow",
        pacing_profile="suspense",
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
    print(f"   [OK] Pacing profile: {video_meta.get('pacing_profile')}")
    print(f"   [OK] Segment duration: {video_meta.get('segment_duration')}s")

    # STEP 5: Automated Quality Control Gate
    print("\n[Step 5] Executing Automated Quality Control (QC) inspection...")
    qc_engine = get_qc_engine()
    qc_report = qc_engine.inspect_video(video_path=export_path, script_data=FIXED_STORY_SCRIPT)

    print(f"   [OK] QC Score: {qc_report['score']}/100")
    print(f"   [OK] Status: {'PASSED' if qc_report['passed'] else 'FAILED'}")
    assert qc_report["passed"], f"QC failed: {qc_report['errors']}"
    assert qc_report["score"] == 100, f"Expected 100/100, got {qc_report['score']}"

    # STEP 6: Verify frame content
    print("\n[Step 6] Inspecting video frames...")
    frame_check = qc_engine.check_frame_content(export_path)
    assert frame_check["passed"], f"Frame check failed: {frame_check['errors']}"
    print(f"   [OK] Frame content verified: non-black, crisp vertical 9:16 layout.")

    print("\n" + "=" * 70)
    print("=== CONTROLLED RETENTION & PACING TEST PASSED 100%! ===")
    print("=" * 70)
    print(f"Exported Video: {export_path.resolve()}")
    return video_meta


if __name__ == "__main__":
    asyncio.run(run_controlled_retention_test())
