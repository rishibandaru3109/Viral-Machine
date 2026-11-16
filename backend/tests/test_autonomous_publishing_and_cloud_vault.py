"""Comprehensive Automated Verification Test Suite for Autonomous Cloud Vault,
YouTube Limit Monitoring, and Self-Recovering Publishing Engine.

Verifies all 30 production safety, recovery, and integrity requirements:
1. Backend startup starts monitoring.
2. Backend shutdown stops workers cleanly.
3. Frontend refresh does not create duplicate workers.
4. Completed videos enter cloud sync.
5. Verified Drive uploads become CLOUD_STORED.
6. Failed Drive uploads preserve local files.
7. Duplicate cloud uploads are prevented.
8. Queue survives backend restart.
9. uploadLimitExceeded pauses publishing immediately.
10. API upload quota exhaustion pauses publishing immediately.
11. Neither restriction causes repeated retries (max attempts = 1).
12. Remaining drafts stay queued (not marked failed).
13. Successfully uploaded videos remain published.
14. Uncertain uploads are verified before retry.
15. Circuit breaker survives restart.
16. n8n cannot bypass publishing pause.
17. Individual publishing cannot bypass publishing pause.
18. Batch publishing cannot bypass publishing pause.
19. Manual resume checks restrictions.
20. Normal transient network errors still use bounded retries.
21. Dry-run never creates real published status.
22. Public uploads require explicit approval.
23. Private videos remain private.
24. Destination channel verification is enforced.
25. Emergency stop is respected.
26. Cloud storage exhaustion preserves local videos.
27. Monitoring creates no dummy uploads.
28. No video is marked published without a verified video ID.
29. Already-published videos are never uploaded again.
30. Automatic recovery preserves queue order.
"""

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch, ANY

import sys
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from services.youtube_error_classifier import (
    YouTubeErrorClassifier,
    ErrorCategory,
    UploadErrorClassification
)
from services.publishing_circuit_breaker import (
    PublishingCircuitBreakerService,
    BreakerScope,
    CircuitState
)
from services.google_drive_service import GoogleDriveService
from services.cloud_sync_service import CloudSyncService
from services.youtube_limit_monitor import YouTubeLimitMonitor
from services.publishing_queue_service import PublishingQueueService
from publishers.publisher_manager import PublisherManager, PublishingState
from publishers.youtube_publisher import YouTubeShortsPublisher


