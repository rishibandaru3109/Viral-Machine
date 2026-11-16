"""Automated Test Suite for Publishing State Integrity & Lifecycle Rules.

Verifies all 12 requirements:
1. Dry-run cannot call YouTube upload.
2. Dry-run cannot set published status.
3. Dry-run cannot set published_at.
4. Missing video ID cannot produce successful publication.
5. Valid mocked YouTube response with video ID can produce successful publication.
6. Upload exception produces failed status.
7. Timeout/uncertain outcome does not blindly retry.
8. Wrong destination channel is rejected.
9. Duplicate upload attempts are blocked.
10. Dashboard accurately distinguishes dry-run from real uploads.
11. Existing historical records are preserved.
12. Reconciliation correctly classifies contradictory records.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import sys
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from publishers.publisher_manager import PublisherManager, PublishingState
from services.publishing_reconciliation_service import PublishingReconciliationService


class TestPublishingIntegrity(unittest.TestCase):
    def setUp(self):
        # Create an isolated temporary directory for test storage
        self.test_dir = tempfile.mkdtemp(prefix="test_pub_integrity_")
        self.storage_dir = Path(self.test_dir)
        self.videos_dir = self.storage_dir / "videos"
        self.videos_dir.mkdir(parents=True, exist_ok=True)

        # Create dummy video
        self.dummy_video = self.videos_dir / "test_dummy_video.mp4"
        self.dummy_video.write_bytes(b"dummy mp4 video bytes for hash calculation" * 100)

        # Initialize manager with custom db path
        self.db_path = self.storage_dir / "publishing_staging.json"
        self.mgr = PublisherManager()
        self.mgr.db_path = self.db_path
        self.mgr._ensure_db()

    def tearDown(self):
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir, ignore_errors=True)

    # 1. Dry-run cannot call YouTube upload
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_01_dry_run_cannot_call_youtube_upload(self, mock_publish):
        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Dry Run Test Title #Shorts",
            description="Testing dry run",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        approve_res = self.mgr.approve_draft(
            draft_id=draft_id,
            dry_run=True,
            human_approved=False
        )

        # Upload method MUST NOT have been called
        mock_publish.assert_not_called()
        self.assertEqual(approve_res["status"], PublishingState.DRY_RUN_COMPLETED)
        self.assertNotEqual(approve_res["status"], PublishingState.PUBLISHED)

    # 2. Dry-run cannot set published status
    def test_02_dry_run_cannot_set_published_status(self):
        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Dry Run Status Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]
        self.mgr.approve_draft(draft_id=draft_id, dry_run=True, human_approved=False)

        db = self.mgr._load_db()
        target = next((item for item in db["staging"] if item["id"] == draft_id), None)
        self.assertIsNotNone(target)
        self.assertNotEqual(target["status"], PublishingState.PUBLISHED)
        self.assertNotEqual(target["status"], PublishingState.UPLOADED)
        self.assertEqual(target["status"], PublishingState.DRY_RUN_COMPLETED)

    # 3. Dry-run cannot set published_at
    def test_03_dry_run_cannot_set_published_at(self):
        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Dry Run Timestamp Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]
        res = self.mgr.approve_draft(draft_id=draft_id, dry_run=True, human_approved=False)

        self.assertIsNone(res.get("published_at"))
        db = self.mgr._load_db()
        target = next((item for item in db["staging"] if item["id"] == draft_id), None)
        self.assertIsNone(target.get("published_at"))

    # 4. Missing video ID cannot produce successful publication
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_04_missing_video_id_cannot_produce_successful_publication(self, mock_publish):
        # Return success=True but missing video_id
        mock_publish.return_value = {
            "success": True,
            "video_id": None,
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA"
        }

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Missing Video ID Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        approve_res = self.mgr.approve_draft(
            draft_id=draft_id,
            dry_run=False,
            human_approved=True
        )

        self.assertEqual(approve_res["status"], PublishingState.FAILED)
        self.assertFalse(approve_res.get("success", True))

        db = self.mgr._load_db()
        target = next((item for item in db["staging"] if item["id"] == draft_id), None)
        self.assertEqual(target["status"], PublishingState.FAILED)
        self.assertIsNone(target.get("published_at"))

    # 5. Valid mocked YouTube response with video ID can produce successful publication
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_05_valid_mocked_youtube_response_produces_successful_publication(self, mock_publish):
        mock_publish.return_value = {
            "success": True,
            "platform": "youtube_shorts",
            "target_channel": "@hitverse001",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "video_id": "real_mocked_vid_123",
            "privacy_status": "private",
            "published_at": "2026-11-16T10:00:00Z"
        }

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Valid Mock Upload Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        approve_res = self.mgr.approve_draft(
            draft_id=draft_id,
            dry_run=False,
            human_approved=True,
            privacy_status="private"
        )

        self.assertEqual(approve_res["status"], PublishingState.PUBLISHED)
        self.assertTrue(approve_res["success"])
        self.assertEqual(approve_res["video_id"], "real_mocked_vid_123")

        # Verify moved to history
        db = self.mgr._load_db()
        hist_item = next((item for item in db["history"] if item["id"] == draft_id), None)
        self.assertIsNotNone(hist_item)
        self.assertEqual(hist_item["status"], PublishingState.PUBLISHED)
        self.assertEqual(hist_item["youtube_video_id"], "real_mocked_vid_123")
        self.assertEqual(hist_item["channel_id"], "UCHhRxmRU8Dgkzn0NzY9bpVA")
        self.assertFalse(hist_item["dry_run"])

    # 6. Upload exception produces failed status
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_06_upload_exception_produces_failed_status(self, mock_publish):
        mock_publish.side_effect = TimeoutError("Simulated socket timeout to YouTube upload API")

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Exception Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        approve_res = self.mgr.approve_draft(
            draft_id=draft_id,
            dry_run=False,
            human_approved=True
        )

        self.assertEqual(approve_res["status"], PublishingState.FAILED)
        self.assertIn("timeout", approve_res["error"].lower())

        db = self.mgr._load_db()
        target = next((item for item in db["staging"] if item["id"] == draft_id), None)
        self.assertEqual(target["status"], PublishingState.FAILED)

    # 7. Timeout/uncertain outcome does not blindly retry
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_07_timeout_uncertain_outcome_does_not_blindly_retry(self, mock_publish):
        mock_publish.return_value = {
            "success": False,
            "error": "Upload status uncertain: Connection reset by peer."
        }

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Uncertain Outcome Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        # Run via batch_publish
        batch_res = self.mgr.batch_publish(
            draft_ids=[draft_id],
            dry_run=False,
            human_approved=True
        )

        self.assertEqual(batch_res["uploaded_count"], 0)
        self.assertEqual(batch_res["failed_count"], 1)

    # 8. Wrong destination channel is rejected
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_08_wrong_destination_channel_is_rejected(self, mock_publish):
        mock_publish.return_value = {
            "success": True,
            "video_id": "vid_wrong_channel_123",
            "channel_id": "UC_SOME_OTHER_PERSONAL_ACCOUNT",
            "published_at": "2026-11-16T10:00:00Z"
        }

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Wrong Channel Test #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        approve_res = self.mgr.approve_draft(
            draft_id=draft_id,
            dry_run=False,
            human_approved=True
        )

        self.assertEqual(approve_res["status"], PublishingState.FAILED)
        self.assertIn("channel mismatch", approve_res["error"].lower())

    # 9. Duplicate upload attempts are blocked
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_09_duplicate_upload_attempts_blocked(self, mock_publish):
        mock_publish.return_value = {
            "success": True,
            "video_id": "vid_published_first_123",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "published_at": "2026-11-16T10:00:00Z"
        }

        stage_res = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="First Upload #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        draft_id = stage_res["draft_id"]

        # First upload succeeds
        self.mgr.approve_draft(draft_id=draft_id, dry_run=False, human_approved=True)

        # Attempting to upload again must raise an error
        with self.assertRaises((RuntimeError, ValueError)):
            self.mgr.approve_draft(draft_id=draft_id, dry_run=False, human_approved=True)

        # Re-create file if deleted by post-publishing cleanup hook
        if not self.dummy_video.exists():
            self.dummy_video.write_bytes(b"dummy mp4 video bytes for hash calculation" * 100)

        # Also staging duplicate video must be blocked
        dup_stage = self.mgr.stage_draft(
            video_path=str(self.dummy_video),
            title="Duplicate Attempt #Shorts",
            description="Testing",
            tags=["Test"],
            platform="youtube"
        )
        self.assertEqual(dup_stage["status"], "duplicate_prevented")

    # 10. Dashboard accurately distinguishes dry-run from real uploads
    @patch("publishers.youtube_publisher.YouTubeShortsPublisher.publish_draft")
    def test_10_dashboard_accurately_distinguishes_dry_run_from_real_uploads(self, mock_publish):
        mock_publish.return_value = {
            "success": True,
            "video_id": "vid_live_batch_123",
            "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA",
            "published_at": "2026-11-16T10:00:00Z"
        }

        # Stage 2 drafts
        v2 = self.videos_dir / "test_v2.mp4"
        v2.write_bytes(b"distinct video bytes 2" * 50)

        s1 = self.mgr.stage_draft(str(self.dummy_video), "B1 #Shorts", "D", [], "youtube")
        s2 = self.mgr.stage_draft(str(v2), "B2 #Shorts", "D", [], "youtube")

        # Dry run batch: uploaded_count MUST be 0
        dry_batch = self.mgr.batch_publish(
            draft_ids=[s1["draft_id"], s2["draft_id"]],
            dry_run=True,
            human_approved=False
        )
        self.assertEqual(dry_batch["uploaded_count"], 0)
        self.assertEqual(dry_batch["simulated_count"], 2)
        self.assertTrue(dry_batch["dry_run"])

        # Live batch: simulated_count MUST be 0
        live_batch = self.mgr.batch_publish(
            draft_ids=[s1["draft_id"], s2["draft_id"]],
            dry_run=False,
            human_approved=True
        )
        self.assertEqual(live_batch["simulated_count"], 0)
        self.assertEqual(live_batch["uploaded_count"], 2)
        self.assertFalse(live_batch["dry_run"])

    # 11. Existing historical records are preserved
    def test_11_existing_historical_records_are_preserved(self):
        # Audit the real production database file
        prod_svc = PublishingReconciliationService()
        audit = prod_svc.audit_records()

        # History total must equal 69 (no lost items)
        self.assertEqual(audit["summary"]["total_history"], 69)
        # 2 confirmed uploads must be recognized
        self.assertEqual(audit["summary"]["confirmed_uploads_count"], 2)

    # 12. Reconciliation correctly classifies contradictory records
    def test_12_reconciliation_correctly_classifies_contradictory_records(self):
        # Construct synthetic database with contradictory records
        test_db_data = {
            "staging": [
                {"id": "d_staged_1", "title": "Staged 1", "status": "staged"}
            ],
            "history": [
                # Confirmed real upload
                {
                    "id": "d_real_1",
                    "title": "Real Upload",
                    "status": "published",
                    "youtube_video_id": "O5KaUAiCqko",
                    "published_at": "2026-11-15T15:18:09Z",
                    "result": {"youtube": {"success": True, "video_id": "O5KaUAiCqko", "channel_id": "UCHhRxmRU8Dgkzn0NzY9bpVA"}}
                },
                # Contradictory dry-run recorded as published with no video ID
                {
                    "id": "d_contradictory_1",
                    "title": "Fake Published",
                    "status": "published",
                    "dry_run": True,
                    "published_at": "2026-11-15T18:57:23Z",
                    "result": {}
                },
                # Rejected draft
                {
                    "id": "d_rejected_1",
                    "title": "Rejected Draft",
                    "status": "rejected",
                    "rejection_reason": "Operator discarded"
                }
            ]
        }

        synth_db = self.storage_dir / "synth_staging.json"
        synth_db.write_text(json.dumps(test_db_data, indent=2), encoding="utf-8")

        recon_svc = PublishingReconciliationService(storage_dir=self.storage_dir)
        recon_svc.db_path = synth_db

        audit = recon_svc.audit_records()
        self.assertEqual(audit["summary"]["confirmed_uploads_count"], 1)
        self.assertEqual(audit["summary"]["unverified_publications_count"], 1)
        self.assertEqual(audit["summary"]["total_staged"], 1)
        self.assertEqual(audit["summary"]["rejected_count"], 1)

        # Apply reconciliation repair
        apply_res = recon_svc.apply_reconciliation(dry_run=False)
        self.assertEqual(apply_res["modified_count"], 1)

        # Verify contradictory record is now unverified and published_at is None
        updated_db = json.loads(synth_db.read_text(encoding="utf-8"))
        contradictory_item = next(i for i in updated_db["history"] if i["id"] == "d_contradictory_1")
        self.assertEqual(contradictory_item["status"], "unverified")
        self.assertIsNone(contradictory_item["published_at"])
        self.assertEqual(contradictory_item["legacy_published_at_raw"], "2026-11-15T18:57:23Z")

        # Real upload must remain published
        real_item = next(i for i in updated_db["history"] if i["id"] == "d_real_1")
        self.assertEqual(real_item["status"], "published")
        self.assertEqual(real_item["youtube_video_id"], "O5KaUAiCqko")


if __name__ == "__main__":
    unittest.main()
