"""Automated Test Suite for VIRAL MACHINE Video Assembly Engine."""

import asyncio
from pathlib import Path
import sys

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from generators.assembly import get_assembly_engine


async def run_tests():
    print("=== STARTING VIDEO ASSEMBLY ENGINE TEST SUITE ===")
    assembly = get_assembly_engine()

    # Pre-requisite: ensure sample image and audio exist from previous tests
    storage_dir = Path(__file__).parent.parent / "storage"
    sample_img = storage_dir / "images" / "test_procedural_scene.png"
    sample_audio = storage_dir / "audio" / "test_hook.mp3"

    assert sample_img.exists(), "Sample image missing from previous test"
    assert sample_audio.exists(), "Sample audio missing from previous test"

    # TEST 1: Burn Captions on Image
    print("[TEST 1] Testing viral caption overlay rendering...")
    captioned_output = storage_dir / "images" / "test_captioned_preview.png"
    assembly.burn_captions_on_image(
        base_image_path=sample_img,
        caption_text="WHAT IF YOU DISCOVERED A HIDDEN ROOM UNDER YOUR BED?",
        output_image_path=captioned_output,
        width=1080,
        height=1920,
    )
    assert captioned_output.exists(), "Captioned image not created"
    print(f"✓ Captioned image created: {captioned_output} ({captioned_output.stat().st_size} bytes)")

    # TEST 2: Multi-scene Video Assembly with Music
    print("[TEST 2] Testing multi-scene video assembly to vertical 1080x1920 MP4...")
    scene_visuals = [
        {"scene": 0, "type": "hook", "image_path": str(sample_img)},
        {"scene": 1, "type": "scene", "image_path": str(captioned_output)},
    ]
    scene_audios = [
        {"scene": 0, "type": "hook", "audio_path": str(sample_audio), "narration": "What if you discovered a hidden room?"},
        {"scene": 1, "type": "scene", "audio_path": str(sample_audio), "narration": "The staircase led down into complete darkness."},
    ]

    res = await assembly.assemble_video(
        script_id="test_suite_assembly",
        niche="horror",
        title="The Hidden Basement",
        scene_visuals=scene_visuals,
        scene_audios=scene_audios,
        output_filename="test_complete_viral_video",
        include_music=True,
        music_volume=0.15,
        target_width=1080,
        target_height=1920,
    )

    mp4_path = Path(res["video_path"])
    print(f"✓ Vertical MP4 exported: {mp4_path}")
    print(f"  - Duration: {res['duration']}s")
    print(f"  - File size: {res['file_size']} bytes")
    print(f"  - Resolution: {res['resolution']}")
    assert mp4_path.exists(), "Video file not found on disk"
    assert mp4_path.stat().st_size > 50000, "Video file size suspiciously small"
    assert res["duration"] > 3.0, "Video duration too short"

    print("\n=== ALL VIDEO ASSEMBLY ENGINE TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_tests())
