"""Publishing Reconciliation and State Integrity Service for VIRAL MACHINE 2.0.

Provides read-only audit and safe, non-destructive reconciliation of publishing drafts,
resolving contradictory states (e.g. dry-run simulations falsely marked as published)
while strictly preserving all video files, draft IDs, QC reports, and history.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("viral_machine.publishing_reconciliation")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
PUBLISHING_DB_PATH = STORAGE_DIR / "publishing_staging.json"
DRAFTS_LEGACY_PATH = STORAGE_DIR / "publishing_drafts.json"
TARGET_CHANNEL_ID = "UCHhRxmRU8Dgkzn0NzY9bpVA"
TARGET_CHANNEL_HANDLE = "@hitverse001"


class PublishingReconciliationService:
    """Audits and reconciles publishing records to guarantee state integrity."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or STORAGE_DIR
        self.db_path = self.storage_dir / "publishing_staging.json"
        self.drafts_path = self.storage_dir / "publishing_drafts.json"

    def _load_data(self) -> Dict[str, Any]:
        if not self.db_path.exists():
            return {"staging": [], "history": [], "dry_run_mode": True}
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to read publishing database {self.db_path}: {e}")
            return {"staging": [], "history": [], "dry_run_mode": True}

    def _save_data(self, data: Dict[str, Any]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def audit_records(self) -> Dict[str, Any]:
        """Performs a comprehensive read-only audit of all publishing records.
        Classifies records into:
        - confirmed_upload: verified YouTube video ID and channel confirmation
        - dry_run_simulation: explicitly dry_run=True and no video ID
        - staged_only: currently in active staging queue awaiting review
        - failed: recorded failure
        - rejected: rejected by operator
        - unverified: contradictory records claiming published status without a video ID
        """
        data = self._load_data()
        staging = data.get("staging", [])
        history = data.get("history", [])

        classified = {
            "confirmed_upload": [],
            "dry_run_simulation": [],
            "staged_only": [],
            "failed": [],
            "rejected": [],
            "unverified": [],
        }

        # 1. Audit Staging Queue
        for draft in staging:
            draft_id = draft.get("id") or draft.get("draft_id")
            classified["staged_only"].append({
                "draft_id": draft_id,
                "title": draft.get("title", ""),
                "status": draft.get("status", "staged"),
                "created_at": draft.get("created_at"),
                "video_path": draft.get("video_path")
            })

        # 2. Audit History Queue
        for item in history:
            item_id = item.get("id") or item.get("draft_id")
            status = item.get("status")
            dry_run = item.get("dry_run")
            result = item.get("result") or {}
            yt_res = result.get("youtube") if isinstance(result, dict) else {}

            video_id = (
                item.get("youtube_video_id")
                or (yt_res.get("video_id") if isinstance(yt_res, dict) else None)
                or item.get("video_id")
            )
            channel_id = (
                item.get("channel_id")
                or (yt_res.get("channel_id") if isinstance(yt_res, dict) else None)
            )

            is_rejected = status in ("rejected", "rejected_and_deleted")
            is_failed = status in ("failed", "upload_failed")
            has_valid_video_id = bool(video_id and isinstance(video_id, str) and len(video_id.strip()) >= 5)

            if is_rejected:
                classified["rejected"].append({
                    "draft_id": item_id,
                    "title": item.get("title", ""),
                    "reason": item.get("rejection_reason", "Operator rejected")
                })
            elif is_failed:
                classified["failed"].append({
                    "draft_id": item_id,
                    "title": item.get("title", ""),
                    "error": item.get("error", "Unknown error")
                })
            elif has_valid_video_id:
                classified["confirmed_upload"].append({
                    "draft_id": item_id,
                    "video_id": str(video_id).strip(),
                    "title": item.get("title", ""),
                    "channel_id": channel_id or TARGET_CHANNEL_ID,
                    "published_at": item.get("published_at"),
                    "privacy_status": item.get("published_privacy") or (yt_res.get("privacy_status") if isinstance(yt_res, dict) else "private"),
                    "youtube_url": f"https://www.youtube.com/watch?v={video_id}",
                    "shorts_url": f"https://www.youtube.com/shorts/{video_id}"
                })
            elif status == "published":
                # Critical Contradiction: Marked published but NO YouTube video ID exists!
                classified["unverified"].append({
                    "draft_id": item_id,
                    "title": item.get("title", ""),
                    "recorded_status": status,
                    "dry_run": dry_run,
                    "published_at": item.get("published_at"),
                    "reason": "Draft is marked as 'published' but contains no real YouTube video ID or upload response."
                })
            elif dry_run or status in ("dry_run_verified", "dry_run_completed"):
                classified["dry_run_simulation"].append({
                    "draft_id": item_id,
                    "title": item.get("title", ""),
                    "status": status,
                    "verified_at": item.get("verified_at") or item.get("created_at")
                })
            else:
                classified["unverified"].append({
                    "draft_id": item_id,
                    "title": item.get("title", ""),
                    "recorded_status": status,
                    "reason": "Draft has ambiguous publication metadata."
                })

        summary = {
            "total_staged": len(classified["staged_only"]),
            "total_history": len(history),
            "confirmed_uploads_count": len(classified["confirmed_upload"]),
            "unverified_publications_count": len(classified["unverified"]),
            "dry_run_simulations_count": len(classified["dry_run_simulation"]),
            "rejected_count": len(classified["rejected"]),
            "failed_count": len(classified["failed"]),
            "state_integrity_compromised": len(classified["unverified"]) > 0
        }

        return {
            "status": "success",
            "audit_timestamp": datetime.now(timezone.utc).isoformat(),
            "target_channel": {
                "handle": TARGET_CHANNEL_HANDLE,
                "channel_id": TARGET_CHANNEL_ID
            },
            "summary": summary,
            "classified_records": classified
        }

    def apply_reconciliation(self, dry_run: bool = True) -> Dict[str, Any]:
        """Applies non-destructive state repair to contradictory historical records.
        - Preserves all confirmed YouTube uploads (status 'published').
        - Migrates contradictory records (status 'published' but no video ID) to 'unverified'.
        - Sets published_at to None for unverified/simulated records (moves old timestamp to legacy_published_at_raw).
        - NEVER deletes video files, draft IDs, QC reports, or histories.
        """
        audit = self.audit_records()
        unverified_list = audit["classified_records"]["unverified"]
        unverified_ids = {u["draft_id"] for u in unverified_list}
        confirmed_list = audit["classified_records"]["confirmed_upload"]
        confirmed_ids = {c["draft_id"]: c["video_id"] for c in confirmed_list}

        if dry_run:
            return {
                "status": "dry_run",
                "message": f"Dry run audit: {len(unverified_ids)} contradictory records flagged for status migration to 'unverified'. No files or data modified.",
                "audit_summary": audit["summary"],
                "flagged_draft_ids": list(unverified_ids)
            }

        data = self._load_data()
        modified_count = 0

        for item in data.get("history", []):
            item_id = item.get("id") or item.get("draft_id")
            if item_id in confirmed_ids:
                # Normalize confirmed upload: ensure dry_run is False and youtube_video_id is populated
                item["dry_run"] = False
                item["youtube_video_id"] = confirmed_ids[item_id]
                item["status"] = "published"
            elif item_id in unverified_ids:
                # Migrate state without deleting historical data
                item["status"] = "unverified"
                item["approval_status"] = "unverified_no_video_id"
                item["reconciliation_status"] = "reconciled_from_contradictory_published"
                item["reconciled_at"] = datetime.now(timezone.utc).isoformat()
                if item.get("published_at"):
                    item["legacy_published_at_raw"] = item["published_at"]
                    item["published_at"] = None  # Clear false published_at timestamp
                item["youtube_video_id"] = None
                modified_count += 1

        self._save_data(data)
        logger.info(f"Reconciliation applied: {modified_count} contradictory publishing records migrated to 'unverified'.")

        return {
            "status": "applied",
            "modified_count": modified_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": f"Successfully reconciled {modified_count} contradictory records. Real uploads preserved, fake publication states corrected.",
            "audit_summary": self.audit_records()["summary"]
        }


_reconciler_instance: Optional[PublishingReconciliationService] = None

def get_reconciliation_service() -> PublishingReconciliationService:
    global _reconciler_instance
    if _reconciler_instance is None:
        _reconciler_instance = PublishingReconciliationService()
    return _reconciler_instance
