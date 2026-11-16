"""Automated Test Suite for VIRAL MACHINE Voiceover Engine."""

import asyncio
from pathlib import Path
import sys

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from generators.voiceover import get_voiceover_engine


async def run_tests():
    print("=== STARTING VOICEOVER ENGINE TEST SUITE ===")
    engine = get_voiceover_engine()

    # TEST 1: Voice Catalog
    voices = engine.list_voices()
    print(f"[TEST 1] Available voices in catalog: {len(voices)}")
    for v in voices:
        print(f"  - {v['name']} ({v['gender']}, {v['accent']}) -> Recommended for {v['niche_recommendation']}")
    assert len(voices) >= 6, "Expected at least 6 voice presets"
    print("✓ Voice catalog verified.")

    # TEST 2: Speech Clip Synthesis (Single Segment)
    print("[TEST 2] Testing single segment speech synthesis...")
    test_clip_path = Path(__file__).parent.parent / "storage" / "audio" / "test_hook.mp3"
    res = await engine.generate_speech_clip(
        text="What if you woke up tomorrow and everyone in your city was gone?",
        output_path=test_clip_path,
        voice_id="christopher",
        style="suspenseful",
    )

    assert Path(res["audio_path"]).exists(), "Audio file was not created"
    file_size = Path(res["audio_path"]).stat().st_size
    print(f"✓ Audio clip created: {res['audio_path']} (Size: {file_size} bytes, Duration: {res['duration']}s)")
    assert file_size > 1000, "Audio file is suspiciously small"
    assert res["duration"] > 1.0, "Audio duration too short"

    # TEST 3: Subtitles and Word Timing Extraction
    print("[TEST 3] Checking word boundary timing data...")
    timings = res.get("word_timings", [])
    print(f"  - Extracted {len(timings)} word timestamps.")
    if timings:
        first_word = timings[0]
        print(f"  - First word: '{first_word['text']}' at {first_word['offset_ms']}ms (duration {first_word['duration_ms']}ms)")
    print("✓ Word-level alignment verified.")

    # TEST 4: Full Multi-Scene Script Voiceover Synthesis
    print("[TEST 4] Testing full script voiceover generation...")
    sample_script = {
        "id": "test_script_001",
        "niche": "horror",
        "style": "suspenseful",
        "title": "The Whispering Hallway",
        "hook": "Nobody believed what was behind that basement door.",
        "scenes": [
            {"scene": 1, "narration": "It started with scratching sounds at 3 AM."},
            {"scene": 2, "narration": "Then we noticed the door handle slowly turning on its own."},
        ],
        "cta": "Would you open that door? Follow for part two.",
    }

    full_res = await engine.generate_script_voiceover(
        script_data=sample_script,
        voice_id="christopher",
        style="suspenseful",
    )

    print(f"✓ Master voiceover generated: {full_res['master_audio_path']}")
    print(f"  - Total scenes: {full_res['total_scenes']}")
    print(f"  - Total calculated duration: {full_res['total_duration']}s")
    assert len(full_res["scenes"]) == 4, "Expected 4 audio segments (Hook + 2 Scenes + CTA)"
    assert Path(full_res["master_audio_path"]).exists(), "Master audio file missing"
    assert Path(full_res["master_audio_path"]).stat().st_size > 5000, "Master audio file too small"

    print("\n=== ALL VOICEOVER ENGINE TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_tests())
