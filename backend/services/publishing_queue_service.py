"""Persistent Autonomous Publishing Queue & Self-Recovery Service for Viral Machine (ViralVerse).

Coordinates:
- Strict FIFO queue processing with concurrency = 1 (strictly sequential).
- Lifecycle state transitions across:
  RENDERED -> CLOUD_STORED -> AWAITING_APPROVAL -> APPROVED / READY_TO_PUBLISH
  -> UPLOADING -> UPLOADED -> PUBLISHED / FAILED / UPLOAD_BLOCKED.
- Self-recovering execution: when circuit breaker allows publishing (CLOSED or HALF_OPEN),
  resumes the next approved draft in queue order.
- Immediate halt upon any channel or API quota restriction.
- Safe public/private privacy enforcement (never changes private to public without explicit consent).
- Survives backend restarts.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("viral_machine.publishing_queue")

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLISHING_DB_PATH = BASE_DIR / "storage" / "publishing_staging.json"


class PublishingQueueService:
    """Manages sequential queue processing and self-recovering publishing execution."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or PUBLISHING_DB_PATH
        self._lock = threading.Lock()

    def _load_db(self) -> Dict[str, Any]:
        try:
            if self.db_path.exists():
                with open(self.db_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading publishing DB from {self.db_path}: {e}")
        return {"staging": [], "history": [], "dry_run_mode": True}

    def _save_db(self, data: Dict[str, Any]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_queue_summary(self) -> Dict[str, Any]:
        """Provides full breakdown of drafts across all lifecycle states."""
        db = self._load_db()
        staging = db.get("staging", [])
        history = db.get("history", [])

        counts = {
            "ready_to_publish": 0,
            "awaiting_approval": 0,
            "blocked_by_channel_limit": 0,
            "blocked_by_api_quota": 0,
            "upload_blocked": 0,
            "uploading": 0,
            "published": 0,
            "failed": 0,
            "uncertain_uploads": 0,
            "unattempted_queued": 0,
            "dry_run_completed": 0,
            "unverified": 0,
            "rejected": 0
        }

        from services.publishing_circuit_breaker import get_circuit_breaker
        can_pub, block_reason = get_circuit_breaker().check_can_publish()

        for item in staging:
            st = item.get("status", "staged")
            app_st = item.get("approval_status", "")

            if st == "uploading":
                counts["uploading"] += 1
            elif st == "upload_blocked":
                counts["upload_blocked"] += 1
                if "channel" in (item.get("error") or "").lower():
                    counts["blocked_by_channel_limit"] += 1
                elif "quota" in (item.get("error") or "").lower():
                    counts["blocked_by_api_quota"] += 1
            elif app_st == "approved" or st in ("approved", "ready_to_publish"):
                counts["ready_to_publish"] += 1
            elif st in ("staged", "awaiting_approval") or app_st == "awaiting_approval":
                counts["awaiting_approval"] += 1
                counts["unattempted_queued"] += 1
            else:
                counts["unattempted_queued"] += 1

        for item in history:
            st = item.get("status", "")
            if st == "published":
                counts["published"] += 1
            elif st == "failed":
                counts["failed"] += 1
            elif st == "uncertain_upload":
                counts["uncertain_uploads"] += 1
            elif st in ("dry_run_completed", "dry_run_verified"):
                counts["dry_run_completed"] += 1
            elif st == "unverified":
                counts["unverified"] += 1
            elif st in ("rejected", "rejected_and_deleted"):
                counts["rejected"] += 1

        return {
            "status": "success",
            "counts": counts,
            "total_staging": len(staging),
            "total_history": len(history),
            "publishing_allowed": can_pub,
            "block_reason": block_reason
        }

    def list_queue_items(
        self,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Lists pending queue items in order."""
        db = self._load_db()
        items = db.get("staging", [])
        if status:
            items = [i for i in items if i.get("status") == status or i.get("approval_status") == status]
        return items[:limit]

    def trigger_recovery_cycle(self) -> Dict[str, Any]:
        """Self-recovering publishing cycle.
        If circuit breaker is CLOSED or HALF_OPEN and queue is not paused:
        picks the next APPROVED / READY_TO_PUBLISH draft and attempts single sequential upload.
        """
        # Guard with lock to guarantee strict concurrency = 1
        if not self._lock.acquire(blocking=False):
            return {
                "status": "busy",
                "message": "Another upload or queue worker is currently in-flight."
            }

        try:
            from services.publishing_circuit_breaker import get_circuit_breaker
            cb = get_circuit_breaker()
            can_pub, block_reason = cb.check_can_publish(platform="youtube", channel_id="UCHhRxmRU8Dgkzn0NzY9bpVA")
            if not can_pub:
                return {
                    "status": "blocked",
                    "reason": block_reason
                }

            db = self._load_db()
            staging = db.get("staging", [])

            # Find next approved draft ready to publish
            candidate = None
            for item in staging:
                is_approved = (
                    item.get("approval_status") == "approved" or
                    item.get("status") in ("approved", "ready_to_publish")
                )
                if is_approved and item.get("status") != "uploading":
                    candidate = item
                    break

            if not candidate:
                return {
                    "status": "idle",
                    "message": "No approved drafts ready for autonomous publishing."
                }

            draft_id = candidate.get("id")
            logger.info(f"Self-recovering publishing engine executing next approved draft: {draft_id}")

            from publishers.publisher_manager import get_publisher_manager
            mgr = get_publisher_manager()

            # Execute sequential publication (respecting original privacy setting)
            privacy_setting = candidate.get("metadata", {}).get("privacy_status") or candidate.get("published_privacy") or "private"
            pub_res = mgr.approve_draft(
                draft_id=draft_id,
                dry_run=False,
                human_approved=True,
                privacy_status=privacy_setting
            )

            # If this upload was blocked or failed with non-retryable error, halt queue
            if pub_res.get("status") == "upload_blocked" or pub_res.get("blocked_by_circuit_breaker"):
                logger.warning(f"Recovery attempt halted by circuit breaker for draft {draft_id}.")
                return {
                    "status": "halted",
                    "draft_id": draft_id,
                    "result": pub_res
                }

            return {
                "status": "attempted",
                "draft_id": draft_id,
                "result": pub_res
            }

        finally:
            self._lock.release()


_queue_svc_instance: Optional[PublishingQueueService] = None

def get_publishing_queue_service(db_path: Optional[Path] = None) -> PublishingQueueService:
    global _queue_svc_instance
    if _queue_svc_instance is None or db_path is not None:
        _queue_svc_instance = PublishingQueueService(db_path=db_path)
    return _queue_svc_instance
