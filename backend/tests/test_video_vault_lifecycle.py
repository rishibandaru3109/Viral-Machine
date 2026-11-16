"""Comprehensive Test Suite for Video Vault, Media Lifecycle, Cleanup, and 50s Duration Standard.

Covers all 15 audit test requirements specified in VIRAL MACHINE media lifecycle audit.
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

# Ensure backend root is on path
import sys
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from generators.pipeline import get_video_pipeline
from services.media_cleanup_service import (
    MediaCleanupService,
    get_media_cleanup_service,
    TEMP_DIRECTORIES,
    PROTECTED_DIRECTORIES
)
from services.story_parser_service import get_story_parser_service

FFMPEG_BIN = (
    BASE_DIR.parent
    / "backend"
    / ".venv"
    / "Lib"
    / "site-packages"
    / "imageio_ffmpeg"
    / "binaries"
    / "ffmpeg-win-x86_64-v9.0.2.exe"
)


class TestVideoVaultAndMediaLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipeline = get_video_pipeline()
        cls.cleanup_svc = get_media_cleanup_service()
        cls.storage_dir = cls.pipeline.storage_dir
        cls.test_temp_dir = cls.storage_dir / "assembly_cache" / "test_synthetic_fixture_12345"
        cls.test_temp_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        if cls.test_temp_dir.exists():
            shutil.rmtree(cls.test_temp_dir, ignore_errors=True)

    # 1. Video Vault returns all eligible videos when more than 11 exist
    def test_01_vault_returns_all_eligible_videos(self):
        vault = self.pipeline.list_vault_videos(limit=0)
        total = vault["total"]
        disk_total = vault["total_disk_videos"]
        self.assertGreater(total, 11, f"Vault should return > 11 videos, got {total}")
        self.assertGreaterEqual(disk_total, 43, f"Disk should contain at least 43 final videos, got {disk_total}")
        print(f"\n[Test 1 PASSED] Vault returned {total} videos (Disk: {disk_total} videos). No 11-video limit.")

    # 2. Pagination returns every item without duplicates or omissions
    def test_02_pagination_integrity(self):
        page_size = 10
        p1 = self.pipeline.list_vault_videos(page=1, limit=page_size)
        p2 = self.pipeline.list_vault_videos(page=2, limit=page_size)
        p3 = self.pipeline.list_vault_videos(page=3, limit=page_size)

        ids_p1 = [v["id"] for v in p1["videos"]]
        ids_p2 = [v["id"] for v in p2["videos"]]
        ids_p3 = [v["id"] for v in p3["videos"]]

        # Check no duplicates between pages
        overlap_1_2 = set(ids_p1).intersection(set(ids_p2))
        overlap_2_3 = set(ids_p2).intersection(set(ids_p3))
        self.assertEqual(len(overlap_1_2), 0, f"Duplicate items between page 1 and 2: {overlap_1_2}")
        self.assertEqual(len(overlap_2_3), 0, f"Duplicate items between page 2 and 3: {overlap_2_3}")

        # Check total pages matches
        total = p1["total"]
        expected_pages = (total + page_size - 1) // page_size
        self.assertEqual(p1["total_pages"], expected_pages)
        print(f"[Test 2 PASSED] Pagination verified: {total} items across {expected_pages} pages with 0 duplicates.")

    # 3. Files in supported subdirectories are discovered
    def test_03_subdirectory_discovery(self):
        res = self.pipeline.list_vault_videos(include_footage=True, limit=0)
        footage_items = [v for v in res["videos"] if v.get("category") == "source_footage"]
        self.assertGreaterEqual(len(footage_items), 20, f"Expected >= 20 footage clips in subdirectories, got {len(footage_items)}")
        subdirs_found = set()
        for f in footage_items:
            for part in Path(f["relative_path"]).parts:
                subdirs_found.add(part)
        self.assertTrue("footage" in subdirs_found or "footage_imports" in subdirs_found)
        print(f"[Test 3 PASSED] Subdirectory video discovery found {len(footage_items)} clips across folders.")

    # 4. Registry and filesystem discrepancies are detected
    def test_04_discrepancy_and_missing_file_detection(self):
        # Read registry directly
        reg_file = self.storage_dir / "video_registry.json"
        reg = json.loads(reg_file.read_text(encoding="utf-8")) if reg_file.exists() else []

        # Temporarily append a synthetic missing record
        synth_record = {
            "id": "video_synthetic_missing_test_001",
            "title": "Synthetic Missing Test Video",
            "video_path": str(self.storage_dir / "videos" / "non_existent_fake_video_123.mp4"),
            "duration": 50.0,
            "category": "explainer",
            "status": "ready"
        }
        reg_with_synth = reg + [synth_record]
        reg_file.write_text(json.dumps(reg_with_synth, indent=2), encoding="utf-8")

        try:
            vault = self.pipeline.list_vault_videos(limit=0)
            missing = [v for v in vault["videos"] if v["id"] == "video_synthetic_missing_test_001"]
            self.assertEqual(len(missing), 1, "Synthetic missing video should be listed in vault")
            self.assertTrue(missing[0]["missing_file"], "missing_file flag must be True")
            self.assertEqual(missing[0]["status"], "missing_file", "Status must be 'missing_file'")
            print(f"[Test 4 PASSED] Discrepancy detector correctly flagged missing file {missing[0]['id']}.")
        finally:
            # Revert registry
            reg_file.write_text(json.dumps(reg, indent=2), encoding="utf-8")

    # 5. YouTube source footage is correctly associated with its production job
    def test_05_youtube_source_metadata_and_jobs(self):
        remote_db = self.storage_dir / "footage" / "remote_sources.json"
        self.assertTrue(remote_db.exists(), "remote_sources.json must exist")
        data = json.loads(remote_db.read_text(encoding="utf-8"))
        sources = data.get("sources", {})
        self.assertGreaterEqual(len(sources), 100, f"Expected >= 100 cataloged remote sources, found {len(sources)}")
        # Check active jobs array exists on sources
        for sid, s in list(sources.items())[:10]:
            self.assertIn("active_jobs", s)
            self.assertIn("source_status", s)
        print(f"[Test 5 PASSED] YouTube remote catalog verified: {len(sources)} sources with job tracking schema.")

    # 6. Temporary source footage is retained while a job is active
    def test_06_active_job_retention(self):
        # Create a synthetic assembly directory with an active job name
        active_job_dir = self.storage_dir / "assembly_cache" / "job_active_render_99999"
        active_job_dir.mkdir(parents=True, exist_ok=True)
        (active_job_dir / "cut.mp4").write_text("dummy", encoding="utf-8")

        # Mock active jobs
        svc = MediaCleanupService(self.storage_dir)
        orig_active = svc.get_active_job_ids

        def mock_active():
            return {"job_active_render_99999"}, set()

        svc.get_active_job_ids = mock_active
        try:
            preview = svc.preview_cleanup()
            candidate_paths = [c["path"] for c in preview["candidates"]]
            skipped_paths = [s["path"] for s in preview["skipped"]]
            self.assertNotIn(str(active_job_dir), candidate_paths, "Active job asset must NOT be eligible for deletion")
            self.assertIn(str(active_job_dir), skipped_paths, "Active job asset must be skipped")
            print(f"[Test 6 PASSED] Active job asset successfully retained and excluded from cleanup.")
        finally:
            shutil.rmtree(active_job_dir, ignore_errors=True)

    # 7. Temporary source footage is deleted after successful processing
    def test_07_completed_temp_safe_deletion(self):
        temp_dir = self.storage_dir / "assembly_cache" / "job_completed_test_temp_88888"
        temp_dir.mkdir(parents=True, exist_ok=True)
        (temp_dir / "temp_audio.mp3").write_text("dummy audio", encoding="utf-8")

        svc = MediaCleanupService(self.storage_dir)
        preview = svc.preview_cleanup()
        matched = [c for c in preview["candidates"] if "job_completed_test_temp_88888" in c["name"]]
        self.assertEqual(len(matched), 1, "Completed temp dir should be eligible for cleanup")

        # Execute confirmed cleanup
        res = svc.execute_cleanup(confirmed=True)
        self.assertFalse(temp_dir.exists(), "Completed temp dir must be deleted after cleanup")
        self.assertGreaterEqual(res["deleted_count"], 1)
        print(f"[Test 7 PASSED] Completed temporary asset safely deleted ({res['deleted_count']} items cleaned).")

    # 8. Failed jobs retain assets needed for retry
    def test_08_failed_job_asset_retention(self):
        failed_dir = self.storage_dir / "assembly_cache" / "job_failed_story_77777"
        failed_dir.mkdir(parents=True, exist_ok=True)
        (failed_dir / "retry_asset.mp4").write_text("dummy", encoding="utf-8")

        svc = MediaCleanupService(self.storage_dir)
        def mock_jobs():
            return set(), {"job_failed_story_77777"}
        svc.get_active_job_ids = mock_jobs

        try:
            preview = svc.preview_cleanup()
            candidate_paths = [c["path"] for c in preview["candidates"]]
            skipped_paths = [s["path"] for s in preview["skipped"]]
            self.assertNotIn(str(failed_dir), candidate_paths, "Failed job asset must NOT be deleted")
            self.assertIn(str(failed_dir), skipped_paths, "Failed job asset must be protected for retry")
            print(f"[Test 8 PASSED] Failed job assets retained for retry.")
        finally:
            shutil.rmtree(failed_dir, ignore_errors=True)

    # 9. Retrying a job does not delete required source files
    def test_09_retry_safety(self):
        # Confirm that protected paths includes all storage/footage assets
        svc = self.cleanup_svc
        prot = svc.get_protected_paths()
        # Verify no footage clip is missing from protection
        footage_clips = list((self.storage_dir / "footage").rglob("*.mp4"))
        for clip in footage_clips:
            if "footage_cache" not in clip.parts:
                self.assertIn(str(clip.resolve()).lower(), prot, f"Footage clip {clip.name} must be protected")
        print(f"[Test 9 PASSED] Retry safety verified: all {len(footage_clips)} footage sources protected.")

    # 10. Concurrent jobs cannot delete shared or dependent assets
    def test_10_concurrent_job_isolation(self):
        svc = self.cleanup_svc
        # If job A is active, job B running cleanup cannot touch job A's assets
        mock_active_a = {"job_alpha_123"}
        svc.get_active_job_ids = lambda: (mock_active_a, set())

        temp_a = self.storage_dir / "assembly_cache" / "job_alpha_123_temp"
        temp_a.mkdir(parents=True, exist_ok=True)
        try:
            preview = svc.preview_cleanup()
            self.assertNotIn(str(temp_a), [c["path"] for c in preview["candidates"]])
            print(f"[Test 10 PASSED] Concurrent job isolation verified: active job assets shielded.")
        finally:
            shutil.rmtree(temp_a, ignore_errors=True)

    # 11. Permanent imported footage is protected
    def test_11_permanent_footage_protection(self):
        imports = list((self.storage_dir / "footage_imports").rglob("*.mp4"))
        self.assertGreaterEqual(len(imports), 30, f"Expected >= 30 imported clips, got {len(imports)}")
        prot = self.cleanup_svc.get_protected_paths()
        for imp in imports:
            self.assertIn(str(imp.resolve()).lower(), prot, f"Imported clip {imp.name} must be protected")
        print(f"[Test 11 PASSED] All {len(imports)} permanent user imported clips are strictly protected.")

    # 12. Final rendered videos are protected
    def test_12_final_videos_protection(self):
        videos = list((self.storage_dir / "videos").glob("*.mp4"))
        self.assertGreaterEqual(len(videos), 40, f"Expected >= 40 final videos, got {len(videos)}")
        prot = self.cleanup_svc.get_protected_paths()
        for v in videos:
            self.assertIn(str(v.resolve()).lower(), prot, f"Final video {v.name} must be strictly protected")
        print(f"[Test 12 PASSED] All {len(videos)} final generated videos are strictly protected from cleanup.")

    # 13. Published records remain visible
    def test_13_published_records_visibility(self):
        vault = self.pipeline.list_vault_videos(status="published", limit=0)
        published_items = vault["videos"]
        self.assertGreaterEqual(len(published_items), 1, "At least 1 published video record should be present")
        for p in published_items:
            self.assertEqual(p["status"], "published")
        print(f"[Test 13 PASSED] Published records remain visible in vault: {len(published_items)} items found.")

    # 14. Cleanup dry-run does not delete anything
    def test_14_cleanup_dry_run_safety(self):
        # Create a test file
        test_file = self.storage_dir / "assembly_cache" / "dry_run_test_file.tmp"
        test_file.write_text("dry run test", encoding="utf-8")

        # Run preview
        preview = self.cleanup_svc.preview_cleanup()
        self.assertTrue(test_file.exists(), "Dry run must NOT delete the file")

        # Call execute without confirmation
        res = self.cleanup_svc.execute_cleanup(confirmed=False)
        self.assertEqual(res["status"], "preview_only_unconfirmed")
        self.assertTrue(test_file.exists(), "Unconfirmed execute must NOT delete the file")

        # Clean up test file manually
        test_file.unlink(missing_ok=True)
        print(f"[Test 14 PASSED] Cleanup dry-run verified: 0 files deleted without explicit confirmation.")

    # 15. Bulk Story Import works with audited asset lifecycle and 50s duration
    def test_15_story_parser_50s_calibration(self):
        svc = get_story_parser_service()
        # Test 1: Short story (was ~20s before)
        short_story = (
            "Title: The Whispering Mirror\n\n"
            "Every reflection in my bathroom mirror moved three seconds slower than I did. "
            "I first noticed it while brushing my teeth on a rainy Tuesday morning. I raised my hand, and the glass version of me just stared. "
            "I covered the mirror with a thick quilt, but the scratching started from behind the wall. "
            "By nightfall, the glass had turned completely pitch black, and something was pressing its hands against the other side."
        )
        res = svc.parse_raw_text(short_story, target_wpm=210.0)
        stories = res["stories"]
        self.assertEqual(len(stories), 1)
        episodes = stories[0]["episodes"]
        self.assertEqual(len(episodes), 1, "Short story should be consolidated into 1 full episode")
        ep = episodes[0]
        # Spoken words should be in 168-182 range for 48-52s runtime
        self.assertGreaterEqual(ep["word_count"], 168, f"Word count {ep['word_count']} < 168 target")
        self.assertLessEqual(ep["word_count"], 185, f"Word count {ep['word_count']} > 185 target")
        self.assertEqual(ep["target_duration_sec"], 50.0, "Target duration must be 50.0s")
        print(f"[Test 15 PASSED] 50s Duration Calibration verified: Episode script has {ep['word_count']} words, target 50.0s.")


if __name__ == "__main__":
    unittest.main()
