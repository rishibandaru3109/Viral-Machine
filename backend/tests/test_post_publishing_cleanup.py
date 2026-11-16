"""Comprehensive Test Suite for Part 19: Automatic Post-Publishing & Unapproved Cleanup.

Tests all 10 requirements:
1. Successful upload followed by local deletion.
2. Failed upload preserving the local file.
3. Uncertain upload status preserving the local file.
4. Unapproved video deletion.
5. Approved video preservation when another video is deleted.
6. Active job protection.
7. Retry protection.
8. Duplicate-file protection.
9. Publishing history retained after deletion.
10. Storage totals updated correctly.
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import unittest
import sys
import uuid

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from services.media_cleanup_service import (
    MediaCleanupService,
    get_media_cleanup_service
)
from publishers.publisher_manager import PublisherManager


class TestPostPublishingCleanup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage_dir = BASE_DIR / "storage"
        cls.test_dir = cls.storage_dir / "assembly_cache" / "test_part19_cleanup_tmp"
        cls.test_dir.mkdir(parents=True, exist_ok=True)
        cls.test_videos_dir = cls.storage_dir / "videos"
        cls.test_videos_dir.mkdir(parents=True, exist_ok=True)
        cls.cleaner = MediaCleanupService(cls.storage_dir)

    @classmethod
    def tearDownClass(cls):
        if cls.test_dir.exists():
            shutil.rmtree(cls.test_dir, ignore_errors=True)

    def _create_dummy_video(self, filename: str, content: str = "synthetic test video data") -> Path:
        p = self.test_videos_dir / filename
        p.write_text(content, encoding="utf-8")
        return p

    # 1. Successful upload followed by local deletion
    def test_01_successful_upload_local_deletion(self):
        vpath = self._create_dummy_video("test_published_success_vid.mp4", "x" * 1024 * 100) # 100 KB
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_pub_001",
            "title": "Test Successful Upload Video",
            "video_path": str(vpath),
            "status": "published",
            "platform": "youtube"
        }
        upload_result = {
            "success": True,
            "video_id": "yt_vid_success_12345",
            "target_channel": "@hitverse001",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "youtube_url": "https://www.youtube.com/watch?v=yt_vid_success_12345",
            "verified_on_channel": True,
            "privacy_status": "private"
        }

        # Dry run first
        dry_res = self.cleaner.delete_published_local_video(draft, upload_result=upload_result, confirmed=False)
        self.assertTrue(dry_res["success"])
        self.assertTrue(dry_res["dry_run"])
        self.assertTrue(vpath.exists()) # Still exists in dry run

        # Confirmed execution
        exec_res = self.cleaner.delete_published_local_video(draft, upload_result=upload_result, confirmed=True)
        self.assertTrue(exec_res["success"])
        self.assertTrue(exec_res["deleted"])
        self.assertFalse(vpath.exists(), "Local MP4 must be deleted after verified successful upload")

    # 2. Failed upload preserving the local file
    def test_02_failed_upload_preserves_local_file(self):
        vpath = self._create_dummy_video("test_failed_upload_vid.mp4", "x" * 1024 * 50)
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_failed_002",
            "title": "Test Failed Upload Video",
            "video_path": str(vpath),
            "status": "failed",
            "platform": "youtube"
        }
        failed_result = {
            "success": False,
            "error": "QuotaExceededException: Daily YouTube quota reached",
            "target_channel": "@hitverse001"
        }

        res = self.cleaner.delete_published_local_video(draft, upload_result=failed_result, confirmed=True)
        self.assertFalse(res["success"])
        self.assertFalse(res.get("deleted", False))
        self.assertTrue(vpath.exists(), "Failed upload MUST preserve the local file")
        # Cleanup dummy
        vpath.unlink(missing_ok=True)

    # 3. Uncertain upload status preserving the local file
    def test_03_uncertain_status_preserves_local_file(self):
        vpath = self._create_dummy_video("test_uncertain_upload_vid.mp4", "x" * 1024 * 50)
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_uncertain_003",
            "title": "Test Uncertain Upload Video",
            "video_path": str(vpath),
            "status": "published",
            "platform": "youtube"
        }
        uncertain_result = {
            "success": True,
            "video_id": "yt_processing_99999",
            "target_channel": "@hitverse001",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "privacy_status": "processing",  # Platform still processing, status uncertain
            "verified_on_channel": False
        }

        res = self.cleaner.delete_published_local_video(draft, upload_result=uncertain_result, confirmed=True)
        self.assertFalse(res["success"])
        self.assertIn("uncertain", res.get("reason", "").lower())
        self.assertTrue(vpath.exists(), "Uncertain/processing upload MUST preserve the local file")
        # Cleanup dummy
        vpath.unlink(missing_ok=True)

    # 4. Unapproved video deletion
    def test_04_unapproved_video_deletion(self):
        vpath = self._create_dummy_video("test_unapproved_rejected_vid.mp4", "x" * 1024 * 80)
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_unapproved_004",
            "title": "Test Rejected Unapproved Video",
            "video_path": str(vpath),
            "status": "rejected",
            "approval_status": "rejected_by_human"
        }

        # Dry run check
        dry_res = self.cleaner.delete_unapproved_local_video(draft, confirmed=False)
        self.assertTrue(dry_res["success"])
        self.assertTrue(dry_res["dry_run"])
        self.assertTrue(vpath.exists())

        # Confirmed execution
        exec_res = self.cleaner.delete_unapproved_local_video(draft, confirmed=True)
        self.assertTrue(exec_res["success"])
        self.assertTrue(exec_res["deleted"])
        self.assertFalse(vpath.exists(), "Unapproved video file must be deleted when confirmed")

    # 5. Approved video preservation when another video is deleted
    def test_05_approved_video_preservation(self):
        approved_vpath = self._create_dummy_video("test_approved_preserved_vid.mp4", "x" * 1024 * 120)
        rejected_vpath = self._create_dummy_video("test_rejected_delete_target.mp4", "x" * 1024 * 60)

        # Approved draft cannot be deleted via unapproved endpoint
        approved_draft = {
            "id": "draft_test_approved_005",
            "title": "Approved Draft",
            "video_path": str(approved_vpath),
            "status": "published"
        }
        res_approved = self.cleaner.delete_unapproved_local_video(approved_draft, confirmed=True)
        self.assertFalse(res_approved["success"])
        self.assertTrue(approved_vpath.exists(), "Approved/published video must NOT be deleted via unapproved cleaner")

        # Rejected draft gets deleted
        rejected_draft = {
            "id": "draft_test_rejected_005",
            "title": "Rejected Draft",
            "video_path": str(rejected_vpath),
            "status": "rejected"
        }
        res_rejected = self.cleaner.delete_unapproved_local_video(rejected_draft, confirmed=True)
        self.assertTrue(res_rejected["success"])
        self.assertFalse(rejected_vpath.exists())
        self.assertTrue(approved_vpath.exists(), "Approved video must remain intact after unapproved video is deleted")

        # Cleanup dummy
        approved_vpath.unlink(missing_ok=True)

    # 6. Active job protection
    def test_06_active_job_protection(self):
        vpath = self._create_dummy_video("job_active_render_77777_episode.mp4", "active video bytes")
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_active_job_006",
            "title": "Active Job Video",
            "video_path": str(vpath),
            "status": "rejected"
        }

        # Mock active jobs
        orig_active = self.cleaner.get_active_job_ids
        self.cleaner.get_active_job_ids = lambda: ({"job_active_render_77777"}, set())
        try:
            res = self.cleaner.delete_unapproved_local_video(draft, confirmed=True)
            self.assertFalse(res["success"])
            self.assertIn("active", res.get("reason", "").lower())
            self.assertTrue(vpath.exists(), "Active job assets must be strictly shielded from deletion")
        finally:
            self.cleaner.get_active_job_ids = orig_active
            vpath.unlink(missing_ok=True)

    # 7. Retry protection
    def test_07_retry_protection(self):
        vpath = self._create_dummy_video("job_retry_needed_88888_clip.mp4", "retry video bytes")
        self.assertTrue(vpath.exists())

        draft = {
            "id": "draft_test_retry_007",
            "title": "Retry Video",
            "video_path": str(vpath),
            "status": "rejected"
        }

        # Mock failed jobs needing retry
        orig_active = self.cleaner.get_active_job_ids
        self.cleaner.get_active_job_ids = lambda: (set(), {"job_retry_needed_88888"})
        try:
            res = self.cleaner.delete_unapproved_local_video(draft, confirmed=True)
            self.assertFalse(res["success"])
            self.assertIn("retry", res.get("reason", "").lower())
            self.assertTrue(vpath.exists(), "Retry assets must be protected for re-renders")
        finally:
            self.cleaner.get_active_job_ids = orig_active
            vpath.unlink(missing_ok=True)

    # 8. Duplicate-file protection (File shared by another draft in staging)
    def test_08_duplicate_file_reference_protection(self):
        vpath = self._create_dummy_video("shared_multi_draft_video.mp4", "shared bytes")
        self.assertTrue(vpath.exists())

        stg_file = self.storage_dir / "publishing_staging.json"
        orig_content = stg_file.read_text("utf-8") if stg_file.exists() else None
        orig_db = json.loads(orig_content) if orig_content else {}

        # Synthesize another draft referencing the same video file
        synth_staging = {
            "staging": [
                {
                    "id": "draft_pending_another_user_001",
                    "title": "Another Pending Draft Sharing File",
                    "video_path": str(vpath),
                    "status": "staged_pending_approval"
                }
            ],
            "history": orig_db.get("history", [])
        }
        stg_file.write_text(json.dumps(synth_staging, indent=2), encoding="utf-8")

        try:
            # Attempt to delete draft 008 which points to the same file
            draft_to_clean = {
                "id": "draft_target_delete_008",
                "title": "Target To Delete",
                "video_path": str(vpath),
                "status": "rejected"
            }
            res = self.cleaner.delete_unapproved_local_video(draft_to_clean, confirmed=True)
            self.assertFalse(res["success"])
            self.assertIn("referenced by pending staged draft", res.get("reason", "").lower())
            self.assertTrue(vpath.exists(), "Shared/duplicate referenced video must not be deleted")
        finally:
            if orig_content is not None:
                stg_file.write_text(orig_content, encoding="utf-8")
            vpath.unlink(missing_ok=True)

    # 9. Publishing history retained after deletion
    def test_09_publishing_history_retained_after_deletion(self):
        vpath = self._create_dummy_video("test_history_retention_vid.mp4", "history bytes")
        stg_file = self.storage_dir / "publishing_staging.json"
        orig_content = stg_file.read_text("utf-8") if stg_file.exists() else None
        orig_db = json.loads(orig_content) if orig_content else {}

        draft_id = "draft_history_audit_009"
        history_item = {
            "id": draft_id,
            "title": "Historical Video",
            "video_path": str(vpath),
            "status": "published",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "local_file_deleted": False
        }
        mod_db = json.loads(json.dumps(orig_db))
        mod_db.setdefault("history", []).append(history_item)
        stg_file.write_text(json.dumps(mod_db, indent=2), encoding="utf-8")

        upload_result = {
            "success": True,
            "video_id": "yt_hist_12345",
            "target_channel": "@hitverse001",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "youtube_url": "https://www.youtube.com/watch?v=yt_hist_12345",
            "verified_on_channel": True,
            "privacy_status": "private"
        }

        try:
            res = self.cleaner.delete_published_local_video(history_item, upload_result=upload_result, confirmed=True)
            self.assertTrue(res["success"])
            self.assertTrue(res["deleted"])
            self.assertFalse(vpath.exists())

            # Verify history record is preserved in database!
            updated_db = json.loads(stg_file.read_text("utf-8"))
            retained_item = next((i for i in updated_db.get("history", []) if i["id"] == draft_id), None)
            self.assertIsNotNone(retained_item, "Draft history record must NEVER be deleted")
            self.assertTrue(retained_item["local_file_deleted"], "Must be flagged as local_file_deleted=True")
            self.assertEqual(retained_item["published_video_id"], "yt_hist_12345")
            self.assertEqual(retained_item["youtube_url"], "https://www.youtube.com/watch?v=yt_hist_12345")
        finally:
            if orig_content is not None:
                stg_file.write_text(orig_content, encoding="utf-8")
            vpath.unlink(missing_ok=True)

    # 10. Storage totals updated correctly
    def test_10_storage_totals_updated_correctly(self):
        uid = uuid.uuid4().hex[:8]
        vpath1 = self._create_dummy_video(f"stat_calc_video_1_{uid}.mp4", "x" * 1024 * 200) # 200 KB
        vpath2 = self._create_dummy_video(f"stat_calc_video_2_{uid}.mp4", "x" * 1024 * 300) # 300 KB

        stg_file = self.storage_dir / "publishing_staging.json"
        orig_content = stg_file.read_text("utf-8") if stg_file.exists() else None
        orig_db = json.loads(orig_content) if orig_content else {}

        item1 = {
            "id": f"draft_stat_001_{uid}",
            "title": "Stat Calc Published",
            "video_path": str(vpath1),
            "status": "published",
            "local_file_deleted": False
        }
        item2 = {
            "id": f"draft_stat_002_{uid}",
            "title": "Stat Calc Rejected",
            "video_path": str(vpath2),
            "status": "rejected",
            "local_file_deleted": False
        }
        mod_db = json.loads(json.dumps(orig_db))
        mod_db.setdefault("history", []).extend([item1, item2])
        stg_file.write_text(json.dumps(mod_db, indent=2), encoding="utf-8")

        try:
            summary_before = self.cleaner.get_post_publish_cleanup_summary()
            self.assertGreaterEqual(summary_before["published_eligible_count"], 1)
            self.assertGreaterEqual(summary_before["unapproved_eligible_count"], 1)
            bytes_before = summary_before["recoverable_bytes"]

            # Delete item 1
            up_res = {
                "success": True,
                "video_id": f"yt_stat_{uid}",
                "target_channel": "@hitverse001",
                "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
                "verified_on_channel": True,
                "privacy_status": "private"
            }
            del_res = self.cleaner.delete_published_local_video(item1, upload_result=up_res, confirmed=True)
            self.assertTrue(del_res["deleted"])

            summary_after = self.cleaner.get_post_publish_cleanup_summary()
            bytes_after = summary_after["recoverable_bytes"]
            self.assertEqual(bytes_after, bytes_before - del_res["freed_bytes"], "Storage recoverable totals must update accurately")
        finally:
            if orig_content is not None:
                stg_file.write_text(orig_content, encoding="utf-8")
            vpath1.unlink(missing_ok=True)
            vpath2.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
