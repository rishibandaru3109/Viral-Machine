"""Controlled End-to-End Smoke Test for Background Footage Pipeline in VIRAL MACHINE 0.2.0."""

import asyncio
import shutil
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from generators.footage import get_footage_engine
from generators.assembly import get_assembly_engine
from generators.qc import get_qc_engine
from generators.pipeline import get_video_pipeline


async def run_smoke_test():
    print("=== STARTING CONTROLLED FOOTAGE PIPELINE SMOKE TEST ===")

    footage_engine = get_footage_engine()
    assembly_engine = get_assembly_engine()
    qc_engine = get_qc_engine()
    pipeline = get_video_pipeline()

    # Locate existing test video asset in storage/videos/
    existing_videos = list((backend_dir / "storage" / "videos").glob("*.mp4"))
    assert len(existing_videos) > 0, "No existing video assets available for smoke test"

    source_asset = existing_videos[0]
    target_test_clip = footage_engine.footage_dir / "gameplay" / "test_smoke_clip.mp4"

    try:
        # 1. Temporarily place the local test asset into gameplay category
        print(f"1. Staging local test clip into gameplay category: {source_asset.name}")
        shutil.copyfile(source_asset, target_test_clip)

        # 2. Rescan footage library
        print("2. Rescanning footage library...")
        status = footage_engine.scan_library(force_refresh=True)
        assert status["total_clips"] >= 1, "Footage engine failed to discover staged clip"
        assert status["categories"]["gameplay"]["clip_count"] >= 1
        print(f"   [OK] Discovered {status['total_clips']} clip(s) in footage library.")

        # 3. Execute controlled 2-scene script generation in 'background_footage' mode
        print("3. Executing pipeline with visual_mode='background_footage'...")
        test_script = {
            "id": "smoke_test_draft",
            "title": "Quantum Reality Test",
            "niche": "facts",
            "hook": "Here is an incredible truth about our universe.",
            "scenes": [
                {"scene": 1, "narration": "Light travels at 300,000 kilometers per second."},
                {"scene": 2, "narration": "Time slows down the closer you get to the speed of light."}
            ],
            "cta": "Follow for more science."
        }

        # Run pipeline with 720x1280 fast preview
        video_record = await pipeline.run_pipeline(
            script_data=test_script,
            voice_id="christopher",
            style="storytelling",
            include_music=True,
            music_volume=0.12,
            target_width=720,
            target_height=1280,
            visual_mode="background_footage",
            footage_category="gameplay",
        )

        print("4. Verifying exported video record...")
        assert video_record["footage_used"] is True, "Expected footage_used=True"
        assert video_record["footage_category"] == "gameplay"
        assert video_record["visual_mode"] == "background_footage"
        assert Path(video_record["video_path"]).exists()
        print(f"   [OK] Exported video: {video_record['filename']} ({video_record['duration']}s, {video_record['file_size']} bytes)")

        # 5. Verify QC report on exported video
        print("5. Running Automated Quality Control gate...")
        qc_result = video_record.get("qc", {})
        assert qc_result.get("passed") is True, f"QC failed: {qc_result}"
        print(f"   [OK] QC passed with score: {qc_result.get('score')}/100")

        # 6. Verify non-black frames on final output
        frame_check = qc_engine.check_frame_content(Path(video_record["video_path"]))
        assert frame_check["passed"] is True, f"Black frames detected: {frame_check['errors']}"
        print("   [OK] Video frames verified: non-black and crisp vertical 9:16.")

        print("\n=== CONTROLLED SMOKE TEST PASSED 100%! ===")

    finally:
        # Clean up temporary test clip from gameplay folder so library remains clean for user
        import gc
        gc.collect()
        if target_test_clip.exists():
            try:
                target_test_clip.unlink()
            except Exception:
                pass
        footage_engine.scan_library(force_refresh=True)
        print("Staged test footage cleaned up from storage/footage/gameplay/.")


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
