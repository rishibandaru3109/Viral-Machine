"""Automated Test Suite for VIRAL MACHINE Provider Manager & Abstraction Layer."""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from providers.base import Capability, ProviderHealth, ProviderTier
from providers.manager import get_provider_manager
from providers.gemini_provider import GeminiProvider


async def run_tests():
    print("=== STARTING PROVIDER MANAGER TEST SUITE ===")
    manager = get_provider_manager()

    # TEST 1: Provider Registry & Counts
    status = manager.get_system_status()
    print(f"[TEST 1] Registered providers count: {status['total_providers']}")
    assert status['total_providers'] >= 5, "Expected at least 5 providers registered"
    print("✓ Provider registry verified.")

    # TEST 2: Active Routes & Fallback Priority
    routes = status['active_routes']
    print(f"[TEST 2] Active routes: {routes}")
    assert Capability.VOICEOVER.value in routes, "Voiceover route missing"
    assert Capability.IMAGE_GENERATION.value in routes, "Image generation route missing"
    assert Capability.TEXT_GENERATION.value in routes, "Text generation route missing"
    print("✓ Fallback priority routes verified.")

    # TEST 3: Strict ₹0 Spending Policy Enforcement
    print("[TEST 3] Testing ₹0 spending policy...")
    provider = manager.get_provider("edge_tts")
    assert provider is not None
    try:
        provider.enforce_zero_spend(potential_cost=5.0)
        assert False, "Should have raised PermissionError for non-zero cost"
    except PermissionError as e:
        print(f"✓ ₹0 policy successfully blocked paid call: {e}")

    # TEST 4: Gemini Subscription vs Developer API Key distinction
    print("[TEST 4] Testing Gemini API vs Subscription distinction...")
    gemini: GeminiProvider = manager.get_provider("gemini_api") # type: ignore
    assert gemini is not None
    gemini_dict = gemini.to_dict()
    assert "subscription_note" in gemini_dict, "Subscription distinction note missing"
    print(f"✓ Gemini note verified: {gemini_dict['subscription_note']}")

    # TEST 5: Health Check Execution
    print("[TEST 5] Running async provider health checks...")
    health_results = await manager.check_all_health()
    for pid, res in health_results.items():
        print(f"  - {pid} ({res['name']}): Health = {res['health']}")
    print("✓ Provider health check cycle passed.")

    # TEST 6: Local Procedural Visuals Fallback Test
    print("[TEST 6] Testing local procedural visuals generator (PIL)...")
    local_pil = manager.get_provider("local_pillow")
    assert local_pil is not None
    test_img_path = Path(__file__).parent.parent / "storage" / "images" / "test_procedural_scene.png"
    img_res = local_pil.render_scene_card( # type: ignore
        scene_num=1,
        narration="A strange sound echoed through the abandoned corridors at midnight.",
        niche="horror",
        output_image_path=test_img_path,
        width=1080,
        height=1920,
    )
    assert Path(img_res['image_path']).exists(), "Generated image file does not exist"
    assert Path(img_res['image_path']).stat().st_size > 5000, "Image size too small"
    print(f"✓ Local procedural 1080x1920 card created: {img_res['image_path']} ({Path(img_res['image_path']).stat().st_size} bytes)")

    print("\n=== ALL PROVIDER MANAGER TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_tests())