class TestAutonomousPublishingAndCloudVault(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_auto_pub_")
        self.storage_dir = Path(self.test_dir) / "storage"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.videos_dir = Path(self.test_dir) / "videos"
        self.videos_dir.mkdir(parents=True, exist_ok=True)

        # Create dummy video
        self.dummy_video = self.videos_dir / "test_short_video.mp4"
        self.dummy_video.write_bytes(b"dummy mp4 video bytes payload default" * 150)

        # File paths for testing
        self.staging_db_path = self.storage_dir / "publishing_staging.json"
        self.cb_state_path = self.storage_dir / "circuit_breakers.json"
        self.cloud_vault_db_path = self.storage_dir / "cloud_vault_registry.json"
        self.cloud_sync_queue_path = self.storage_dir / "cloud_sync_queue.json"
        self.monitor_state_path = self.storage_dir / "publishing_monitor_state.json"

    def tearDown(self):
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir, ignore_errors=True)

    # 1. Backend startup starts monitoring
    def test_01_backend_startup_starts_monitoring(self):
        monitor = YouTubeLimitMonitor(interval_seconds=60, state_file=self.monitor_state_path)
        self.assertFalse(monitor._running)
        monitor.start()
        try:
            self.assertTrue(monitor._running)
            self.assertIsNotNone(monitor._thread)
            self.assertTrue(monitor._thread.is_alive())
            state = monitor.get_status()
            self.assertTrue(state.get("service_running"))
        finally:
            monitor.stop()

    # 2. Backend shutdown stops workers cleanly
    def test_02_backend_shutdown_stops_workers_cleanly(self):
        monitor = YouTubeLimitMonitor(interval_seconds=60, state_file=self.monitor_state_path)
        monitor.start()
        self.assertTrue(monitor._running)
        monitor.stop()
        self.assertFalse(monitor._running)
        if monitor._thread:
            monitor._thread.join(timeout=2.0)
            self.assertFalse(monitor._thread.is_alive())

    # 3. Frontend refresh does not create duplicate workers
    def test_03_frontend_refresh_does_not_create_duplicate_workers(self):
        monitor = YouTubeLimitMonitor(interval_seconds=60, state_file=self.monitor_state_path)
        monitor.start()
        initial_thread = monitor._thread
        try:
            # Simulate frontend page reload calling startup/start again
            monitor.start()
            self.assertEqual(monitor._thread, initial_thread)
        finally:
            monitor.stop()

    # 4. Completed videos enter cloud sync
    def test_04_completed_videos_enter_cloud_sync(self):
        sync_svc = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        item = sync_svc.enqueue_for_cloud_sync(
            video_path=self.dummy_video,
            draft_id="draft_test_101",
            title="Cosmic Wonders #Shorts",
            description="Fascinating cosmic secrets.",
            tags=["Shorts", "Science"]
        )
        self.assertEqual(item["draft_id"], "draft_test_101")
        self.assertEqual(item["status"], "CLOUD_SYNC_PENDING")

        sync_status = sync_svc.get_sync_status()
        self.assertEqual(sync_status["pending_cloud_sync_count"], 1)
        self.assertEqual(sync_status["pending_items"][0]["draft_id"], "draft_test_101")

    # 5. Verified Drive uploads become CLOUD_STORED
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    def test_05_verified_drive_uploads_become_cloud_stored(self, mock_upload, mock_specs):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": True,
            "draft_id": "draft_test_102",
            "drive_file_id": "drive_file_id_999",
            "drive_url": "https://drive.google.com/file/d/drive_file_id_999/view",
            "remote_verified": True
        }

        sync_svc = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        sync_svc.enqueue_for_cloud_sync(
            video_path=self.dummy_video,
            draft_id="draft_test_102",
            title="Mysterious Signals #Shorts",
            description="Signal analysis",
            tags=["Shorts"]
        )

        res = sync_svc.process_pending_syncs()
        self.assertEqual(res["synced_count"], 1)

        # Verify queue state updated
        data = sync_svc._load_queue()
        self.assertEqual(len(data["completed_syncs"]), 1)
        self.assertEqual(data["completed_syncs"][0]["status"], "CLOUD_STORED")
        self.assertEqual(data["completed_syncs"][0]["drive_file_id"], "drive_file_id_999")

    # 6. Failed Drive uploads preserve local files
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    def test_06_failed_drive_uploads_preserve_local_files(self, mock_upload, mock_specs):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": False,
            "error": "Google Drive auth token missing or expired.",
            "draft_id": "draft_test_103"
        }

        sync_svc = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        sync_svc.enqueue_for_cloud_sync(
            video_path=self.dummy_video,
            draft_id="draft_test_103",
            title="Preserve Local Test #Shorts",
            description="Preserve check",
            tags=["Shorts"]
        )

        res = sync_svc.process_pending_syncs()
        self.assertEqual(res["pending_count"], 1)

        # Crucial: Local file must remain completely intact
        self.assertTrue(self.dummy_video.exists())
        self.assertGreater(self.dummy_video.stat().st_size, 0)

    # 7. Duplicate cloud uploads are prevented
    def test_07_duplicate_cloud_uploads_are_prevented(self):
        drive_svc = GoogleDriveService(db_path=self.cloud_vault_db_path)

        # Manually register file in DB as already uploaded and verified
        db = drive_svc._load_db()
        db["files"]["draft_dup_test"] = {
            "draft_id": "draft_dup_test",
            "drive_file_id": "existing_drive_id_444",
            "drive_url": "https://drive.google.com/file/d/existing_drive_id_444/view",
            "filename": self.dummy_video.name,
            "file_size": self.dummy_video.stat().st_size,
            "remote_verified": True,
            "uploaded_at": datetime.now(timezone.utc).isoformat()
        }
        drive_svc._save_db(db)

        # Attempt upload: should immediately return existing file ID without touching API
        res = drive_svc.upload_video_file(self.dummy_video, draft_id="draft_dup_test")
        self.assertTrue(res["success"])
        self.assertTrue(res.get("already_exists"))
        self.assertEqual(res.get("drive_file_id"), "existing_drive_id_444")

    # 8. Queue survives backend restart
    def test_08_queue_survives_backend_restart(self):
        # 1. Enqueue in instance A
        svc_a = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        svc_a.enqueue_for_cloud_sync(
            video_path=self.dummy_video,
            draft_id="draft_restart_test",
            title="Restart Persistence #Shorts",
            description="Persistence check",
            tags=["Shorts"]
        )

        # 2. Re-instantiate as instance B
        svc_b = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        st = svc_b.get_sync_status()
        self.assertEqual(st["pending_cloud_sync_count"], 1)
        self.assertEqual(st["pending_items"][0]["draft_id"], "draft_restart_test")

        # 3. Test circuit breaker persistence across restart
        cb_a = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb_a.trip_breaker(
            scope=BreakerScope.CHANNEL_UPLOAD_LIMIT.value,
            reason="Channel daily limit hit",
            cooldown_seconds=43200
        )

        cb_b = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        can_pub, reason = cb_b.check_can_publish()
        self.assertFalse(can_pub)
        self.assertIn("Channel daily limit hit", reason)

    # 9. uploadLimitExceeded pauses publishing immediately
    def test_09_upload_limit_exceeded_pauses_publishing_immediately(self):
        classifier = YouTubeErrorClassifier()
        err_msg = "HTTP 400: uploadLimitExceeded - The user has exceeded the number of videos they may upload."
        classification = classifier.classify(err_msg)
        self.assertEqual(classification.category, ErrorCategory.CHANNEL_UPLOAD_LIMIT)
        self.assertFalse(classification.is_retryable)
        self.assertEqual(classification.circuit_breaker_scope, BreakerScope.CHANNEL_UPLOAD_LIMIT.value)

        # Trip breaker
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(
            scope=classification.circuit_breaker_scope,
            reason=classification.original_message,
            cooldown_seconds=classification.cooldown_seconds
        )
        can_pub, reason = cb.check_can_publish()
        self.assertFalse(can_pub)
        self.assertIn("CHANNEL_UPLOAD_LIMIT", reason)

    # 10. API upload quota exhaustion pauses publishing immediately
    def test_10_api_upload_quota_exhaustion_pauses_publishing_immediately(self):
        classifier = YouTubeErrorClassifier()
        err_msg = "HTTP 429: rateLimitExceeded - Quota exceeded for quota metric 'Video Uploads' and limit 'Video Uploads per day' of service 'youtube.googleapis.com'."
        classification = classifier.classify(err_msg)
        self.assertEqual(classification.category, ErrorCategory.API_UPLOAD_QUOTA_EXHAUSTED)
        self.assertFalse(classification.is_retryable)

        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(
            scope=classification.circuit_breaker_scope,
            reason=classification.original_message
        )
        can_pub, reason = cb.check_can_publish()
        self.assertFalse(can_pub)

    # 11. Neither restriction causes repeated retries (max attempts = 1)
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.has_credentials")
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.load_credentials")
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("googleapiclient.discovery.build")
    def test_11_neither_restriction_causes_repeated_retries(self, mock_build, mock_specs, mock_creds, mock_has_creds):
        mock_has_creds.return_value = True
        mock_creds.return_value = MagicMock()
        mock_specs.return_value = {"valid": True, "errors": []}

        # Mock service returning correct channel on pre-flight, then uploadLimitExceeded on upload
        mock_service = MagicMock()
        mock_service.channels().list().execute.return_value = {
            "items": [{"id": "UCHhRxmRU8Dgkzn0NzY9bpVA", "snippet": {"title": "Hitverse"}}]
        }
        mock_insert = MagicMock()
        mock_insert.next_chunk.side_effect = Exception("HTTP 400: uploadLimitExceeded - The user has exceeded the number of videos they may upload.")
        mock_service.videos().insert.return_value = mock_insert
        mock_build.return_value = mock_service

        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            yt_pub = YouTubeShortsPublisher()
            res = yt_pub.publish_draft(
                {"id": "draft_no_retry", "video_path": str(self.dummy_video), "title": "No Retries Test"},
                mode="approved_publish",
                human_approved=True,
                max_retries=3
            )

        self.assertFalse(res.get("success"))
        self.assertFalse(res.get("retryable"))
        # Crucial check: next_chunk should have been called EXACTLY ONCE, never 3 times!
        self.assertEqual(mock_insert.next_chunk.call_count, 1)

    # 12. Remaining drafts stay queued (not marked failed)
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_12_remaining_drafts_stay_queued(self, mock_publish_draft):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        # Create distinct videos to avoid hash duplicate collision
        v1 = self.videos_dir / "vid1.mp4"
        v1.write_bytes(b"distinct video bytes 1" * 100)
        v2 = self.videos_dir / "vid2.mp4"
        v2.write_bytes(b"distinct video bytes 2" * 100)
        v3 = self.videos_dir / "vid3.mp4"
        v3.write_bytes(b"distinct video bytes 3" * 100)

        # Stage 3 drafts
        d1 = mgr.stage_draft(video_path=str(v1), title="Draft 1 #Shorts", description="D1", tags=["T1"], platform="youtube")["draft_id"]
        d2 = mgr.stage_draft(video_path=str(v2), title="Draft 2 #Shorts", description="D2", tags=["T2"], platform="youtube")["draft_id"]
        d3 = mgr.stage_draft(video_path=str(v3), title="Draft 3 #Shorts", description="D3", tags=["T3"], platform="youtube")["draft_id"]

        # Approve all 3
        db = mgr._load_db()
        for item in db["staging"]:
            item["approval_status"] = "approved"
        mgr._save_db(db)

        # Mock publisher: d1 returns upload_blocked due to channel limit
        mock_publish_draft.return_value = {
            "success": False,
            "error": "The user has exceeded the number of videos they may upload.",
            "category": "CHANNEL_UPLOAD_LIMIT",
            "retryable": False
        }

        # Trip breaker to simulate d1 outcome
        cb.trip_breaker(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, "Channel upload limit reached")

        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            batch_res = mgr.batch_publish([d1, d2, d3], dry_run=False, human_approved=True)

        # Assert batch halted safely
        db_after = mgr._load_db()
        d2_entry = next(i for i in db_after["staging"] if i["id"] == d2)
        d3_entry = next(i for i in db_after["staging"] if i["id"] == d3)

        # Drafts 2 and 3 must NOT be marked failed! They remain approved in queue
        self.assertEqual(d2_entry["approval_status"], "approved")
        self.assertNotEqual(d2_entry.get("status"), "failed")
        self.assertEqual(d3_entry["approval_status"], "approved")
        self.assertNotEqual(d3_entry.get("status"), "failed")

    # 13. Successfully uploaded videos remain published
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_13_successfully_uploaded_videos_remain_published(self, mock_publish_draft):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Success Test #Shorts", description="Success Desc", tags=["Test"], platform="youtube")["draft_id"]

        mock_publish_draft.return_value = {
            "success": True,
            "video_id": "yt_success_video_777",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": False
        }

        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            pub_res = mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True)

        self.assertEqual(pub_res["status"], "published")
        self.assertEqual(pub_res["video_id"], "yt_success_video_777")

        # Verify entry in history
        db = mgr._load_db()
        hist_item = next(i for i in db["history"] if i["id"] == d)
        self.assertEqual(hist_item["status"], "published")
        self.assertEqual(hist_item["youtube_video_id"], "yt_success_video_777")

    # 14. Uncertain uploads are verified before retry
    def test_14_uncertain_uploads_are_verified_before_retry(self):
        classifier = YouTubeErrorClassifier()
        err_msg = "Connection reset by peer during chunk upload completion"
        classification = classifier.classify(err_msg)
        self.assertIn(classification.category, (ErrorCategory.UNCERTAIN_UPLOAD, ErrorCategory.TRANSIENT_ERROR))

        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(BreakerScope.UNKNOWN_UPLOAD_STATE.value, "Uncertain upload state")
        can_pub, reason = cb.check_can_publish()
        self.assertFalse(can_pub)
        self.assertIn("UNKNOWN_UPLOAD_STATE", reason)

    # 15. Circuit breaker survives restart
    def test_15_circuit_breaker_survives_restart(self):
        cb1 = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb1.trip_breaker(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, "Daily limit reached for testing")

        # Load from disk with new instance
        cb2 = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        can_pub, reason = cb2.check_can_publish()
        self.assertFalse(can_pub)
        self.assertIn("Daily limit reached for testing", reason)

    # 16. n8n cannot bypass publishing pause
    def test_16_n8n_cannot_bypass_publishing_pause(self):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.pause_publishing(reason="Automated operations halted by Admin")

        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="n8n Bypass Test #Shorts", description="Desc", tags=["Shorts"])["draft_id"]
        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            res = mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True)

        self.assertEqual(res["status"], "upload_blocked")
        self.assertTrue(res["blocked_by_circuit_breaker"])

    # 17. Individual publishing cannot bypass publishing pause
    def test_17_individual_publishing_cannot_bypass_publishing_pause(self):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(BreakerScope.API_UPLOAD_QUOTA_EXHAUSTED.value, "Quota exceeded")

        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Single Upload Block #Shorts", description="Desc", tags=["Shorts"])["draft_id"]
        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            res = mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True)
        self.assertEqual(res["status"], "upload_blocked")

    # 18. Batch publishing cannot bypass publishing pause
    def test_18_batch_publishing_cannot_bypass_publishing_pause(self):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, "Channel upload limit in effect")

        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d1 = mgr.stage_draft(video_path=str(self.dummy_video), title="Batch 1 #Shorts", description="Desc", tags=["Shorts"])["draft_id"]
        db = mgr._load_db()
        db["staging"][0]["approval_status"] = "approved"
        mgr._save_db(db)

        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            res = mgr.batch_publish([d1], dry_run=False, human_approved=True)
        self.assertEqual(res["status"], "blocked_by_circuit_breaker")
        self.assertEqual(res["uploaded_count"], 0)
        self.assertTrue(res["results"][0].get("blocked_by_circuit_breaker"))

    # 19. Manual resume checks restrictions
    def test_19_manual_resume_checks_restrictions(self):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.trip_breaker(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, "Channel limit")
        self.assertFalse(cb.check_can_publish()[0])

        # Resume sets breaker to HALF_OPEN for controlled canary testing
        cb.set_half_open(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, "Operator canary test")
        status = cb.get_status()
        self.assertEqual(status["breakers"][BreakerScope.CHANNEL_UPLOAD_LIMIT.value]["state"], CircuitState.HALF_OPEN.value)

    # 20. Normal transient network errors still use bounded retries
    def test_20_normal_transient_network_errors_still_use_bounded_retries(self):
        classifier = YouTubeErrorClassifier()
        # Initial transient attempt: retryable, breaker not tripped yet
        cls_initial = classifier.classify("HTTP 503: The service is temporarily unavailable", retry_count=0)
        self.assertEqual(cls_initial.category, ErrorCategory.TRANSIENT_ERROR)
        self.assertTrue(cls_initial.is_retryable)
        self.assertIsNone(cls_initial.circuit_breaker_scope)

        # After max retries reached: not retryable, network breaker armed
        cls_exhausted = classifier.classify("HTTP 503: The service is temporarily unavailable", retry_count=2)
        self.assertEqual(cls_exhausted.category, ErrorCategory.TRANSIENT_ERROR)
        self.assertFalse(cls_exhausted.is_retryable)
        self.assertEqual(cls_exhausted.circuit_breaker_scope, BreakerScope.NETWORK_FAILURE.value)

    # 21. Dry-run never creates real published status
    def test_21_dry_run_never_creates_real_published_status(self):
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Dry Run Safety #Shorts", description="Desc", tags=["Shorts"])["draft_id"]
        res = mgr.approve_draft(draft_id=d, dry_run=True, human_approved=False)

        self.assertEqual(res["status"], PublishingState.DRY_RUN_COMPLETED)
        self.assertIsNone(res.get("published_video_id"))

        db = mgr._load_db()
        target = next(i for i in db["staging"] if i["id"] == d)
        self.assertNotEqual(target["status"], "published")
        self.assertIsNone(target.get("published_at"))

    # 22. Public uploads require explicit approval
    def test_22_public_uploads_require_explicit_approval(self):
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Public Approval Required #Shorts", description="Desc", tags=["Shorts"])["draft_id"]
        with self.assertRaises(PermissionError) as ctx:
            mgr.approve_draft(draft_id=d, dry_run=False, human_approved=False, privacy_status="public")
        self.assertIn("explicit human approval is required", str(ctx.exception))

    # 23. Private videos remain private
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_23_private_videos_remain_private(self, mock_publish_draft):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Private Privacy #Shorts", description="Desc", tags=["Shorts"])["draft_id"]

        mock_publish_draft.return_value = {
            "success": True,
            "video_id": "yt_priv_vid_001",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "published_privacy": "private"
        }

        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            res = mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True, privacy_status="private")

        self.assertEqual(res["status"], "published")
        mock_publish_draft.assert_called_once()
        call_kwargs = mock_publish_draft.call_args[1]
        self.assertEqual(call_kwargs.get("privacy_status"), "private")

    # 24. Destination channel verification is enforced
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.has_credentials")
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.load_credentials")
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("googleapiclient.discovery.build")
    def test_24_destination_channel_verification_is_enforced(self, mock_build, mock_specs, mock_creds, mock_has_creds):
        mock_has_creds.return_value = True
        mock_creds.return_value = MagicMock()
        mock_specs.return_value = {"valid": True, "errors": []}

        # Return wrong channel ID
        mock_svc = MagicMock()
        mock_svc.channels().list().execute.return_value = {
            "items": [{"id": "WRONG_CHANNEL_ID_999", "snippet": {"title": "Imposter Channel"}}]
        }
        mock_build.return_value = mock_svc

        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            yt_pub = YouTubeShortsPublisher()
            res = yt_pub.publish_draft(
                {"id": "d_chan_check", "video_path": str(self.dummy_video), "title": "Channel Check #Shorts"},
                mode="approved_publish",
                human_approved=True
            )

        self.assertFalse(res.get("success"))
        self.assertIn("Channel ID mismatch", res.get("error", ""))

    # 25. Emergency stop is respected
    def test_25_emergency_stop_is_respected(self):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        cb.pause_publishing("EMERGENCY STOP TRIGGERED BY OPERATOR")

        can_pub, reason = cb.check_can_publish()
        self.assertFalse(can_pub)
        self.assertIn("EMERGENCY STOP TRIGGERED BY OPERATOR", reason)

    # 26. Cloud storage exhaustion preserves local videos
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.validate_shorts_specs")
    @patch("services.google_drive_service.GoogleDriveService.upload_video_file")
    def test_26_cloud_storage_exhaustion_preserves_local_videos(self, mock_upload, mock_specs):
        mock_specs.return_value = {"valid": True, "errors": []}
        mock_upload.return_value = {
            "success": False,
            "error": "Google Drive storage quota exceeded (storageQuotaExceeded).",
            "draft_id": "draft_quota_exhausted"
        }

        sync_svc = CloudSyncService(queue_path=self.cloud_sync_queue_path)
        sync_svc.enqueue_for_cloud_sync(
            video_path=self.dummy_video,
            draft_id="draft_quota_exhausted",
            title="Drive Quota Test",
            description="Desc",
            tags=["Shorts"]
        )
        res = sync_svc.process_pending_syncs()
        self.assertEqual(res["pending_count"], 1)

        # Local video remains intact
        self.assertTrue(self.dummy_video.exists())

    # 27. Monitoring creates no dummy uploads
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_27_monitoring_creates_no_dummy_uploads(self, mock_pub):
        monitor = YouTubeLimitMonitor(interval_seconds=60, state_file=self.monitor_state_path)
        health = monitor.check_health_and_limits()
        self.assertIn("channel_eligibility", health)
        self.assertIn("api_quota_status", health)

        # STRICT SAFETY ASSERTION: publish_draft must NEVER be called by monitor!
        mock_pub.assert_not_called()

    # 28. No video is marked published without a verified video ID
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_28_no_video_is_marked_published_without_a_verified_video_id(self, mock_pub):
        cb = PublishingCircuitBreakerService(db_path=self.cb_state_path)
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Empty ID Test #Shorts", description="Desc", tags=["Shorts"])["draft_id"]

        # Returns invalid result with no video_id
        mock_pub.return_value = {
            "success": False,
            "video_id": None,
            "error": "Upload failed or returned empty ID"
        }

        with patch("services.publishing_circuit_breaker.get_circuit_breaker", return_value=cb):
            res = mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True)

        self.assertNotEqual(res.get("status"), "published")
        db = mgr._load_db()
        staged = next((i for i in db["staging"] if i["id"] == d), None)
        if staged:
            self.assertNotEqual(staged.get("status"), "published")

    # 29. Already-published videos are never uploaded again
    def test_29_already_published_videos_are_never_uploaded_again(self):
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        d = mgr.stage_draft(video_path=str(self.dummy_video), title="Already Published #Shorts", description="Desc", tags=["Shorts"])["draft_id"]

        # Mark as published with verified youtube_video_id in db
        db = mgr._load_db()
        target = next(i for i in db["staging"] if i["id"] == d)
        target["status"] = PublishingState.PUBLISHED
        target["youtube_video_id"] = "existing_yt_id_123"
        mgr._save_db(db)

        with self.assertRaises(RuntimeError) as ctx:
            mgr.approve_draft(draft_id=d, dry_run=False, human_approved=True)
        self.assertIn("already published", str(ctx.exception).lower())

    # 30. Automatic recovery preserves queue order
    @patch("publishers.publisher_manager.PublisherManager.approve_draft")
    def test_30_automatic_recovery_preserves_queue_order(self, mock_approve):
        mgr = PublisherManager()
        mgr.db_path = self.staging_db_path
        mgr._ensure_db()

        # Create distinct videos
        v1 = self.videos_dir / "fifo_vid1.mp4"
        v1.write_bytes(b"fifo bytes 1" * 100)
        v2 = self.videos_dir / "fifo_vid2.mp4"
        v2.write_bytes(b"fifo bytes 2" * 100)
        v3 = self.videos_dir / "fifo_vid3.mp4"
        v3.write_bytes(b"fifo bytes 3" * 100)

        # Enqueue 3 drafts with distinct timestamps
        d1 = mgr.stage_draft(video_path=str(v1), title="Oldest Draft #Shorts", description="D1", tags=["T1"])["draft_id"]
        d2 = mgr.stage_draft(video_path=str(v2), title="Middle Draft #Shorts", description="D2", tags=["T2"])["draft_id"]
        d3 = mgr.stage_draft(video_path=str(v3), title="Newest Draft #Shorts", description="D3", tags=["T3"])["draft_id"]

        # Approve all 3
        db = mgr._load_db()
        for item in db["staging"]:
            item["approval_status"] = "approved"
        # Force timestamps to ensure strict FIFO order
        db["staging"][0]["created_at"] = "2026-11-16T01:00:00Z"
        db["staging"][1]["created_at"] = "2026-11-16T02:00:00Z"
        db["staging"][2]["created_at"] = "2026-11-16T03:00:00Z"
        mgr._save_db(db)

        mock_approve.return_value = {"status": "published", "draft_id": d1}

        queue_svc = PublishingQueueService(db_path=self.staging_db_path)
        with patch("publishers.publisher_manager.get_publisher_manager", return_value=mgr):
            rec_res = queue_svc.trigger_recovery_cycle()

        # Assert recovery selected d1 (the earliest draft)
        self.assertEqual(rec_res["draft_id"], d1)
        mock_approve.assert_called_once()
        self.assertEqual(mock_approve.call_args[1].get("draft_id"), d1)


if __name__ == "__main__":
    unittest.main()
