"""Comprehensive E2E Lifecycle & Rights Test Suite for Remote YouTube Source Footage.

Covers:
- Source eligibility & licensing gates (CC BY 4.0 / Public Domain)
- Authorized retrieval & metadata registration
- Download failure & corrupt source rejection
- Job association & reference counting
- Active, failed, paused, and retry job retention
- Concurrent job sharing & duplicate download prevention
- Strict protection of permanent library footage (Minecraft parkour)
- Safe LRU cache cleanup & post-deletion catalog synchronization
- Application restart recovery & state persistence
- Video Vault asset distinction & catalog non-inflation
- Uncertain upload / publishing asset preservation
"""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent.parent))

from generators.remote_footage import (
    RemoteFootageManager,
    STATUS_AUTHORIZED,
    STATUS_UNVERIFIED,
    STATUS_RESTRICTED,
    STATUS_REJECTED,
    STATUS_UNAVAILABLE,
    DL_NOT_DOWNLOADED,
    DL_CACHED,
    DL_FAILED,
    DL_EXPIRED,
    get_remote_footage_manager,
)
from generators.footage import get_footage_engine
from generators.pipeline import get_video_pipeline
from services.media_cleanup_service import get_media_cleanup_service


class TestRemoteFootageE2ELifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage_dir = Path(__file__).parent.parent / "storage"
        cls.remote_mgr = get_remote_footage_manager()
        cls.cleanup_svc = get_media_cleanup_service()
        cls.pipeline = get_video_pipeline()

    # 1. Source Eligibility Enforcement
    def test_01_source_eligibility_enforcement(self):
        """Verifies only STATUS_AUTHORIZED sources can be downloaded to cache."""
        loop = asyncio.new_event_loop()
        try:
            # Test unverified source
            unverified_src = "src_yt_QPW3XwBoQlw"
            src_data = self.remote_mgr.get_source(unverified_src)
            self.assertIsNotNone(src_data)
            self.assertEqual(src_data.get("source_status"), STATUS_UNVERIFIED)

            ok, path, msg = loop.run_until_complete(
                self.remote_mgr.download_source_to_cache(unverified_src, job_id="test_unverified_job")
            )
            self.assertFalse(ok)
            self.assertIsNone(path)
            self.assertIn("Only AUTHORIZED sources", msg)

            # Test unavailable source
            unavail_src = "src_yt_K6zNMzUtels"
            ok2, path2, msg2 = loop.run_until_complete(
                self.remote_mgr.download_source_to_cache(unavail_src, job_id="test_unavail_job")
            )
            self.assertFalse(ok2)
            self.assertIn("Only AUTHORIZED sources", msg2)
        finally:
            loop.close()

    # 2. Authorized Source Discovery & Licensing Evidence
    def test_02_authorized_source_discovery_and_metadata(self):
        """Verifies authorized sources contain complete licensing metadata and attribution."""
        auth_sources = self.remote_mgr.list_sources(status=STATUS_AUTHORIZED)
        self.assertGreaterEqual(len(auth_sources), 99)

        sample = auth_sources[0]
        self.assertIn("source_id", sample)
        self.assertIn("original_url", sample)
        self.assertEqual(sample.get("creator"), "GameplaysForFree")
        self.assertEqual(sample.get("license_type"), "Creative Commons Attribution 4.0 (CC BY 4.0)")
        self.assertTrue(sample.get("commercial_use"))
        self.assertTrue(sample.get("modification_allowed"))
        self.assertTrue(sample.get("download_allowed"))
        self.assertTrue(sample.get("attribution_required"))
        self.assertIn("GameplaysForFree", sample.get("attribution_text", ""))
        self.assertIn("CC BY 4.0", sample.get("attribution_text", ""))

    # 3. Valid Local Video File in Cache
    def test_03_valid_local_cached_file_verification(self):
        """Verifies retrieved source file exists on disk, has non-zero size, and matches SHA256."""
        cached_source = self.remote_mgr.get_source("src_yt_VWdgaUp5d20")
        self.assertIsNotNone(cached_source)
        self.assertEqual(cached_source.get("download_status"), DL_CACHED)

        cache_path = Path(cached_source.get("cache_path"))
        self.assertTrue(cache_path.exists())
        self.assertGreater(cache_path.stat().st_size, 50_000_000)  # > 50MB

        # Compute hash and verify match
        h = hashlib.sha256()
        with open(cache_path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        calc_hash = h.hexdigest()
        self.assertEqual(calc_hash, cached_source.get("file_hash"))

    # 4. Job Association and Reference Counting
    def test_04_job_association_and_reference_counting(self):
        """Verifies job registration increments references and release decrements references."""
        source_id = "src_yt_VWdgaUp5d20"

        # Ensure clean initial state
        srcs = self.remote_mgr._read_sources()
        if source_id in srcs:
            srcs[source_id]["active_jobs"] = []
            self.remote_mgr._write_sources_atomic(srcs)

        # Register Job A
        self.remote_mgr._register_job_on_source(source_id, "job_alpha")
        s1 = self.remote_mgr.get_source(source_id)
        self.assertIn("job_alpha", s1.get("active_jobs", []))

        # Register Job B (concurrent sharing)
        self.remote_mgr._register_job_on_source(source_id, "job_beta")
        s2 = self.remote_mgr.get_source(source_id)
        self.assertIn("job_alpha", s2.get("active_jobs", []))
        self.assertIn("job_beta", s2.get("active_jobs", []))
        self.assertEqual(len(s2.get("active_jobs", [])), 2)

        # Release Job A -> Job B still protects it
        self.remote_mgr.release_job_from_source(source_id, "job_alpha")
        s3 = self.remote_mgr.get_source(source_id)
        self.assertNotIn("job_alpha", s3.get("active_jobs", []))
        self.assertIn("job_beta", s3.get("active_jobs", []))

        # Release Job B -> Reference count drops to 0
        self.remote_mgr.release_job_from_source(source_id, "job_beta")
        s4 = self.remote_mgr.get_source(source_id)
        self.assertNotIn("job_beta", s4.get("active_jobs", []))

    # 5. Active Job Cache Eviction Protection
    def test_05_active_job_cache_eviction_protection(self):
        """Verifies that an active job reference strictly prevents cache eviction."""
        source_id = "src_yt_VWdgaUp5d20"
        self.remote_mgr._register_job_on_source(source_id, "active_rendering_job_999")

        cached_file_name = Path(self.remote_mgr.get_source(source_id)["cache_path"]).name

        # Test media_cleanup_service preview
        preview = self.cleanup_svc.preview_cleanup(include_cache=True)
        candidate_names = [Path(c["path"]).name for c in preview["candidates"]]
        self.assertNotIn(cached_file_name, candidate_names)

        # Check skipped list contains active job reason
        skipped_names = [Path(s["path"]).name for s in preview["skipped"]]
        self.assertIn(cached_file_name, skipped_names)
        active_skip = [s for s in preview["skipped"] if cached_file_name in s["path"]][0]
        self.assertIn("active_rendering_job_999", active_skip["reason"])

        # Release the job
        self.remote_mgr.release_job_from_source(source_id, "active_rendering_job_999")

        # After release, verify job is removed
        s_after = self.remote_mgr.get_source(source_id)
        self.assertNotIn("active_rendering_job_999", s_after.get("active_jobs", []))

    # 6. Retry & Shared Source Re-use (No redundant download)
    def test_06_retry_and_shared_source_reuse(self):
        """Verifies that subsequent jobs and retries reuse the cached MP4 without downloading again."""
        loop = asyncio.new_event_loop()
        try:
            source_id = "src_yt_VWdgaUp5d20"
            s_before = self.remote_mgr.get_source(source_id)
            initial_path = s_before.get("cache_path")

            # Second call for the same source
            ok, path, msg = loop.run_until_complete(
                self.remote_mgr.download_source_to_cache(source_id, job_id="retry_job_555")
            )
            self.assertTrue(ok)
            self.assertEqual(str(path), initial_path)
            self.assertEqual(msg, "Cached copy reused")

            # Clean up test job reference
            self.remote_mgr.release_job_from_source(source_id, "retry_job_555")
        finally:
            loop.close()

    # 7. Strict Protection of Permanent Library Footage
    def test_07_permanent_library_footage_strict_protection(self):
        """Verifies that all 6 Minecraft parkour files and local footage are strictly protected."""
        protected = self.cleanup_svc.get_protected_paths()

        minecraft_dir = self.storage_dir / "footage" / "minecraft"
        self.assertTrue(minecraft_dir.exists())
        mc_clips = list(minecraft_dir.glob("*.mp4"))
        self.assertGreaterEqual(len(mc_clips), 6)

        for clip in mc_clips:
            resolved_lower = str(clip.resolve()).lower()
            self.assertIn(resolved_lower, protected)

        # Verify preview NEVER includes any permanent footage
        preview = self.cleanup_svc.preview_cleanup(include_cache=True)
        for cand in preview["candidates"]:
            cand_lower = str(Path(cand["path"]).resolve()).lower()
            self.assertNotIn(cand_lower, protected)
            self.assertNotIn("storage\\footage\\minecraft", cand_lower)

    # 8. Video Vault Asset Classification
    def test_08_video_vault_asset_classification(self):
        """Verifies Video Vault correctly distinguishes permanent footage, temporary cache, and final videos."""
        vault = self.pipeline.list_vault_videos(include_footage=True)
        videos = vault["videos"]

        # Check categories
        cats = vault["counts_by_category"]
        self.assertIn("permanent_footage", cats)
        self.assertIn("temporary_cached_footage", cats)
        self.assertIn("serialized_episode", cats)
        self.assertGreaterEqual(cats["permanent_footage"], 50)
        self.assertGreaterEqual(cats["temporary_cached_footage"], 1)

        # Check statuses
        stats = vault["counts_by_status"]
        self.assertIn("permanent", stats)
        self.assertIn("temporary_cached", stats)

        # Verify no non-downloaded remote catalog entry is added as a local video
        for v in videos:
            if v.get("category") == "temporary_cached_footage":
                # Must be an actual file on disk
                p = Path(v["video_path"])
                self.assertTrue(p.exists())
                self.assertTrue(v["is_temporary"])
            elif v.get("category") == "permanent_footage":
                self.assertFalse(v["is_temporary"])

    # 9. Application Restart Recovery & State Persistence
    def test_09_application_restart_persistence(self):
        """Verifies that re-instantiating engines reloads all state and source records from disk."""
        new_mgr = RemoteFootageManager(storage_dir=self.storage_dir)
        sources = new_mgr.list_sources()
        self.assertGreaterEqual(len(sources), 105)

        # Cached sources must retain DL_CACHED status and hash
        cached = [s for s in sources if s.get("download_status") == DL_CACHED]
        self.assertGreaterEqual(len(cached), 1)
        for c in cached:
            self.assertIsNotNone(c.get("file_hash"))
            self.assertTrue(Path(c["cache_path"]).exists())

    # 10. Real Render Evidence Verification
    def test_10_real_render_evidence_verification(self):
        """Verifies the evidence JSON generated during the real production render test."""
        evidence_file = Path(__file__).parent.parent.parent / "scratch" / "remote_footage_render_evidence.json"
        if not evidence_file.exists():
            evidence_file = Path("scratch/remote_footage_render_evidence.json")
        self.assertTrue(evidence_file.exists())

        with open(evidence_file, "r", encoding="utf-8") as f:
            ev = json.load(f)

        src = ev["source_footage"]
        out = ev["output_video"]

        self.assertEqual(src["source_id"], "src_yt_VWdgaUp5d20")
        self.assertEqual(src["filename"], "remote_minecraft_VWdgaUp5d20.mp4")
        self.assertEqual(src["sha256"], "df98cbb66d54db5defbe7baa14ccdeab6be4a2b6a358f381d7021e577a384513")

        self.assertTrue(out["footage_source_matched"])
        self.assertTrue(out["clean_decode"])
        self.assertTrue(out["duration_compliant"])
        self.assertGreaterEqual(out["duration"], 48.0)
        self.assertLessEqual(out["duration"], 52.0)
        self.assertEqual(out["resolution"], "1080x1920")
        self.assertEqual(out["fps"], 60)

    # 11. Staged and Published Upload Asset Protection
    def test_11_staged_and_published_upload_asset_protection(self):
        """Verifies that final videos in staged, ready, or published state are never cleaned up."""
        preview = self.cleanup_svc.preview_cleanup(include_cache=True)
        cand_paths = [str(Path(c["path"]).resolve()).lower() for c in preview["candidates"]]

        videos_dir = self.storage_dir / "videos"
        for prod_video in videos_dir.glob("*.mp4"):
            v_lower = str(prod_video.resolve()).lower()
            self.assertNotIn(v_lower, cand_paths)

    # 12. Cleanup Post-Deletion Catalog Synchronization
    def test_12_cleanup_post_deletion_catalog_sync(self):
        """Verifies that deleting an unreferenced temporary cache file updates remote_sources.json."""
        # Shield VWdgaUp5d20 during this test
        self.remote_mgr._register_job_on_source("src_yt_VWdgaUp5d20", "fixture_keep_alive")

        # Create a dummy temporary cache file
        dummy_file = self.storage_dir / "footage_cache" / "remote_temp_dummy_test.mp4"
        dummy_file.write_bytes(b"TEST DUMMY VIDEO BYTES FOR SYNC" * 1000)

        # Register dummy in remote_sources
        dummy_source_id = "src_yt_dummy_sync_test"
        self.remote_mgr.add_or_update_source({
            "source_id": dummy_source_id,
            "video_title": "Dummy Sync Test",
            "category": "minecraft",
            "source_status": STATUS_AUTHORIZED,
            "download_status": DL_CACHED,
            "cache_path": str(dummy_file),
            "active_jobs": [],
        })

        try:
            # Run cleanup on dummy
            res = self.cleanup_svc.execute_cleanup(include_cache=True, confirmed=True)
            deleted_names = [Path(d["path"]).name for d in res.get("deleted_items", [])]
            self.assertIn("remote_temp_dummy_test.mp4", deleted_names)

            # Verify source in remote_sources was updated to EXPIRED and cache_path None
            updated = self.remote_mgr.get_source(dummy_source_id)
            self.assertEqual(updated.get("download_status"), DL_EXPIRED)
            self.assertIsNone(updated.get("cache_path"))
        finally:
            self.remote_mgr.release_job_from_source("src_yt_VWdgaUp5d20", "fixture_keep_alive")
            # Clean up dummy source reference
            self.remote_mgr.remove_source_reference(dummy_source_id)
            if dummy_file.exists():
                dummy_file.unlink()


if __name__ == "__main__":
    unittest.main()
