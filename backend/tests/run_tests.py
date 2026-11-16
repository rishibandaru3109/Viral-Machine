"""Automated Test Runner for VIRAL MACHINE 2.0 Test Suite."""

import asyncio
from pathlib import Path
import sys
import tempfile
import time

# Ensure backend root is in sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.test_viral_machine_2_suite import (
    test_topic_discovery,
    test_script_intelligence_and_human_gate,
    test_kokoro_and_voice_providers,
    test_programmatic_visual_scenes,
    test_asset_rights_registry,
    test_direct_ffmpeg_nvenc_assembly,
)


def run_all_tests():
    print("=" * 65)
    print("VIRAL MACHINE 2.0 — COMPREHENSIVE AUTOMATED TEST RUNNER")
    print("=" * 65)

    tests = [
        ("1. Topic Discovery & Primary Sources", test_topic_discovery, False),
        ("2. Script Intelligence & Human Gate", test_script_intelligence_and_human_gate, False),
        ("3. Kokoro TTS & Voice Providers", test_kokoro_and_voice_providers, False),
        ("4. Programmatic Visual Scenes (Pillow)", test_programmatic_visual_scenes, True),
        ("5. Asset Rights Management & Gating", test_asset_rights_registry, False),
        ("6. Direct FFmpeg Assembly & NVENC (End-to-End)", test_direct_ffmpeg_nvenc_assembly, True),
    ]

    passed = 0
    failed = 0

    for name, test_fn, needs_temp in tests:
        t0 = time.perf_counter()
        print(f"\nRunning {name}...")
        try:
            if needs_temp:
                with tempfile.TemporaryDirectory() as tmp_dir:
                    tmp_p = Path(tmp_dir)
                    if asyncio.iscoroutinefunction(test_fn):
                        asyncio.run(test_fn(tmp_p))
                    else:
                        test_fn(tmp_p)
            else:
                if asyncio.iscoroutinefunction(test_fn):
                    asyncio.run(test_fn())
                else:
                    test_fn()
            dt = time.perf_counter() - t0
            print(f"  [PASS] {name} ({dt:.2f}s)")
            passed += 1
        except Exception as e:
            dt = time.perf_counter() - t0
            print(f"  [FAIL] {name} ({dt:.2f}s) -> {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 65)
    print(f"TEST RESULTS: {passed} PASSED, {failed} FAILED (Total: {passed + failed})")
    print("=" * 65)
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
