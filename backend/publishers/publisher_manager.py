"""Publishing Manager for VIRAL MACHINE 2.0 (ViralVerse).

Coordinates multi-platform publishing (YouTube Shorts, Instagram Reels)
with mandatory staging, duplicate upload prevention, and safe draft/dry-run enforcement.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

logger = logging.getLogger("viral_machine.publisher_manager")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
PUBLISHING_DB_PATH = STORAGE_DIR / "publishing_staging.json"
EMERGENCY_STOP_LOCK = STORAGE_DIR / "emergency_stop.lock"


class PublishingState:
    """Strict lifecycle states for ViralVerse Publishing Architecture."""
    RENDERED = "rendered"
    CLOUD_SYNC_PENDING = "cloud_sync_pending"
    CLOUD_STORED = "cloud_stored"
    STAGED = "staged"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    READY_TO_PUBLISH = "ready_to_publish"
    UPLOAD_BLOCKED = "upload_blocked"
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    PUBLISHED = "published"
    FAILED = "failed"
    UNCERTAIN_UPLOAD = "uncertain_upload"
    DRY_RUN_COMPLETED = "dry_run_completed"
    UNVERIFIED = "unverified"
    REJECTED = "rejected"


class PublisherManager:
    """Manages publishing queue, staging, duplicate checks, and platform delegations."""

    def __init__(self, db_path: Optional[Path] = None):
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path or PUBLISHING_DB_PATH
        self._ensure_db()

    def is_emergency_stopped(self) -> bool:
        """Returns True if the persistent emergency halt lockfile is present."""
        return EMERGENCY_STOP_LOCK.exists()

    def emergency_stop(self, reason: str = "Emergency stop triggered by operator") -> Dict[str, Any]:
        """Engages persistent global emergency halt. Rejects all staging, rendering, and publishing."""
        data = {
            "status": "EMERGENCY_STOPPED",
            "stopped_at": datetime.now(timezone.utc).isoformat(),
            "reason": reason
        }
        with open(EMERGENCY_STOP_LOCK, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.critical(f"GLOBAL EMERGENCY STOP ENGAGED: {reason}")
        return {
            "status": "emergency_stopped",
            "message": "Global Emergency Stop engaged. All automated workflows, rendering, and publishing are frozen.",
            "details": data
        }

    def resume_emergency_stop(self) -> Dict[str, Any]:
        """Clears persistent global emergency halt and restores system operations."""
        if EMERGENCY_STOP_LOCK.exists():
            try:
                EMERGENCY_STOP_LOCK.unlink()
            except Exception as e:
                logger.error(f"Error removing emergency stop lockfile: {e}")
        logger.info("Global emergency stop lifted by operator.")
        return {
            "status": "active",
            "message": "Global emergency stop cleared. Operations safely resumed."
        }

    def get_emergency_status(self) -> Dict[str, Any]:
        """Returns current emergency halt status and lockfile details."""
        stopped = self.is_emergency_stopped()
        details = {}
        if stopped and EMERGENCY_STOP_LOCK.exists():
            try:
                with open(EMERGENCY_STOP_LOCK, "r", encoding="utf-8") as f:
                    details = json.load(f)
            except Exception:
                pass
        return {
            "is_emergency_stopped": stopped,
            "status": "EMERGENCY_STOPPED" if stopped else "OPERATIONAL",
            "details": details
        }

    def _ensure_db(self):
        if not self.db_path.exists():
            initial_data = {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "staging": [],
                "history": [],
                "dry_run_mode": True  # Safe default: always dry-run / staged
            }
            with open(self.db_path, "w", encoding="utf-8") as f:
                json.dump(initial_data, f, indent=2)

    def _load_db(self) -> Dict[str, Any]:
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"staging": [], "history": [], "dry_run_mode": True}

    def _save_db(self, data: Dict[str, Any]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculates SHA256 of video file to prevent duplicate uploads."""
        if not file_path.exists():
            return ""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _normalize_platform(self, platform: str) -> str:
        """Normalizes platform identifiers ('youtube_shorts' -> 'youtube')."""
        plat = str(platform).lower().strip()
        if plat in ("youtube", "youtube_shorts", "yt", "shorts"):
            return "youtube"
        if plat in ("instagram", "instagram_reels", "ig", "reels"):
            return "instagram"
        return plat

    def check_duplicate(self, file_hash: str, platform: str, metadata: Optional[Dict[str, Any]] = None, video_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Checks if identical video or episode has already been staged or published to this platform.
        Also blocks duplicate uploads based on real YouTube video ID."""
        target_plat = self._normalize_platform(platform)
        db = self._load_db()
        for item in db.get("staging", []) + db.get("history", []):
            item_plat = self._normalize_platform(item.get("platform", "youtube"))
            if target_plat != "all" and item_plat != "all" and target_plat != item_plat:
                continue

            # 1. Exact file hash duplicate check
            if file_hash and item.get("file_hash") == file_hash:
                return item

            # 2. Existing real YouTube video ID duplicate check
            existing_vid = item.get("youtube_video_id") or item.get("result", {}).get("youtube", {}).get("video_id")
            if video_id and existing_vid and str(existing_vid).strip() == str(video_id).strip():
                return item

            # 3. Episode duplicate check if story_id and part_number are present
            if metadata:
                existing_meta = item.get("metadata", {})
                req_story = metadata.get("story_id")
                req_part = metadata.get("part_number")
                if (req_story and req_part and
                    existing_meta.get("story_id") == req_story and
                    str(existing_meta.get("part_number")) == str(req_part)):
                    return item
        return None

    def stage_draft(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: List[str],
        platform: str = "youtube",
        metadata: Optional[Dict[str, Any]] = None,
        draft_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Stages a video for publishing review with strict duplicate detection."""
        if self.is_emergency_stopped():
            raise RuntimeError("Draft staging blocked: Global Emergency Stop is currently ACTIVE.")

        v_path = Path(video_path)
        is_cloud_backed = bool((metadata or {}).get("cloud_stored") or (metadata or {}).get("drive_file_id"))

        if not v_path.exists() and not is_cloud_backed:
            raise FileNotFoundError(f"Video file not found at {video_path}")

        if v_path.exists():
            file_hash = self.calculate_file_hash(v_path)
            file_size = v_path.stat().st_size
        else:
            file_hash = (metadata or {}).get("file_hash") or (metadata or {}).get("local_sha256") or "cloud_vault_verified"
            file_size = (metadata or {}).get("file_size") or 0

        existing = self.check_duplicate(file_hash, platform, metadata)
        if existing:
            return {
                "status": "duplicate_prevented",
                "message": f"Duplicate detected! This video file or episode is already staged/published for {platform}.",
                "existing_item_id": existing.get("id"),
                "staged": False
            }

        resolved_draft_id = draft_id or (metadata or {}).get("draft_id") or f"draft_{uuid4().hex[:10]}"
        record = {
            "id": resolved_draft_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "video_path": str(v_path),
            "video_filename": v_path.name,
            "file_size_bytes": file_size,
            "file_hash": file_hash,
            "cloud_stored": is_cloud_backed,
            "drive_file_id": (metadata or {}).get("drive_file_id"),
            "drive_url": (metadata or {}).get("drive_url"),
            "title": title[:100],  # Max 100 chars for YouTube Shorts
            "description": description,
            "tags": tags[:15],
            "platform": platform,
            "status": PublishingState.STAGED,
            "approval_status": PublishingState.AWAITING_APPROVAL,
            "metadata": metadata or {},
            "dry_run": True,
            "published_at": None,
            "youtube_video_id": None
        }

        db = self._load_db()
        db["staging"].append(record)
        self._save_db(db)

        logger.info(f"Staged draft {resolved_draft_id} for {platform}: {title}")
        return {
            "status": "success",
            "message": f"Successfully staged video for {platform} approval.",
            "draft_id": resolved_draft_id,
            "record": record
        }

    def list_drafts(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lists all drafts in staging."""
        db = self._load_db()
        items = db.get("staging", [])
        if status:
            items = [i for i in items if i.get("status") == status]
        return items

    def get_draft(self, draft_id: str) -> Optional[Dict[str, Any]]:
        """Returns draft from staging queue or history by ID."""
        db = self._load_db()
        for item in db.get("staging", []) + db.get("history", []):
            if item.get("id") == draft_id:
                return item
        return None

    def approve_draft(
        self,
        draft_id: str,
        dry_run: bool = True,
        human_approved: bool = False,
        privacy_status: str = "private"
    ) -> Dict[str, Any]:
        """Approves a staged draft.
        STRICT RULES:
        1. dry_run=True must NEVER produce 'published' or 'uploaded'. It produces 'dry_run_completed'.
        2. Dry-run operations MUST NOT call YouTube's upload endpoint.
        3. Dry-run operations MUST NOT generate a fake YouTube video ID.
        4. published_at MUST remain None for dry-run operations.
        5. A real upload MUST NOT be marked successful unless YouTube returns a valid video ID.
        6. If upload throws an exception, returns an invalid response, or lacks a video ID, mark it failed.
        7. An in-flight lock prevents duplicate concurrent uploads.
        """
        if self.is_emergency_stopped():
            raise RuntimeError("Draft approval blocked: Global Emergency Stop is currently ACTIVE.")

        db = self._load_db()
        staging = db.get("staging", [])
        target = None
        for item in staging:
            if item.get("id") == draft_id:
                target = item
                break

        if not target:
            raise ValueError(f"Draft {draft_id} not found in staging queue.")

        from publishers.youtube_publisher import get_youtube_publisher
        from publishers.instagram_publisher import get_instagram_publisher

        platform_norm = self._normalize_platform(target.get("platform", "youtube"))
        is_youtube = platform_norm in ("youtube", "all")
        is_instagram = platform_norm in ("instagram", "all")
        result = {}

        if dry_run:
            # Safe dry run: validate parameters, verify payload format without calling upload endpoint
            if is_youtube:
                yt = get_youtube_publisher()
                result["youtube"] = yt.dry_run_validate(target, privacy_status=privacy_status)
            if is_instagram:
                ig = get_instagram_publisher()
                result["instagram"] = ig.dry_run_validate(target)

            target["status"] = PublishingState.DRY_RUN_COMPLETED
            target["approval_status"] = "dry_run_verified"
            target["target_privacy"] = privacy_status
            target["dry_run"] = True
            target["published_at"] = None  # Strictly None for dry-run
            target["youtube_video_id"] = None
            target["verified_at"] = datetime.now(timezone.utc).isoformat()
            target["dry_run_completed_at"] = datetime.now(timezone.utc).isoformat()
            target["validation_result"] = result
            self._save_db(db)

            logger.info(f"Draft {draft_id} completed dry-run simulation safely (0 public uploads).")
            return {
                "status": PublishingState.DRY_RUN_COMPLETED,
                "dry_run": True,
                "published_at": None,
                "video_id": None,
                "message": f"Draft verified successfully in dry-run mode (privacy: {privacy_status}). Safe policy preserved (0 accidental uploads).",
                "draft_id": draft_id,
                "validation_result": result
            }
        else:
            # Live publishing requires explicit dry_run=False and human_approved=True
            if not human_approved:
                raise PermissionError("Live publishing strictly blocked: explicit human approval is required.")

            # Idempotency and In-Flight Upload Protection
            existing_vid = target.get("youtube_video_id") or target.get("result", {}).get("youtube", {}).get("video_id")
            if target.get("status") == PublishingState.PUBLISHED and existing_vid:
                raise RuntimeError(f"Draft {draft_id} is already published (Video ID: {existing_vid}). Duplicate upload blocked.")

            if target.get("status") == PublishingState.UPLOADING:
                raise RuntimeError(f"Draft {draft_id} upload is currently in progress. Concurrent upload blocked.")

            # Centralized Circuit Breaker Pre-Flight Check
            try:
                from services.publishing_circuit_breaker import get_circuit_breaker
                can_pub, block_reason = get_circuit_breaker().check_can_publish(
                    platform=platform_norm,
                    channel_id="UCHhRxmRU8Dgkzn0NzY9bpVA"
                )
                if not can_pub:
                    logger.warning(f"Draft {draft_id} publishing blocked by circuit breaker: {block_reason}")
                    target["status"] = PublishingState.UPLOAD_BLOCKED
                    target["approval_status"] = "upload_blocked_by_circuit_breaker"
                    target["error"] = block_reason
                    self._save_db(db)
                    return {
                        "status": PublishingState.UPLOAD_BLOCKED,
                        "success": False,
                        "draft_id": draft_id,
                        "error": block_reason,
                        "blocked_by_circuit_breaker": True
                    }
            except Exception as cb_err:
                logger.warning(f"Circuit breaker check warning: {cb_err}")

            # Set in-flight upload lock
            target["status"] = PublishingState.UPLOADING
            target["upload_started_at"] = datetime.now(timezone.utc).isoformat()
            self._save_db(db)

            mode = "approved_publish"
            upload_error = None
            try:
                if is_youtube:
                    yt = get_youtube_publisher()
                    result["youtube"] = yt.publish_draft(
                        target,
                        mode=mode,
                        human_approved=human_approved,
                        privacy_status=privacy_status
                    )
                if is_instagram:
                    ig = get_instagram_publisher()
                    result["instagram"] = ig.publish_draft(target, mode=mode, human_approved=human_approved)
            except Exception as exc:
                upload_error = str(exc)
                logger.exception(f"Exception during live publishing of draft {draft_id}: {exc}")

            yt_res = result.get("youtube", {})
            ig_res = result.get("instagram", {})

            yt_video_id = None
            yt_channel_id = None
            yt_success = False

            if is_youtube:
                if isinstance(yt_res, dict) and yt_res.get("success") is True and yt_res.get("video_id"):
                    yt_channel_id = yt_res.get("channel_id")
                    if yt_channel_id and yt_channel_id != "UCHhRxmRU8Dgkzn0NzY9bpVA":
                        upload_error = f"Destination channel mismatch: Authenticated channel is '{yt_channel_id}', expected 'UCHhRxmRU8Dgkzn0NzY9bpVA'."
                    else:
                        yt_success = True
                        yt_video_id = str(yt_res.get("video_id")).strip()
                else:
                    err_msg = yt_res.get("error") if isinstance(yt_res, dict) else "Missing YouTube video ID in upload response"
                    upload_error = upload_error or err_msg

            overall_success = yt_success if is_youtube else (ig_res.get("success", False) if is_instagram else False)

            if not overall_success or upload_error or (is_youtube and not yt_video_id):
                # Release lock and record explicit failure
                target["status"] = PublishingState.FAILED
                target["approval_status"] = "upload_failed"
                target["failed_at"] = datetime.now(timezone.utc).isoformat()
                target["error"] = upload_error or "Upload response lacked valid video ID or channel verification."
                target["result"] = result
                self._save_db(db)

                logger.error(f"Live upload failed for draft {draft_id}: {target['error']}")
                return {
                    "status": PublishingState.FAILED,
                    "success": False,
                    "draft_id": draft_id,
                    "error": target["error"],
                    "result": result
                }

            # Real upload verified: YouTube returned a valid video ID on expected channel
            target["status"] = PublishingState.PUBLISHED
            target["approval_status"] = PublishingState.PUBLISHED
            target["dry_run"] = False
            target["youtube_video_id"] = yt_video_id
            target["video_id"] = yt_video_id
            target["channel_id"] = yt_channel_id or "UCHhRxmRU8Dgkzn0NzY9bpVA"
            target["published_privacy"] = privacy_status
            target["published_at"] = yt_res.get("published_at") or datetime.now(timezone.utc).isoformat()
            target["result"] = result

            db["history"].append(target)
            db["staging"] = [i for i in db["staging"] if i.get("id") != draft_id]
            self._save_db(db)

            # Part 19.1: Automatic post-publishing cleanup hook
            cleanup_res = None
            try:
                from services.media_cleanup_service import get_media_cleanup_service
                cleaner = get_media_cleanup_service()
                settings = cleaner.get_cleanup_settings()
                if settings.get("auto_delete_published", False):
                    cleanup_res = cleaner.delete_published_local_video(
                        draft=target,
                        upload_result=yt_res or result,
                        confirmed=True
                    )
            except Exception as e:
                logger.warning(f"Post-publish cleanup hook warning: {e}")

            logger.info(f"Verified live publication of draft {draft_id}. Video ID: {yt_video_id} on Hit-Verse (@hitverse001).")
            return {
                "status": PublishingState.PUBLISHED,
                "success": True,
                "draft_id": draft_id,
                "video_id": yt_video_id,
                "privacy_status": privacy_status,
                "result": result,
                "post_publish_cleanup": cleanup_res
            }

    def batch_publish(
        self,
        draft_ids: List[str],
        dry_run: bool = True,
        human_approved: bool = False,
        privacy_status: str = "private"
    ) -> Dict[str, Any]:
        """Executes sequential publishing across multiple staged drafts.
        Guarantees:
        - Emergency stop aborts immediately.
        - Human approval required if dry_run=False.
        - Strict sequential execution (one by one, never concurrent).
        - Failed uploads do NOT repeat successful uploads.
        - Records individual upload IDs and statuses.
        - Explicitly separates:
            * simulated_count (dry-run simulations)
            * uploaded_count (real verified YouTube uploads)
            * failed_count (failures)
            * unverified_count (uncertain outcomes)
        - In dry_run mode, uploaded_count is STRICTLY 0.
        """
        if self.is_emergency_stopped():
            raise RuntimeError("Batch publishing blocked: Global Emergency Stop is currently ACTIVE.")

        if not dry_run and not human_approved:
            raise PermissionError("Live publishing strictly blocked: explicit human approval is required.")

        target_privacy = "public" if (str(privacy_status).lower() == "public" and human_approved and not dry_run) else (
            "public" if (str(privacy_status).lower() == "public" and dry_run) else "private"
        )

        results = []
        simulated_count = 0
        uploaded_count = 0
        failed_count = 0
        unverified_count = 0

        logger.info(f"Starting batch publishing of {len(draft_ids)} drafts (dry_run={dry_run}, privacy={target_privacy})...")

        for idx, draft_id in enumerate(draft_ids, 1):
            logger.info(f"Processing draft {idx}/{len(draft_ids)}: {draft_id}")

            # Re-check emergency stop between sequential items
            if self.is_emergency_stopped():
                results.append({
                    "draft_id": draft_id,
                    "success": False,
                    "error": "Batch halted: Emergency stop engaged mid-sequence."
                })
                failed_count += 1
                break

            # Pre-item circuit breaker check (live mode)
            if not dry_run:
                try:
                    from services.publishing_circuit_breaker import get_circuit_breaker
                    can_pub, block_reason = get_circuit_breaker().check_can_publish(
                        platform="youtube",
                        channel_id="UCHhRxmRU8Dgkzn0NzY9bpVA"
                    )
                    if not can_pub:
                        logger.warning(f"Batch publishing paused before item {idx}/{len(draft_ids)} ({draft_id}): {block_reason}. Preserving remaining drafts in queue.")
                        results.append({
                            "draft_id": draft_id,
                            "success": False,
                            "error": f"Batch halted: {block_reason}",
                            "blocked_by_circuit_breaker": True,
                            "unattempted_in_batch": len(draft_ids) - idx + 1
                        })
                        # Stop active batch safely: do NOT fail unattempted drafts
                        break
                except Exception as cb_err:
                    logger.warning(f"Batch circuit breaker check warning: {cb_err}")

            try:
                item_res = self.approve_draft(
                    draft_id=draft_id,
                    dry_run=dry_run,
                    human_approved=human_approved,
                    privacy_status=target_privacy
                )
                res_status = item_res.get("status")

                if dry_run:
                    if res_status in (PublishingState.DRY_RUN_COMPLETED, "dry_run_verified"):
                        simulated_count += 1
                        results.append({
                            "draft_id": draft_id,
                            "success": True,
                            "simulated": True,
                            "status": res_status,
                            "privacy_status": target_privacy,
                            "result": item_res
                        })
                    else:
                        failed_count += 1
                        results.append({
                            "draft_id": draft_id,
                            "success": False,
                            "error": item_res.get("error", "Dry run validation failed"),
                            "status": res_status,
                            "result": item_res
                        })
                else:
                    if res_status == PublishingState.PUBLISHED and item_res.get("video_id"):
                        uploaded_count += 1
                        results.append({
                            "draft_id": draft_id,
                            "success": True,
                            "uploaded": True,
                            "video_id": item_res.get("video_id"),
                            "status": PublishingState.PUBLISHED,
                            "privacy_status": target_privacy,
                            "result": item_res
                        })
                    else:
                        failed_count += 1
                        results.append({
                            "draft_id": draft_id,
                            "success": False,
                            "error": item_res.get("error", "Upload failed"),
                            "status": res_status,
                            "result": item_res
                        })

                    # If non-retryable limit or circuit breaker tripped, stop batch immediately
                    yt_res_check = item_res.get("result", {}).get("youtube", {})
                    cat = yt_res_check.get("category") if isinstance(yt_res_check, dict) else None
                    if item_res.get("blocked_by_circuit_breaker") or cat in ("CHANNEL_UPLOAD_LIMIT", "API_UPLOAD_QUOTA_EXHAUSTED", "AUTH_ERROR"):
                        logger.warning(f"Batch publishing safely halted after non-retryable restriction ({cat or 'CIRCUIT_BREAKER'}) on draft {draft_id}. Preserving remaining {len(draft_ids) - idx} drafts in queue.")
                        break
            except Exception as e:
                logger.error(f"Failed to publish draft {draft_id}: {e}")
                results.append({
                    "draft_id": draft_id,
                    "success": False,
                    "error": str(e)
                })
                failed_count += 1

        any_blocked = any(r.get("blocked_by_circuit_breaker") for r in results)
        if any_blocked and uploaded_count == 0 and simulated_count == 0:
            overall_status = "blocked_by_circuit_breaker"
        else:
            overall_status = "completed" if failed_count == 0 else (
                "failed" if (uploaded_count == 0 and simulated_count == 0) else "partial_failure"
            )

        return {
            "status": overall_status,
            "dry_run": dry_run,
            "target_privacy": target_privacy,
            "total_requested": len(draft_ids),
            "simulated_count": simulated_count,
            "uploaded_count": uploaded_count,
            "failed_count": failed_count,
            "unverified_count": unverified_count,
            "successful_count": simulated_count if dry_run else uploaded_count,
            "results": results
        }

    def reject_draft(self, draft_id: str, reason: str = "Rejected by operator") -> Dict[str, Any]:
        """Rejects a staged draft and removes it from the active staging queue."""
        db = self._load_db()
        staging = db.get("staging", [])
        target = None
        for item in staging:
            if item.get("id") == draft_id:
                target = item
                break

        if not target:
            raise ValueError(f"Draft {draft_id} not found in staging queue.")

        target["status"] = "rejected"
        target["approval_status"] = "rejected_by_human"
        target["rejection_reason"] = reason
        target["rejected_at"] = datetime.now(timezone.utc).isoformat()

        db["history"].append(target)
        db["staging"] = [i for i in db["staging"] if i.get("id") != draft_id]
        self._save_db(db)

        # Part 19.2: Automatic unapproved video cleanup hook
        cleanup_res = None
        try:
            from services.media_cleanup_service import get_media_cleanup_service
            cleaner = get_media_cleanup_service()
            settings = cleaner.get_cleanup_settings()
            if settings.get("auto_delete_unapproved", False):
                cleanup_res = cleaner.delete_unapproved_local_video(
                    draft=target,
                    reason=f"Rejected: {reason}",
                    confirmed=True
                )
        except Exception as e:
            logger.warning(f"Unapproved cleanup hook warning: {e}")

        logger.info(f"Rejected draft {draft_id}: {reason}")
        return {
            "status": "rejected",
            "message": f"Draft {draft_id} successfully rejected and archived.",
            "draft_id": draft_id,
            "reason": reason,
            "unapproved_cleanup": cleanup_res
        }

    def test_connections(self) -> Dict[str, Any]:
        """Runs full Test Mode diagnostics for YouTube (@hitverse001) and Instagram (@hitve.rse) without publishing."""
        from publishers.youtube_publisher import get_youtube_publisher
        from publishers.instagram_publisher import get_instagram_publisher

        yt = get_youtube_publisher()
        ig = get_instagram_publisher()

        yt_res = yt.test_connection()
        ig_res = ig.test_connection()

        return {
            "status": "success",
            "mode": "test_mode",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "emergency_stop": self.get_emergency_status(),
            "results": {
                "youtube": yt_res,
                "instagram": ig_res
            }
        }

    def get_accounts_status(self) -> Dict[str, Any]:
        """Consolidated account verification status for @hitverse001 and @hitve.rse."""
        from publishers.youtube_publisher import get_youtube_publisher
        from publishers.instagram_publisher import get_instagram_publisher

        yt = get_youtube_publisher()
        ig = get_instagram_publisher()

        return {
            "status": "success",
            "dry_run_mode_enforced": True,
            "emergency_stop": self.get_emergency_status(),
            "staging_count": len(self.list_drafts()),
            "accounts": {
                "youtube": yt.get_account_info(),
                "instagram": ig.get_account_info()
            }
        }


_manager_instance: Optional[PublisherManager] = None

def get_publisher_manager() -> PublisherManager:
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = PublisherManager()
    return _manager_instance
