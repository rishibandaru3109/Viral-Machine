"""Automated Test Suite for VIRAL MACHINE Visual Generation Engine."""

import asyncio
from pathlib import Path
import sys

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from generators.visuals import get_visuals_engine


async def run_tests():
    print("=== STARTING VISUAL GENERATION ENGINE TEST SUITE ===")
    engine = get_visuals_engine()

    # TEST 1: Single Scene Visual Generation
    print("[TEST 1] Testing single scene visual generation (1080x1920)...")
    res = await engine.generate_scene_visual(
        script_id="test_vis_001",
        scene_num=1,
        scene_type="hook",
        narration="A shadow passed the window, but we were on the tenth floor.",
        niche="horror",
        width=1080,
        height=1920,
    )

    img_path = Path(res["image_path"])
    print(f"✓ Visual asset created: {img_path}")
    print(f"  - Provider: {res.get('provider')}")
    print(f"  - Dimensions: {res['width']}x{res['height']}")
    assert img_path.exists(), "Image file does not exist"
    assert img_path.stat().st_size > 5000, "Image file too small"

    # TEST 2: Full Script Scene Visuals Batch
    print("[TEST 2] Testing multi-scene batch visuals generation...")
    script_data = {
        "id": "test_vis_batch",
        "niche": "facts",
        "hook": "This secret ocean beneath the Earth crust contains more water than all oceans combined.",
        "scenes": [
            {"scene": 1, "narration": "Deep within the Earth transition zone lies a mineral called ringwoodite."},
        ],
        "cta": "Did you know this? Subscribe for daily discoveries.",
    }

    batch_res = await engine.generate_script_visuals(script_data)
    print(f"✓ Generated {len(batch_res)} scene visual assets.")
    assert len(batch_res) == 3, "Expected 3 assets (Hook + 1 Scene + CTA)"
    for item in batch_res:
        p = Path(item["image_path"])
        assert p.exists(), f"Asset {p} missing"
        print(f"  - Scene {item.get('scene')} ({item.get('type')}): {p.name} ({p.stat().st_size} bytes)")

    print("\n=== ALL VISUAL ENGINE TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_tests())
