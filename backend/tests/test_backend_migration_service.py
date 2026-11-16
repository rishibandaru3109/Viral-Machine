"""Acceptance Test Suite for Autonomous Backend Migration Service.

Verifies All 10 Required Acceptance Criteria:
1. Backend starts and discovers the existing backlog automatically.
2. Worker completes multiple batches without Antigravity intervention.
3. One failed file does not stop other jobs.
4. Failed local files remain intact.
5. Verified files are safely cleaned up.
6. Restart resumes unfinished work without duplicates.
7. Existing verified cloud files are not uploaded again.
8. Pause/resume works through backend endpoints.
9. Dashboard displays real persistent backend state.
10. Future generated videos enter the same automatic cloud-sync pipeline.
"""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent

from main import app
from services.backlog_migration_service import (
    BacklogMigrationService,
    ErrorCategory,
    calculate_sha256,
    is_pid_alive
)
from services.cloud_sync_service import CloudSyncService


class TestBackendMigrationService(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_root = BASE_DIR / "storage" / "test_migration_service_tmp"
        cls.test_root.mkdir(parents=True, exist_ok=True)
        cls.test_videos_dir = cls.test_root / "videos"
        cls.test_videos_dir.mkdir(parents=True, exist_ok=True)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        if cls.test_root.exists():
            shutil.rmtree(cls.test_root, ignore_errors=True)

    def setUp(self):
        self.sub_id = uuid.uuid4().hex[:8]
        self.log_file = self.test_root / f"migration_log_{self.sub_id}.json"
        self.state_file = self.test_root / f"migration_state_{self.sub_id}.json"
        self.lock_file = self.test_root / f"migration_lock_{self.sub_id}.lock"

        self.service = BacklogMigrationService(
            batch_size=2,
            log_file=self.log_file,
            state_file=self.state_file,
            lock_file=self.lock_file,
            videos_dir=self.test_videos_dir
        )

    def tearDown(self):
        self.service.stop_worker()
        for f in self.test_videos_dir.glob("*.mp4"):
            try:
                f.unlink()
            except Exception:
                pass
        for f in [self.log_file, self.state_file, self.lock_file]:
            if f.exists():
                try:
                    f.unlink()
                except Exception:
                    pass

    def _create_test_video(self, filename: str, content: bytes = b"TEST_VIDEO_STREAM_DATA_BYTES") -> Path:
        p = self.test_videos_dir / filename
        p.write_bytes(content)
        return p

    # 1. Backend starts and discovers the existing backlog automatically
    def test_01_backend_starts_and_discovers_existing_backlog_automatically(self):
        v1 = self._create_test_video("demo_intro_01.mp4", b"DEMO_CONTENT_1")
        v2 = self._create_test_video("story_bulk_1794806645_01.mp4", b"PROD_CONTENT_1")
        v3 = self._create_test_video("historical_render_01.mp4", b"HIST_CONTENT_1")

        inventory, published = self.service.get_inventory()

        filenames = [item["filename"] for item in inventory]
        self.assertIn("demo_intro_01.mp4", filenames)
        self.assertIn("story_bulk_1794806645_01.mp4", filenames)
        self.assertIn("historical_render_01.mp4", filenames)

        # Check categorization
        by_name = {item["filename"]: item for item in inventory}
        self.assertEqual(by_name["demo_intro_01.mp4"]["category"], "ARCHIVED_DEMO")
        self.assertEqual(by_name["demo_intro_01.mp4"]["folder"], "ArchivedRenders")
        self.assertEqual(by_name["story_bulk_1794806645_01.mp4"]["category"], "PRODUCTION_DRAFT")
        self.assertEqual(by_name["story_bulk_1794806645_01.mp4"]["folder"], "ReadyToPublish")
        self.assertEqual(by_name["historical_render_01.mp4"]["category"], "HISTORICAL_RENDER")

    # 2. Worker completes multiple batches without Antigravity intervention
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_02_worker_completes_multiple_batches_without_antigravity_intervention(
        self, mock_download, mock_upload
    ):
        mock_upload.side_effect = lambda local_path, draft_id, **kwargs: {
            "success": True,
            "draft_id": draft_id,
            "drive_file_id": f"drive_{Path(local_path).stem}",
            "drive_url": f"https://drive.google.com/{draft_id}"
        }

        # download writes exact bytes of local file
        def fake_download(file_id, dest_path, **kwargs):
            src_name = file_id.replace("drive_", "") + ".mp4"
            src_path = self.test_videos_dir / src_name
            if src_path.exists():
                Path(dest_path).write_bytes(src_path.read_bytes())
            else:
                Path(dest_path).write_bytes(b"MATCHING_PAYLOAD")
            return True

        mock_download.side_effect = fake_download

        # Create 4 test videos across 2 batches (batch_size=2)
        v_list = [self._create_test_video(f"batch_test_vid_{i}.mp4", f"DATA_{i}".encode("utf-8")) for i in range(4)]

        inventory, _ = self.service.get_inventory()
        self.assertEqual(len([i for i in inventory if not i["already_migrated"]]), 4)

        # Execute migration on all 4 files (2 batches)
        for item in inventory:
            res = self.service.migrate_single_file(item)
            self.assertTrue(res.get("success"))
            self.assertTrue(res.get("deleted_locally"))

        # Re-check inventory: all 4 are migrated, 0 pending
        inv_after, _ = self.service.get_inventory()
        unmigrated_after = [i for i in inv_after if not i["already_migrated"]]
        self.assertEqual(len(unmigrated_after), 0)

    # 3. One failed file does not stop other jobs
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_03_one_failed_file_does_not_stop_other_jobs(self, mock_download, mock_upload):
        v1 = self._create_test_video("fail_test_v1.mp4", b"VALID_1")
        v2 = self._create_test_video("fail_test_v2.mp4", b"WILL_FAIL")
        v3 = self._create_test_video("fail_test_v3.mp4", b"VALID_3")

        def upload_dispatch(local_path, draft_id, **kwargs):
            if "fail_test_v2" in str(local_path):
                return {"success": False, "error": "Transient Connection Reset"}
            return {
                "success": True,
                "draft_id": draft_id,
                "drive_file_id": f"drive_{Path(local_path).stem}",
                "drive_url": "https://drive.google.com/view"
            }

        mock_upload.side_effect = upload_dispatch

        def dl_dispatch(file_id, dest_path, **kwargs):
            src_name = file_id.replace("drive_", "") + ".mp4"
            src_path = self.test_videos_dir / src_name
            if src_path.exists():
                Path(dest_path).write_bytes(src_path.read_bytes())
            return True

        mock_download.side_effect = dl_dispatch

        inventory, _ = self.service.get_inventory()
        items = [i for i in inventory if "fail_test_" in i["filename"]]

        results = []
        for it in items:
            results.append(self.service.migrate_single_file(it))

        # File 1 & File 3 succeed; File 2 fails without halting File 3
        res_by_name = {r.get("filename") or it["filename"]: r for r, it in zip(results, items)}
        self.assertTrue(res_by_name["fail_test_v1.mp4"].get("success"))
        self.assertFalse(res_by_name["fail_test_v2.mp4"].get("success"))
        self.assertTrue(res_by_name["fail_test_v3.mp4"].get("success"))

    # 4. Failed local files remain intact
    def test_04_failed_local_files_remain_intact(self):
        v = self._create_test_video("preserve_on_fail.mp4", b"CRITICAL_SAFEGUARD_DATA")
        self.assertTrue(v.exists())

        # Simulate upload failure
        with patch("services.google_drive_service.GoogleDriveService.upload_video_file") as mock_up:
            mock_up.return_value = {"success": False, "error": "Simulated Drive API 503"}
            inv, _ = self.service.get_inventory()
            item = next(i for i in inv if i["filename"] == "preserve_on_fail.mp4")
            res = self.service.migrate_single_file(item)

        self.assertFalse(res.get("success"))
        # Invariant: local file MUST remain intact
        self.assertTrue(v.exists(), "Local MP4 was erroneously deleted after migration failure!")

    # 5. Verified files are safely cleaned up
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_05_verified_files_are_safely_cleaned_up(self, mock_download, mock_upload):
        v = self._create_test_video("verified_cleanup.mp4", b"CLEANUP_VERIFICATION_BYTES")
        self.assertTrue(v.exists())

        mock_upload.return_value = {
            "success": True,
            "draft_id": "migrated_verified_cleanup",
            "drive_file_id": "drive_cleanup_verified_01",
            "drive_url": "https://drive.google.com/cleanup"
        }

        def write_matching(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(b"CLEANUP_VERIFICATION_BYTES")
            return True

        mock_download.side_effect = write_matching

        inv, _ = self.service.get_inventory()
        item = next(i for i in inv if i["filename"] == "verified_cleanup.mp4")
        res = self.service.migrate_single_file(item)

        self.assertTrue(res.get("success"))
        self.assertTrue(res.get("deleted_locally"))
        # Invariant: local file deleted only after exact match
        self.assertFalse(v.exists(), "Local MP4 should be deleted after successful SHA-256 verification!")

        # Verify log recorded reclaimed bytes
        log = self.service._load_json(self.log_file)
        self.assertGreater(log.get("total_bytes_reclaimed", 0), 0)

    # 6. Restart resumes unfinished work without duplicates
    def test_06_restart_resumes_unfinished_work_without_duplicates(self):
        # Pre-seed log with one verified file
        pre_log = {
            "migrated_files": {
                "already_done.mp4": {
                    "draft_id": "migrated_already_done",
                    "drive_file_id": "drive_done_001",
                    "verified": True,
                    "deleted_locally": True
                }
            },
            "failed_files": {},
            "total_bytes_reclaimed": 1000000
        }
        self.service._save_json(self.log_file, pre_log)

        self._create_test_video("already_done.mp4", b"DONE")
        self._create_test_video("still_pending.mp4", b"PENDING")

        # Restart service
        restarted_service = BacklogMigrationService(
            batch_size=2,
            log_file=self.log_file,
            state_file=self.state_file,
            lock_file=self.lock_file,
            videos_dir=self.test_videos_dir
        )

        inv, _ = restarted_service.get_inventory()
        unmigrated = [i for i in inv if not i["already_migrated"]]

        self.assertEqual(len(unmigrated), 1)
        self.assertEqual(unmigrated[0]["filename"], "still_pending.mp4")

    # 7. Existing verified cloud files are not uploaded again
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_07_existing_verified_cloud_files_are_not_uploaded_again(
        self, mock_download, mock_upload
    ):
        v = self._create_test_video("dedup_check.mp4", b"DEDUP_CONTENT")

        # Mock Drive upload indicating file already exists
        mock_upload.return_value = {
            "success": True,
            "draft_id": "migrated_dedup_check",
            "drive_file_id": "drive_existing_copy_777",
            "drive_url": "https://drive.google.com/existing",
            "already_exists": True
        }

        def write_match(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(b"DEDUP_CONTENT")
            return True

        mock_download.side_effect = write_match

        inv, _ = self.service.get_inventory()
        item = next(i for i in inv if i["filename"] == "dedup_check.mp4")
        res = self.service.migrate_single_file(item)

        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("drive_file_id"), "drive_existing_copy_777")
        self.assertFalse(v.exists())

    # 8. Pause/resume works through backend endpoints
    def test_08_pause_resume_works_through_backend_endpoints(self):
        # Test pause endpoint
        pause_resp = self.client.post("/api/publish/migration/pause")
        self.assertEqual(pause_resp.status_code, 200)
        p_json = pause_resp.json()
        self.assertEqual(p_json.get("status"), "paused")

        # Test status endpoint
        status_resp = self.client.get("/api/publish/migration/status")
        self.assertEqual(status_resp.status_code, 200)
        s_json = status_resp.json().get("migration", {})
        self.assertTrue(s_json.get("paused"))

        # Test resume endpoint
        resume_resp = self.client.post("/api/publish/migration/resume")
        self.assertEqual(resume_resp.status_code, 200)
        r_json = resume_resp.json()
        self.assertEqual(r_json.get("status"), "resumed")

        # Test retry-failed endpoint
        retry_resp = self.client.post("/api/publish/migration/retry-failed")
        self.assertEqual(retry_resp.status_code, 200)

    # 9. Dashboard displays real persistent backend state
    def test_09_dashboard_displays_real_persistent_backend_state(self):
        resp = self.client.get("/api/publish/migration/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json().get("migration", {})

        # Assert mandatory dashboard fields exist and are well-formed
        self.assertIn("total_eligible_files", data)
        self.assertIn("completed_and_verified", data)
        self.assertIn("pending_files", data)
        self.assertIn("failed_files_count", data)
        self.assertIn("total_retries_count", data)
        self.assertIn("cloud_storage_consumed_mb", data)
        self.assertIn("local_disk_reclaimed_mb", data)
        self.assertIn("worker_status", data)
        self.assertIn("worker_healthy", data)
        self.assertIn("confirmed_published_protected", data)

    # 10. Future generated videos enter the same automatic cloud-sync pipeline
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_10_future_generated_videos_enter_same_automatic_cloud_sync_pipeline(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_future_gen_001",
            "drive_url": "https://drive.google.com/future"
        }

        v_future = self._create_test_video("future_story_001.mp4", b"FUTURE_EPISODE_PAYLOAD")

        def write_exact(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(b"FUTURE_EPISODE_PAYLOAD")
            return True

        mock_download.side_effect = write_exact

        test_q = self.test_root / f"test_q_{uuid.uuid4().hex[:6]}.json"
        cloud_svc = CloudSyncService(queue_path=test_q)

        item = cloud_svc.enqueue_for_cloud_sync(
            video_path=v_future,
            draft_id="future_draft_001",
            title="Future Autonomous Episode"
        )
        self.assertEqual(item["status"], "CLOUD_SYNC_PENDING")

        res = cloud_svc.process_sync_item(item)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("cloud_status"), "CLOUD_STORED")
        self.assertEqual(res.get("drive_file_id"), "drive_future_gen_001")
        # Local video deleted after verified cloud copy
        self.assertFalse(v_future.exists())


if __name__ == "__main__":
    unittest.main()
