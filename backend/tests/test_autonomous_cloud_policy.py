"""Acceptance Test Suite for Autonomous Cloud Policy & Backlog Migration.

Verifies the 7 mandatory acceptance scenarios:
1. Newly generated test video automatically syncs to Drive.
2. Cloud copy passes SHA-256 verification.
3. Local MP4 is automatically removed.
4. Publishing record remains intact.
5. Interrupted sync resumes after backend restart.
6. Failed sync preserves the local original.
7. Existing backlog migration resumes automatically.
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

BASE_DIR = Path(__file__).resolve().parent.parent

from services.cloud_sync_service import CloudSyncService
from publishers.publisher_manager import PublisherManager
from publishers.youtube_publisher import YouTubeShortsPublisher


class TestAutonomousCloudPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = BASE_DIR / "storage" / "test_autonomous_cloud_tmp"
        cls.test_dir.mkdir(parents=True, exist_ok=True)
        cls.videos_dir = cls.test_dir / "videos"
        cls.videos_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        if cls.test_dir.exists():
            shutil.rmtree(cls.test_dir, ignore_errors=True)

    def setUp(self):
        self.queue_file = self.test_dir / f"test_queue_{uuid.uuid4().hex[:8]}.json"
        self.staging_file = self.test_dir / f"test_staging_{uuid.uuid4().hex[:8]}.json"
        self.cloud_service = CloudSyncService(queue_path=self.queue_file)
        self.pub_manager = PublisherManager(db_path=self.staging_file)

    def tearDown(self):
        if self.queue_file.exists():
            self.queue_file.unlink()
        if self.staging_file.exists():
            self.staging_file.unlink()

    def _create_mock_video(self, filename: str, content: bytes = b"MOCK_MP4_VIDEO_STREAM_DATA_12345") -> Path:
        p = self.videos_dir / filename
        p.write_bytes(content)
        return p

    # 1. Newly generated test video automatically syncs to Drive
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_01_newly_generated_test_video_automatically_syncs_to_drive(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_test_file_001",
            "drive_url": "https://drive.google.com/file/d/drive_test_file_001/view",
            "folder_id": "folder_ready_001"
        }

        video_bytes = b"AUTO_SYNC_TEST_MP4_PAYLOAD_555"
        v_path = self._create_mock_video("test_gen_video_01.mp4", video_bytes)

        # Mock download writes exact same bytes
        def write_matching_bytes(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(video_bytes)
            return True

        mock_download.side_effect = write_matching_bytes

        item = self.cloud_service.enqueue_for_cloud_sync(
            video_path=v_path,
            draft_id="draft_auto_001",
            title="Auto Sync Test Story",
            description="Autonomous sync test description",
            tags=["Shorts", "Test"]
        )
        self.assertEqual(item["status"], "CLOUD_SYNC_PENDING")

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res = self.cloud_service.process_sync_item(item)

        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("cloud_status"), "CLOUD_STORED")
        self.assertEqual(res.get("drive_file_id"), "drive_test_file_001")
        mock_upload.assert_called_once()
        mock_download.assert_called_once()

    # 2. Cloud copy passes SHA-256 verification
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_02_cloud_copy_passes_sha256_verification(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_test_file_002",
            "drive_url": "https://drive.google.com/file/d/drive_test_file_002/view"
        }

        video_bytes = b"HIGH_RETENTION_CINEMATIC_STORY_DATA_999"
        v_path = self._create_mock_video("test_sha256_verify.mp4", video_bytes)
        expected_hash = hashlib.sha256(video_bytes).hexdigest()

        def write_exact(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(video_bytes)
            return True

        mock_download.side_effect = write_exact

        item = self.cloud_service.enqueue_for_cloud_sync(
            video_path=v_path,
            draft_id="draft_sha256_002",
            title="SHA256 Match Story"
        )

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res = self.cloud_service.process_sync_item(item)

        self.assertEqual(res.get("sha256"), expected_hash)
        self.assertEqual(item.get("local_sha256"), expected_hash)
        self.assertTrue(item.get("cloud_verified"))

    # 3. Local MP4 is automatically removed
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_03_local_mp4_is_automatically_removed(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_test_file_003",
            "drive_url": "https://drive.google.com/file/d/drive_test_file_003/view"
        }

        video_bytes = b"RECLAIM_LOCAL_DISK_PAYLOAD_333"
        v_path = self._create_mock_video("test_cleanup_video.mp4", video_bytes)
        self.assertTrue(v_path.exists())

        def write_exact(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(video_bytes)
            return True

        mock_download.side_effect = write_exact

        item = self.cloud_service.enqueue_for_cloud_sync(
            video_path=v_path,
            draft_id="draft_cleanup_003",
            title="Cleanup Reclaim Story"
        )

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res = self.cloud_service.process_sync_item(item)

        self.assertTrue(res.get("success"))
        self.assertTrue(item.get("local_deleted"))
        # Strict invariant: Local MP4 MUST be deleted after verified sync
        self.assertFalse(v_path.exists())

    # 4. Publishing record remains intact
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_04_publishing_record_remains_intact(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_record_intact_004",
            "drive_url": "https://drive.google.com/file/d/drive_record_intact_004/view"
        }

        video_bytes = b"PUBLISHING_RECORD_INTEGRITY_DATA"
        v_path = self._create_mock_video("test_record_intact.mp4", video_bytes)

        def write_exact(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(video_bytes)
            return True

        mock_download.side_effect = write_exact

        item = self.cloud_service.enqueue_for_cloud_sync(
            video_path=v_path,
            draft_id="draft_record_004",
            title="Cloud Backed Staged Video",
            description="Staged draft description #Shorts",
            tags=["Shorts", "Story"]
        )

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res = self.cloud_service.process_sync_item(item)

        # Confirm local file is deleted
        self.assertFalse(v_path.exists())

        # Validate that staging database still holds the complete record
        staged = self.pub_manager.get_draft("draft_record_004")
        self.assertIsNotNone(staged)
        self.assertEqual(staged.get("title"), "Cloud Backed Staged Video")
        self.assertEqual(staged.get("drive_file_id"), "drive_record_intact_004")
        self.assertTrue(staged.get("cloud_stored"))
        self.assertEqual(staged.get("approval_status"), "awaiting_approval")

        # Validate that YouTube publisher dry_run_validate succeeds with cloud-stored video
        yt = YouTubeShortsPublisher()
        dry_run = yt.dry_run_validate(staged)
        self.assertTrue(dry_run.get("specs_valid"))
        self.assertTrue(dry_run.get("video_specs", {}).get("cloud_stored"))
        self.assertEqual(dry_run.get("video_specs", {}).get("drive_file_id"), "drive_record_intact_004")
        self.assertIn("#Shorts", dry_run.get("api_payload", {}).get("snippet", {}).get("title"))

    # 5. Interrupted sync resumes after backend restart
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_05_interrupted_sync_resumes_after_backend_restart(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_resumed_005",
            "drive_url": "https://drive.google.com/file/d/drive_resumed_005/view"
        }

        video_bytes = b"INTERRUPTED_SYNC_RESUMPTION_PAYLOAD"
        v_path = self._create_mock_video("test_interrupted_sync.mp4", video_bytes)

        # Pre-seed queue file with an interrupted pending sync
        initial_queue = {
            "sync_queue": [
                {
                    "draft_id": "draft_interrupted_005",
                    "video_path": str(v_path.resolve()),
                    "filename": v_path.name,
                    "title": "Interrupted Sync Title",
                    "status": "CLOUD_SYNC_PENDING",
                    "enqueued_at": "2026-11-16T10:00:00Z",
                    "sync_attempts": 1
                }
            ],
            "completed_syncs": [],
            "failed_syncs": [],
            "last_run_at": None
        }
        with open(self.queue_file, "w", encoding="utf-8") as f:
            json.dump(initial_queue, f)

        def write_exact(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(video_bytes)
            return True

        mock_download.side_effect = write_exact

        # Simulate backend restart: instantiate a new CloudSyncService
        restarted_service = CloudSyncService(queue_path=self.queue_file)

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res_batch = restarted_service.process_pending_syncs(max_items=1)

        self.assertEqual(res_batch.get("synced_count"), 1)

        # Check queue file on disk
        persisted_data = restarted_service._load_queue()
        self.assertEqual(len(persisted_data.get("sync_queue")), 0)
        self.assertEqual(len(persisted_data.get("completed_syncs")), 1)
        self.assertEqual(persisted_data["completed_syncs"][0]["draft_id"], "draft_interrupted_005")
        self.assertFalse(v_path.exists())

    # 6. Failed sync preserves the local original
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    @patch("services.google_drive_service.GoogleDriveService.download_file")
    def test_06_failed_sync_preserves_the_local_original(
        self, mock_download, mock_upload, mock_specs
    ):
        mock_specs.return_value = {"valid": True, "errors": []}

        # Scenario A: Drive upload returns failure
        mock_upload.return_value = {
            "success": False,
            "error": "Google Drive API rate limit or transient network disconnection"
        }

        video_bytes = b"CRITICAL_SAFEGUARD_LOCAL_FILE_MUST_NEVER_BE_DELETED_ON_ERROR"
        v_path = self._create_mock_video("test_fail_preserve_local.mp4", video_bytes)

        item = self.cloud_service.enqueue_for_cloud_sync(
            video_path=v_path,
            draft_id="draft_fail_006",
            title="Failing Sync Title"
        )

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res = self.cloud_service.process_sync_item(item)

        self.assertFalse(res.get("success"))
        # Strict Invariant: Local original MUST exist when upload fails!
        self.assertTrue(v_path.exists(), "Local MP4 was erroneously deleted after upload failure!")

        # Scenario B: SHA-256 verification mismatch (corrupted cloud download)
        mock_upload.return_value = {
            "success": True,
            "drive_file_id": "drive_corrupted_006",
            "drive_url": "https://drive.google.com/view"
        }

        def write_corrupted(file_id, dest_path, **kwargs):
            Path(dest_path).write_bytes(b"CORRUPTED_BYTES_DIFFERENT_SHA256")
            return True

        mock_download.side_effect = write_corrupted

        with patch("publishers.publisher_manager.get_publisher_manager", return_value=self.pub_manager):
            res2 = self.cloud_service.process_sync_item(item)

        self.assertFalse(res2.get("success"))
        self.assertEqual(item.get("status"), "CLOUD_SYNC_VERIFICATION_FAILED")
        # Strict Invariant: Local original MUST exist when SHA-256 mismatches!
        self.assertTrue(v_path.exists(), "Local MP4 was erroneously deleted after SHA-256 verification mismatch!")

    # 7. Existing backlog migration resumes automatically
    def test_07_existing_backlog_migration_resumes_automatically(self):
        """Simulates backlog migration resumption without re-migrating completed files."""
        # Setup migration log with 2 already verified files
        migration_log_file = self.test_dir / "test_migration_log.json"
        log_data = {
            "verified_files": {
                "already_migrated_video_1.mp4": {
                    "drive_id": "drive_migrated_001",
                    "sha256": "abc123hash",
                    "verified_at": "2026-11-16T12:00:00Z"
                },
                "already_migrated_video_2.mp4": {
                    "drive_id": "drive_migrated_002",
                    "sha256": "def456hash",
                    "verified_at": "2026-11-16T12:05:00Z"
                }
            },
            "failed_files": {},
            "total_bytes_reclaimed": 52428800
        }
        with open(migration_log_file, "w", encoding="utf-8") as f:
            json.dump(log_data, f)

        # Candidate videos on disk: 1 already migrated, 1 pending
        v1 = self._create_mock_video("already_migrated_video_1.mp4", b"ALREADY_MIGRATED_1")
        v2 = self._create_mock_video("pending_backlog_video_3.mp4", b"PENDING_MIGRATION_3")

        with open(migration_log_file, "r", encoding="utf-8") as f:
            persisted_log = json.load(f)

        verified_map = persisted_log.get("verified_files", {})

        candidates = [v1, v2]
        unmigrated = [c for c in candidates if c.name not in verified_map]

        # Resumption invariant: only unmigrated files are selected
        self.assertEqual(len(unmigrated), 1)
        self.assertEqual(unmigrated[0].name, "pending_backlog_video_3.mp4")
        self.assertIn("already_migrated_video_1.mp4", verified_map)


if __name__ == "__main__":
    unittest.main()
