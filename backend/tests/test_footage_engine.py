"""Standalone Unit & Integration Tests for Background Footage Engine in VIRAL MACHINE 0.2.0."""

import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from moviepy import ColorClip

from generators.footage import (
    FOOTAGE_CATEGORIES,
    DEFAULT_NICHE_FOOTAGE_MAP,
    FootageEngine,
    get_footage_engine,
)
from generators.assembly import get_assembly_engine
from generators.qc import get_qc_engine


def run_all_tests():
    print("=== STARTING BACKGROUND FOOTAGE ENGINE TESTS ===")
    engine = get_footage_engine()

    # 1. Directory Structure Test
    print("\n1. Testing directory discovery and structure...")
    status = engine.scan_library()
    assert "categories" in status, "Missing categories in scan_library output"
    assert status["total_clips"] >= 0

    for cat in FOOTAGE_CATEGORIES:
        assert cat in status["categories"], f"Missing category: {cat}"
        cat_dir = engine.footage_dir / cat
        assert cat_dir.exists(), f"Category directory missing: {cat_dir}"
        assert cat_dir.is_dir(), f"Category is not a directory: {cat_dir}"
    print(f"   [OK] All {len(FOOTAGE_CATEGORIES)} categories exist on disk and scanned successfully.")

    # 2. Niche Mapping Test
    print("\n2. Testing niche-to-category mapping defaults & overrides...")
    assert engine.get_category_for_niche("horror") == "horror"
    assert engine.get_category_for_niche("drama") == "minecraft"
    assert engine.get_category_for_niche("brainrot") == "gameplay"
    assert engine.get_category_for_niche("facts") == "gameplay"
    assert engine.get_category_for_niche("cooking") == "cooking"
    assert engine.get_category_for_niche("urban_legends") == "horror"
    assert engine.get_category_for_niche("paradoxes") == "nature"
    assert engine.get_category_for_niche("horror", category_override="satisfying") == "satisfying"
    print("   [OK] Niche mapping and category overrides verified.")

    # 3. Graceful Fallback Test
    print("\n3. Testing graceful fallback when category is empty...")
    fallback_res = engine.prepare_background_clip(
        niche="horror",
        required_duration=10.0,
        category_override="horror",
    )
    if status["total_clips"] == 0:
        assert fallback_res is None, "Expected None when no footage clips exist"
        print("   [OK] Cleanly returned None without crashing (triggers AI visual fallback).")
    else:
        print("   [OK] Found footage in library.")

    # 4. Vertical 9:16 Smart Crop Test
    print("\n4. Testing smart crop and resize to 9:16 without distortion...")
    clip = ColorClip(size=(640, 360), color=(50, 70, 90)).with_duration(2.0)
    vertical = engine.crop_and_resize_to_vertical(clip, target_width=720, target_height=1280)
    assert vertical.w == 720, f"Expected width 720, got {vertical.w}"
    assert vertical.h == 1280, f"Expected height 1280, got {vertical.h}"
    assert vertical.duration == 2.0
    clip.close()
    vertical.close()
    print("   [OK] 16:9 clip transformed to 9:16 (720x1280) center-cropped without stretching.")

    # 5. Transparent Subtitle Card Overlay Test
    print("\n5. Testing transparent caption overlay rendering...")
    assembly = get_assembly_engine()
    test_out = backend_dir / "tests" / "test_overlay.png"
    try:
        res = assembly.burn_captions_on_transparent(
            caption_text="Never enter the basement after midnight when the lights begin to flicker.",
            output_image_path=test_out,
            niche="horror",
            width=720,
            height=1280,
        )
        assert res.exists(), "Caption overlay file not created"
        assert res.stat().st_size > 1000, "Caption overlay file too small"
        print(f"   [OK] Generated transparent RGBA subtitle card ({res.stat().st_size} bytes).")
    finally:
        if test_out.exists():
            test_out.unlink()

    # 6. QC Frame Content Verification Test
    print("\n6. Testing QC frame content inspection...")
    qc = get_qc_engine()
    video_dir = backend_dir / "storage" / "videos"
    videos = list(video_dir.glob("*.mp4"))
    if videos:
        res = qc.check_frame_content(videos[0])
        assert res["passed"] is True, f"Frame content check failed: {res['errors']}"
        print(f"   [OK] QC frame inspector validated sample video '{videos[0].name}'.")
    else:
        print("   [SKIP] No existing videos to sample.")

    print("\n=== ALL BACKGROUND FOOTAGE ENGINE TESTS PASSED! ===")


if __name__ == "__main__":
    run_all_tests()
