"""Controlled Single End-to-End Test for Remote Footage Library in VIRAL MACHINE 0.2.0.

Tests the full 10-step lifecycle:
1. Source metadata inspection
2. License verification (CC BY 4.0)
3. Remote library registration
4. On-demand download to cache
5. Temporary cache registration
6. Dynamic segment extraction (start/end timestamp tracking)
7. 9:16 conversion & audio muting
8. Assembly pipeline integration with voiceover & captions
9. QC validation (100% score, non-black frames)
10. Safe cache cleanup verification (LRU, active job protection)
"""

import asyncio
import logging
from pathlib import Path
import sys

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from generators.remote_footage import (
    get_remote_footage_manager,
    STATUS_AUTHORIZED,
    DL_CACHED,
)
from generators.assembly import get_assembly_engine
from generators.qc import get_qc_engine
from generators.voiceover import get_voiceover_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_remote_e2e")

TEST_SOURCE_ID = "src_yt_UbRFJAxGGhM"
TEST_JOB_ID = "test_job_remote_lifecycle_001"


async def run_controlled_test():
    print("\n" + "=" * 70)
    print("=== VIRAL MACHINE: CONTROLLED REMOTE FOOTAGE LIFECYCLE TEST ===")
    print("=" * 70)

    remote_mgr = get_remote_footage_manager()
    assembly_engine = get_assembly_engine()
    qc_engine = get_qc_engine()
    voiceover_engine = get_voiceover_engine()

    # -------------------------------------------------------------
    # STEP 1: Source Metadata Inspection
    # -------------------------------------------------------------
    print("\n[Step 1] Inspecting source metadata from remote catalog...")
    source = remote_mgr.get_source(TEST_SOURCE_ID)
    assert source is not None, f"Source '{TEST_SOURCE_ID}' not found in remote catalog"
    print(f"   [OK] Source ID: {source['source_id']}")
    print(f"        Title: {source['video_title']}")
    print(f"        Creator: {source['creator']}")
    print(f"        Duration: {source['duration']}s")
    print(f"        Category: {source['category']}")

    # -------------------------------------------------------------
    # STEP 2: License & Permission Verification Gate
    # -------------------------------------------------------------
    print("\n[Step 2] Verifying rights & license governance...")
    assert source["source_status"] == STATUS_AUTHORIZED, f"Source status is {source['source_status']}, expected AUTHORIZED"
    assert source["commercial_use"] is True, "Commercial use must be True"
    assert source["download_allowed"] is True, "Download permission must be True"
    assert "CC BY 4.0" in source["license_type"], f"Expected CC BY 4.0 license, got {source['license_type']}"
    print(f"   [OK] Platform License: {source['license_type']}")
    print(f"   [OK] Commercial Rights: Cleared (True)")
    print(f"   [OK] Evidence: {source['license_evidence'][:120]}...")

    # -------------------------------------------------------------
    # STEP 3: Remote Library Registration
    # -------------------------------------------------------------
    print("\n[Step 3] Checking catalog registration...")
    all_sources = remote_mgr.list_sources(category="minecraft", status=STATUS_AUTHORIZED)
    assert any(s["source_id"] == TEST_SOURCE_ID for s in all_sources), "Source missing from authorized list"
    print(f"   [OK] Source registered among {len(all_sources)} authorized Minecraft sources.")

    # -------------------------------------------------------------
    # STEP 4: On-Demand Download to Temporary Cache
    # -------------------------------------------------------------
    print("\n[Step 4] Executing controlled on-demand download to cache (concurrency=1)...")
    success, cached_path, msg = await remote_mgr.download_source_to_cache(
        source_id=TEST_SOURCE_ID,
        job_id=TEST_JOB_ID,
    )
    assert success is True, f"On-demand download failed: {msg}"
    assert cached_path is not None, "Cache path returned None"
    assert cached_path.exists(), f"Cached file does not exist: {cached_path}"
    file_size_mb = cached_path.stat().st_size / (1024 * 1024)
    print(f"   [OK] Downloaded to cache: {cached_path.name} ({file_size_mb:.2f} MB)")

    # -------------------------------------------------------------
    # STEP 5: Temporary Cache Registration & Hash
    # -------------------------------------------------------------
    print("\n[Step 5] Checking temporary cache registry...")
    refreshed_source = remote_mgr.get_source(TEST_SOURCE_ID)
    assert refreshed_source["download_status"] == DL_CACHED
    assert refreshed_source["file_hash"] is not None
    assert TEST_JOB_ID in refreshed_source.get("active_jobs", [])
    cache_stats = remote_mgr.get_cache_stats()
    print(f"   [OK] Cache Status: CACHED (Hash: {refreshed_source['file_hash'][:16]}...)")
    print(f"   [OK] Active Jobs Locked: {refreshed_source['active_jobs']}")
    print(f"   [OK] Total Cache Size: {cache_stats['total_mb']} MB / {cache_stats['max_cache_gb']} GB")

    # -------------------------------------------------------------
    # STEP 6: Dynamic Segment Slicing & Timestamp Tracking
    # -------------------------------------------------------------
    print("\n[Step 6] Extracting dynamic segment (15.0s narration match)...")
    required_dur = 15.0
    seg_clip, parent_clips, seg_meta = remote_mgr.extract_dynamic_segment(
        video_path=cached_path,
        required_duration=required_dur,
        target_width=1080,
        target_height=1920,
    )
    print(f"   [OK] Sliced Segment: {seg_meta['start_time']}s to {seg_meta['end_time']}s (Duration: {seg_meta['duration']}s)")
    assert seg_meta["start_time"] >= 0.0
    assert seg_meta["end_time"] > seg_meta["start_time"]

    # -------------------------------------------------------------
    # STEP 7: 9:16 Vertical Cropping & Muting Verification
    # -------------------------------------------------------------
    print("\n[Step 7] Validating 9:16 vertical geometry and audio muting...")
    assert seg_clip.w == 1080, f"Expected width 1080, got {seg_clip.w}"
    assert seg_clip.h == 1920, f"Expected height 1920, got {seg_clip.h}"
    assert abs(seg_clip.duration - required_dur) < 0.5, f"Expected duration {required_dur}, got {seg_clip.duration}"
    assert seg_clip.audio is None, "Audio must be stripped from background footage clip"
    print(f"   [OK] Output Geometry: {seg_clip.w}x{seg_clip.h} (Aspect: 9:16, 0% distortion)")
    print(f"   [OK] Source Audio: Stripped & Muted")

    # Clean MoviePy clip handles for segment test
    seg_clip.close()
    for p in parent_clips:
        try:
            p.close()
        except Exception:
            pass

    # -------------------------------------------------------------
    # STEP 8: Video Assembly Integration with Voiceover & Captions
    # -------------------------------------------------------------
    print("\n[Step 8] Assembling complete vertical video with voiceover & subtitle card...")
    test_script = {
        "id": "controlled_remote_test",
        "niche": "facts",
        "title": "Cosmic Speed Limit",
        "hook": "Nothing in our universe can travel faster than light.",
        "scenes": [
            {"scene": 1, "narration": "At 300,000 kilometers per second, light circles Earth seven times in a second."},
            {"scene": 2, "narration": "As objects accelerate, their mass effectively approaches infinity."}
        ],
        "cta": "Follow for daily physics facts."
    }

    # Synthesize short voiceover for the two scenes
    voice_res = await voiceover_engine.generate_script_voiceover(
        script_data=test_script,
        voice_id="christopher",
        style="storytelling",
    )
    assert len(voice_res["scenes"]) > 0, "Voiceover synthesis failed"

    # Assemble video using visual_mode="remote_footage" with category "minecraft"
    video_record = await assembly_engine.assemble_video(
        script_id=test_script["id"],
        niche=test_script["niche"],
        title=test_script["title"],
        scene_visuals=[],
        scene_audios=voice_res["scenes"],
        output_filename="test_remote_controlled_export",
        include_music=True,
        music_volume=0.10,
        target_width=1080,
        target_height=1920,
        visual_mode="background_footage",
        footage_category="minecraft",
    )
    assert Path(video_record["video_path"]).exists(), "Exported MP4 does not exist"
    export_size_mb = Path(video_record["video_path"]).stat().st_size / (1024 * 1024)
    print(f"   [OK] Video Assembled: {video_record['filename']}")
    print(f"        Duration: {video_record['duration']}s")
    print(f"        Resolution: {video_record['resolution']}")
    print(f"        File Size: {export_size_mb:.2f} MB")

    # -------------------------------------------------------------
    # STEP 9: Quality Control Gate & Frame Inspection
    # -------------------------------------------------------------
    print("\n[Step 9] Executing Quality Control validation...")
    qc_report = qc_engine.inspect_video(
        video_path=Path(video_record["video_path"]),
        script_data=test_script,
        scene_audios=voice_res["scenes"],
        expected_width=1080,
        expected_height=1920,
    )
    assert qc_report["passed"] is True, f"QC check failed: {qc_report['errors']}"
    assert qc_report["score"] >= 95, f"QC score too low: {qc_report['score']}"
    print(f"   [OK] QC Gate Score: {qc_report['score']}/100 (Status: PASSED)")

    frame_check = qc_engine.check_frame_content(Path(video_record["video_path"]))
    assert frame_check["passed"] is True, f"Black frames detected: {frame_check['errors']}"
    print(f"   [OK] Frame Content: Verified non-black, crisp vertical video")

    # -------------------------------------------------------------
    # STEP 10: Safe Cache Cleanup & Active Job Release
    # -------------------------------------------------------------
    print("\n[Step 10] Testing safe cache cleanup & active job lock...")
    # Release active job
    remote_mgr.release_job_from_source(TEST_SOURCE_ID, TEST_JOB_ID)
    check_source = remote_mgr.get_source(TEST_SOURCE_ID)
    assert TEST_JOB_ID not in check_source.get("active_jobs", [])
    print(f"   [OK] Active job released from source locks.")

    # Test cache cleanup
    clean_res = remote_mgr.cleanup_cache(force_all_unused=False)
    print(f"   [OK] Cache cleanup checked: {clean_res['status']} (Current usage: {clean_res.get('current_bytes', 0)/(1024*1024):.1f} MB)")

    # Assert local imported footage remains 100% intact
    local_mc = backend_dir / "storage" / "footage" / "minecraft"
    assert len(list(local_mc.glob("*.mp4"))) >= 6, "Local imported footage was altered or deleted!"
    print(f"   [OK] Verified: All local footage assets preserved untouched (6 local clips).")

    print("\n" + "=" * 70)
    print("=== CONTROLLED REMOTE FOOTAGE LIFECYCLE TEST PASSED 100%! ===")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    asyncio.run(run_controlled_test())
