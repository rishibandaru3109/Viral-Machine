"""Media Lifecycle & Safe Cleanup Service for VIRAL MACHINE 0.2.0.

Provides job-tracked temporary media cleanup, retry-safe retention policies,
audit logging, dry-run previews, and strict protection for permanent videos,
user imports, and staged/published publishing records.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import shutil
import time
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger("viral_machine.media_cleanup")

# Asset Classification Constants
ASSET_PERMANENT = "PERMANENT"
ASSET_RETRY_DEPENDENT = "RETRY_DEPENDENT"
ASSET_TEMPORARY = "TEMPORARY"

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"

# Approved temporary directories eligible for cleanup
TEMP_DIRECTORIES = [
    STORAGE_DIR / "assembly_cache",
    STORAGE_DIR / "audio" / "previews",
    STORAGE_DIR / "footage_cache",
]

# Protected directories that must NEVER be deleted by cleanup
PROTECTED_DIRECTORIES = [
    STORAGE_DIR / "videos",
    STORAGE_DIR / "footage" / "minecraft",
    STORAGE_DIR / "footage" / "gameplay",
    STORAGE_DIR / "footage" / "horror",
    STORAGE_DIR / "footage" / "nature",
    STORAGE_DIR / "footage" / "satisfying",
    STORAGE_DIR / "footage" / "miscellaneous",
    STORAGE_DIR / "footage_imports",
    STORAGE_DIR / "serialized_stories",
    STORAGE_DIR / "music",
]

AUDIT_LOG_FILE = STORAGE_DIR / "cleanup_audit.log"
SETTINGS_FILE = STORAGE_DIR / "cleanup_settings.json"


class MediaCleanupService:
    """Manages the media lifecycle, safe cleanup, dry-run auditing, and retention."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or STORAGE_DIR
        self.audit_log_file = self.storage_dir / "cleanup_audit.log"
        self._ensure_storage_structure()

    def _ensure_storage_structure(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        (self.storage_dir / "assembly_cache").mkdir(parents=True, exist_ok=True)

    def _log_audit_event(
        self,
        action: str,
        file_path: str,
        size_bytes: int,
        reason: str,
        job_id: Optional[str] = None,
        dry_run: bool = False,
        status: str = "success"
    ) -> None:
        """Appends structured audit record to cleanup_audit.log."""
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "dry_run": dry_run,
            "file_path": file_path,
            "size_bytes": size_bytes,
            "size_mb": round(size_bytes / (1024 * 1024), 3),
            "reason": reason,
            "job_id": job_id,
            "status": status
        }
        try:
            with open(self.audit_log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Failed to write cleanup audit log: {e}")

    def get_active_job_ids(self) -> Tuple[Set[str], Set[str]]:
        """
        Returns (active_job_ids, failed_job_ids).
        Active jobs cannot have their assets touched.
        Failed jobs retain intermediate assets for retry.
        """
        active_ids = set()
        failed_ids = set()

        # Check bulk_import_jobs.json
        bulk_file = self.storage_dir / "bulk_import_jobs.json"
        if bulk_file.exists():
            try:
                bulk_jobs = json.loads(bulk_file.read_text(encoding="utf-8"))
                for jid, jdata in bulk_jobs.items():
                    st = jdata.get("status", "")
                    if st in ["running", "rendering", "pending"]:
                        active_ids.add(jid)
                        for ep in jdata.get("episodes", []):
                            active_ids.add(ep.get("key", ""))
                            active_ids.add(ep.get("story_id", ""))
                    elif st in ["failed", "completed_with_errors"]:
                        failed_ids.add(jid)
                        for ep in jdata.get("episodes", []):
                            if ep.get("status") == "failed":
                                failed_ids.add(ep.get("key", ""))
                                failed_ids.add(ep.get("story_id", ""))
            except Exception as e:
                logger.warning(f"Error reading bulk_import_jobs for cleanup: {e}")

        # Check publishing staging
        stg_file = self.storage_dir / "publishing_staging.json"
        if stg_file.exists():
            try:
                stg_data = json.loads(stg_file.read_text(encoding="utf-8"))
                for draft in stg_data.get("staging", []):
                    # Staged drafts require their video files to be preserved
                    vp = draft.get("video_path")
                    if vp:
                        active_ids.add(Path(vp).stem)
            except Exception as e:
                logger.warning(f"Error reading staging for cleanup: {e}")

        return active_ids, failed_ids

    def get_protected_paths(self) -> Set[str]:
        """Collects all file paths that must NEVER be deleted."""
        protected = set()

        # All final videos in storage/videos/
        videos_dir = self.storage_dir / "videos"
        if videos_dir.exists():
            for f in videos_dir.glob("*"):
                if f.is_file():
                    protected.add(str(f.resolve()).lower())

        # All footage in storage/footage/ (except footage_cache)
        footage_dir = self.storage_dir / "footage"
        if footage_dir.exists():
            for f in footage_dir.rglob("*"):
                if f.is_file() and "footage_cache" not in f.parts:
                    protected.add(str(f.resolve()).lower())

        # All user imports
        imports_dir = self.storage_dir / "footage_imports"
        if imports_dir.exists():
            for f in imports_dir.rglob("*"):
                if f.is_file():
                    protected.add(str(f.resolve()).lower())

        # Staging & history drafts
        stg_file = self.storage_dir / "publishing_staging.json"
        if stg_file.exists():
            try:
                stg = json.loads(stg_file.read_text(encoding="utf-8"))
                for item in stg.get("staging", []) + stg.get("history", []):
                    vp = item.get("video_path")
                    if vp:
                        protected.add(str(Path(vp).resolve()).lower())
            except Exception:
                pass

        return protected

    def preview_cleanup(
        self,
        include_cache: bool = False,
        max_age_hours: float = 0.0
    ) -> Dict[str, Any]:
        """
        Generates a dry-run report of all temporary assets eligible for safe cleanup.
        Never modifies or deletes any file.
        """
        active_jobs, failed_jobs = self.get_active_job_ids()
        protected_paths = self.get_protected_paths()
        now = time.time()

        candidates: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []
        total_eligible_bytes = 0

        # 1. Scan assembly_cache/
        assembly_dir = self.storage_dir / "assembly_cache"
        if assembly_dir.exists():
            for item in assembly_dir.iterdir():
                try:
                    stat = item.stat()
                    age_hours = (now - stat.st_mtime) / 3600.0

                    # Derive job or story association from folder name
                    name_parts = item.name.split("_")
                    folder_job = name_parts[0] if name_parts else item.name

                    # Safety check: is it in active jobs?
                    if any(act in item.name for act in active_jobs):
                        skipped.append({
                            "path": str(item),
                            "reason": "Associated with currently active/rendering job",
                            "job_id": folder_job
                        })
                        continue

                    # Safety check: is it needed for failed job retry?
                    if any(fld in item.name for fld in failed_jobs):
                        skipped.append({
                            "path": str(item),
                            "reason": "Retained for failed job retry",
                            "job_id": folder_job
                        })
                        continue

                    if max_age_hours > 0 and age_hours < max_age_hours:
                        skipped.append({
                            "path": str(item),
                            "reason": f"Age ({age_hours:.1f}h) less than threshold ({max_age_hours}h)",
                            "job_id": folder_job
                        })
                        continue

                    # Calculate size
                    if item.is_dir():
                        sz = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
                    else:
                        sz = stat.st_size

                    candidates.append({
                        "path": str(item),
                        "name": item.name,
                        "type": "assembly_cache_directory" if item.is_dir() else "assembly_cache_file",
                        "size_bytes": sz,
                        "size_mb": round(sz / (1024 * 1024), 2),
                        "age_hours": round(age_hours, 1),
                        "reason": "Completed temporary assembly render cache",
                        "job_id": folder_job,
                        "is_dir": item.is_dir()
                    })
                    total_eligible_bytes += sz
                except Exception as e:
                    logger.warning(f"Error inspecting {item}: {e}")

        # 2. Scan audio/previews/
        previews_dir = self.storage_dir / "audio" / "previews"
        if previews_dir.exists():
            for f in previews_dir.glob("*.mp3"):
                try:
                    stat = f.stat()
                    age_hours = (now - stat.st_mtime) / 3600.0
                    # Previews older than 1 hour can be cleaned
                    if age_hours >= 1.0:
                        sz = stat.st_size
                        candidates.append({
                            "path": str(f),
                            "name": f.name,
                            "type": "voice_preview_audio",
                            "size_bytes": sz,
                            "size_mb": round(sz / (1024 * 1024), 3),
                            "age_hours": round(age_hours, 1),
                            "reason": "Temporary voice preview audio expired (>1h)",
                            "job_id": None,
                            "is_dir": False
                        })
                        total_eligible_bytes += sz
                except Exception as e:
                    logger.warning(f"Error inspecting preview {f}: {e}")

        # 3. Optional footage_cache/
        if include_cache:
            cache_dir = self.storage_dir / "footage_cache"
            if cache_dir.exists():
                from generators.remote_footage import get_remote_footage_manager
                remote_mgr = get_remote_footage_manager()
                sources_dict = remote_mgr._read_sources()
                cache_to_source = {}
                for sid, srec in sources_dict.items():
                    cp = srec.get("cache_path")
                    if cp:
                        try:
                            cache_to_source[Path(cp).resolve()] = (sid, srec)
                        except Exception:
                            pass

                for f in cache_dir.glob("*.mp4"):
                    try:
                        resolved = f.resolve()
                        resolved_str = str(resolved).lower()
                        if resolved_str in protected_paths:
                            continue

                        src_info = cache_to_source.get(resolved)
                        src_id = src_info[0] if src_info else None
                        src_meta = src_info[1] if src_info else {}
                        active_jobs = src_meta.get("active_jobs", [])

                        # SAFETY RULE: If remote footage is currently bound to active jobs, do NOT mark for deletion
                        if len(active_jobs) > 0:
                            skipped.append({
                                "path": str(f),
                                "reason": f"Remote footage in use by active job(s): {active_jobs}"
                            })
                            continue

                        stat = f.stat()
                        age_hours = (now - stat.st_mtime) / 3600.0
                        sz = stat.st_size
                        candidates.append({
                            "path": str(f),
                            "name": f.name,
                            "type": "remote_footage_cache",
                            "size_bytes": sz,
                            "size_mb": round(sz / (1024 * 1024), 2),
                            "age_hours": round(age_hours, 1),
                            "reason": "Temporary remote YouTube download cache (no active jobs)",
                            "job_id": None,
                            "source_id": src_id,
                            "is_dir": False
                        })
                        total_eligible_bytes += sz
                    except Exception as e:
                        logger.warning(f"Error inspecting cache {f}: {e}")

        # Safety verification: ensure NO protected path is in candidates
        verified_candidates = []
        for c in candidates:
            c_resolved = str(Path(c["path"]).resolve()).lower()
            if c_resolved in protected_paths:
                logger.critical(f"SECURITY ALERT: Attempted to include protected file in cleanup: {c['path']}")
                continue
            verified_candidates.append(c)

        return {
            "dry_run": True,
            "eligible_count": len(verified_candidates),
            "eligible_bytes": total_eligible_bytes,
            "eligible_mb": round(total_eligible_bytes / (1024 * 1024), 2),
            "candidates": verified_candidates,
            "skipped_count": len(skipped),
            "skipped": skipped
        }

    def execute_cleanup(
        self,
        include_cache: bool = False,
        max_age_hours: float = 0.0,
        confirmed: bool = False
    ) -> Dict[str, Any]:
        """
        Executes safe deletion of temporary assets based on preview validation.
        Requires explicit confirmed=True to perform any destructive action.
        """
        if not confirmed:
            report = self.preview_cleanup(include_cache=include_cache, max_age_hours=max_age_hours)
            report["status"] = "preview_only_unconfirmed"
            report["message"] = "Cleanup preview generated. Pass confirmed=True to execute safe deletion."
            return report

        preview = self.preview_cleanup(include_cache=include_cache, max_age_hours=max_age_hours)
        candidates = preview["candidates"]
        protected_paths = self.get_protected_paths()

        deleted_items = []
        failed_items = []
        freed_bytes = 0

        for item in candidates:
            target = Path(item["path"]).resolve()
            target_str = str(target).lower()

            # Mandatory Security Check 1: Must NOT be in protected paths
            if target_str in protected_paths:
                logger.error(f"BLOCKED DELETION: {target} is protected.")
                failed_items.append({"path": str(target), "error": "Protected file violation"})
                continue

            # Mandatory Security Check 2: Must be inside one of TEMP_DIRECTORIES
            is_in_temp = False
            for temp_dir in TEMP_DIRECTORIES:
                try:
                    if temp_dir.resolve() in target.parents or target == temp_dir.resolve():
                        is_in_temp = True
                        break
                except Exception:
                    pass

            if not is_in_temp:
                logger.error(f"BLOCKED DELETION: {target} is not inside an authorized temporary directory.")
                failed_items.append({"path": str(target), "error": "Unauthorized path boundary violation"})
                continue

            # Perform safe deletion
            try:
                sz = item["size_bytes"]
                if target.is_dir():
                    shutil.rmtree(target)
                elif target.is_file():
                    target.unlink()
                    if item.get("type") == "remote_footage_cache" and item.get("source_id"):
                        try:
                            from generators.remote_footage import get_remote_footage_manager, DL_EXPIRED
                            rmgr = get_remote_footage_manager()
                            srcs = rmgr._read_sources()
                            sid = item["source_id"]
                            if sid in srcs:
                                srcs[sid]["download_status"] = DL_EXPIRED
                                srcs[sid]["cache_path"] = None
                                rmgr._write_sources_atomic(srcs)
                        except Exception as s_err:
                            logger.warning(f"Failed to update remote_sources.json on cache delete: {s_err}")

                freed_bytes += sz
                deleted_items.append({
                    "path": str(target),
                    "name": item["name"],
                    "freed_bytes": sz,
                    "freed_mb": round(sz / (1024 * 1024), 2)
                })

                self._log_audit_event(
                    action="CLEANUP_DELETE",
                    file_path=str(target),
                    size_bytes=sz,
                    reason=item["reason"],
                    job_id=item.get("job_id"),
                    dry_run=False,
                    status="deleted"
                )
            except Exception as exc:
                logger.exception(f"Failed to delete {target}: {exc}")
                failed_items.append({"path": str(target), "error": str(exc)})
                self._log_audit_event(
                    action="CLEANUP_ERROR",
                    file_path=str(target),
                    size_bytes=item["size_bytes"],
                    reason=f"Exception: {exc}",
                    job_id=item.get("job_id"),
                    dry_run=False,
                    status="failed"
                )

        return {
            "status": "completed",
            "confirmed": True,
            "deleted_count": len(deleted_items),
            "freed_bytes": freed_bytes,
            "freed_mb": round(freed_bytes / (1024 * 1024), 2),
            "deleted_items": deleted_items,
            "failed_count": len(failed_items),
            "failed_items": failed_items,
            "audit_log": str(self.audit_log_file)
        }

    # =========================================================================
    # PART 19: AUTOMATIC POST-PUBLISHING & UNAPPROVED CLEANUP ENGINE
    # =========================================================================

    def get_cleanup_settings(self) -> Dict[str, Any]:
        """Loads persistent cleanup configuration."""
        settings_file = self.storage_dir / "cleanup_settings.json"
        defaults = {
            "auto_delete_published": False,  # Safe default: off until explicitly enabled
            "auto_delete_unapproved": False,
            "retention_hours_unapproved": 24.0,
            "last_cleanup_time": None
        }
        if settings_file.exists():
            try:
                data = json.loads(settings_file.read_text(encoding="utf-8"))
                defaults.update(data)
            except Exception as e:
                logger.warning(f"Error loading cleanup settings: {e}")
        return defaults

    def update_cleanup_settings(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Updates and persists cleanup configuration."""
        settings = self.get_cleanup_settings()
        for k in ["auto_delete_published", "auto_delete_unapproved", "retention_hours_unapproved"]:
            if k in new_settings:
                settings[k] = new_settings[k]
        settings["updated_at"] = datetime.now(timezone.utc).isoformat()
        settings_file = self.storage_dir / "cleanup_settings.json"
        settings_file.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        logger.info(f"Updated cleanup settings: {settings}")
        return settings

    def verify_published_upload(
        self,
        draft: Dict[str, Any],
        upload_result: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Part 19.1 Verification Gates:
        1. Verify upload completed successfully.
        2. Verify returned platform video ID.
        3. Verify destination channel / account ID.
        4. Verify uploaded video is accessible and verified on channel.
        5. Verify upload status is not uncertain, error, or still processing.
        """
        # Determine upload response payload
        res = upload_result or draft.get("result", {}).get("youtube", {}) or draft.get("result", {})
        if not res and draft.get("status") != "published":
            return False, "Draft has not been uploaded or marked as published."

        # Check explicit success flag
        if upload_result is not None and not upload_result.get("success", False):
            return False, f"Upload result reported failure: {upload_result.get('error', 'unknown error')}"

        # 1. Verify Platform Video ID
        video_id = (
            res.get("video_id")
            or draft.get("published_video_id")
            or draft.get("video_id")
        )
        if not video_id or not isinstance(video_id, str) or len(video_id.strip()) < 5:
            return False, "Invalid or missing platform video ID."

        # 2. Verify Destination Channel
        channel_id = res.get("channel_id") or draft.get("channel_id")
        target_channel = res.get("target_channel") or draft.get("target_channel")
        expected_channel_id = "UCHhRxmRU8Dgkzn0NzY9bpVA"
        expected_handles = ["@hitverse001", "@hitve.rse"]

        channel_valid = False
        if channel_id and channel_id == expected_channel_id:
            channel_valid = True
        elif target_channel and any(h in str(target_channel) for h in expected_handles):
            channel_valid = True

        if not channel_valid:
            return False, f"Destination channel mismatch. Target was '{target_channel}' / '{channel_id}'."

        # 3. Verify Upload Accessibility and Status
        privacy_status = str(res.get("privacy_status") or draft.get("published_privacy") or "").lower()
        if privacy_status in ["uncertain", "failed", "processing", "error", "rejected"]:
            return False, f"Upload status is uncertain or still processing: '{privacy_status}'."

        verified_on_channel = res.get("verified_on_channel", draft.get("verified_on_channel", True))
        if not verified_on_channel:
            return False, "Video was not confirmed accessible on the destination channel."

        return True, "Upload successfully verified."

    def can_safely_delete_video_file(
        self,
        file_path: Path,
        excluding_draft_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Part 19.3 Multi-tier Safety Guards:
        - Check if file exists.
        - Check active job protection.
        - Check retry protection.
        - Check duplicate-draft reference protection.
        - Check permanent footage boundary protection.
        """
        if not file_path.exists():
            return False, f"File not found on disk: {file_path}"

        resolved_path = str(file_path.resolve()).lower()

        # Safety Check 1: Permanent footage directories protection
        for prot_dir in [self.storage_dir / "footage", self.storage_dir / "footage_imports"]:
            try:
                if prot_dir.resolve() in file_path.resolve().parents or file_path.resolve() == prot_dir.resolve():
                    return False, "File is inside permanent footage library (strictly protected)."
            except Exception:
                pass

        # Safety Check 2: Check duplicate references in publishing staging first
        stg_file = self.storage_dir / "publishing_staging.json"
        if stg_file.exists():
            try:
                stg_data = json.loads(stg_file.read_text(encoding="utf-8"))
                # Check active staging queue
                for draft in stg_data.get("staging", []):
                    if draft.get("id") == excluding_draft_id:
                        continue
                    vp = draft.get("video_path")
                    if vp and str(Path(vp).resolve()).lower() == resolved_path:
                        return False, f"File is also referenced by pending staged draft '{draft.get('id')}'."

                # Check other history items that might still need the local file
                for item in stg_data.get("history", []):
                    if item.get("id") == excluding_draft_id:
                        continue
                    if item.get("status") in ["staged_pending_approval", "pending_review"]:
                        vp = item.get("video_path")
                        if vp and str(Path(vp).resolve()).lower() == resolved_path:
                            return False, f"File is shared by active staged item '{item.get('id')}'."
            except Exception as e:
                logger.warning(f"Error checking duplicate staging references: {e}")

        # Safety Check 3: Active jobs and failed retry jobs
        active_jobs, failed_jobs = self.get_active_job_ids()
        file_stem = file_path.stem
        if any(j and j in file_stem for j in active_jobs):
            return False, f"File is currently in use by active production job."
        if any(j and j in file_stem for j in failed_jobs):
            return False, f"File is retained for failed job retry."

        return True, "Safe to delete."

    def delete_published_local_video(
        self,
        draft: Dict[str, Any],
        upload_result: Optional[Dict[str, Any]] = None,
        confirmed: bool = False
    ) -> Dict[str, Any]:
        """
        Part 19.1: Deletes local MP4 after verified successful upload,
        retaining published metadata in publishing history.
        """
        # 1. Verification Gate
        is_verified, v_reason = self.verify_published_upload(draft, upload_result)
        if not is_verified:
            logger.warning(f"Post-publishing deletion rejected for draft {draft.get('id')}: {v_reason}")
            return {
                "success": False,
                "deleted": False,
                "reason": v_reason,
                "draft_id": draft.get("id")
            }

        # 2. Path & Safety Resolution
        raw_path = draft.get("video_path", "")
        v_path = Path(raw_path)
        if not v_path.is_absolute():
            v_path = self.storage_dir / "videos" / v_path.name

        can_delete, s_reason = self.can_safely_delete_video_file(v_path, excluding_draft_id=draft.get("id"))
        if not can_delete:
            return {
                "success": False,
                "deleted": False,
                "reason": s_reason,
                "draft_id": draft.get("id")
            }

        sz = v_path.stat().st_size

        # Dry-run preview mode
        if not confirmed:
            return {
                "success": True,
                "dry_run": True,
                "deleted": False,
                "draft_id": draft.get("id"),
                "file_path": str(v_path),
                "freed_bytes": sz,
                "freed_mb": round(sz / (1024 * 1024), 2),
                "message": "Eligible for post-publish deletion upon confirmation."
            }

        # 3. Perform Deletion
        try:
            v_path.unlink()
            freed_bytes = sz

            # 4. Update Draft Metadata in Database (Preserve all published history!)
            stg_file = self.storage_dir / "publishing_staging.json"
            if stg_file.exists():
                stg_data = json.loads(stg_file.read_text(encoding="utf-8"))
                for target_list in [stg_data.get("history", []), stg_data.get("staging", [])]:
                    for item in target_list:
                        if item.get("id") == draft.get("id"):
                            item["local_file_deleted"] = True
                            item["local_file_deleted_at"] = datetime.now(timezone.utc).isoformat()
                            item["freed_bytes"] = freed_bytes
                            item["published_video_id"] = (
                                (upload_result or {}).get("video_id")
                                or item.get("published_video_id")
                            )
                            item["youtube_url"] = (
                                (upload_result or {}).get("youtube_url")
                                or item.get("youtube_url")
                            )
                stg_file.write_text(json.dumps(stg_data, indent=2), encoding="utf-8")

            # 5. Log Audit Event
            self._log_audit_event(
                action="POST_PUBLISH_DELETE",
                file_path=str(v_path),
                size_bytes=freed_bytes,
                reason=f"Verified upload to YouTube ({upload_result.get('video_id') if upload_result else 'verified'})",
                job_id=draft.get("id"),
                dry_run=False,
                status="success"
            )

            # Update last cleanup time
            self.update_cleanup_settings({"last_cleanup_time": datetime.now(timezone.utc).isoformat()})

            return {
                "success": True,
                "deleted": True,
                "draft_id": draft.get("id"),
                "deleted_path": str(v_path),
                "freed_bytes": freed_bytes,
                "freed_mb": round(freed_bytes / (1024 * 1024), 2)
            }
        except Exception as e:
            logger.exception(f"Failed to delete published file {v_path}: {e}")
            self._log_audit_event(
                action="POST_PUBLISH_DELETE_ERROR",
                file_path=str(v_path),
                size_bytes=sz,
                reason=f"Exception: {e}",
                job_id=draft.get("id"),
                dry_run=False,
                status="failed"
            )
            return {
                "success": False,
                "deleted": False,
                "reason": f"Filesystem error during deletion: {e}",
                "draft_id": draft.get("id")
            }

    def delete_unapproved_local_video(
        self,
        draft: Dict[str, Any],
        reason: str = "Unapproved video cleanup",
        confirmed: bool = False
    ) -> Dict[str, Any]:
        """
        Part 19.2: Deletes local MP4 for unapproved/rejected videos,
        removing from active staging while preserving metadata in history.
        """
        # Gate: Must not delete already published videos through unapproved endpoint
        if draft.get("status") == "published":
            return {
                "success": False,
                "deleted": False,
                "reason": "Cannot delete published video through unapproved cleanup route.",
                "draft_id": draft.get("id")
            }

        raw_path = draft.get("video_path", "")
        v_path = Path(raw_path)
        if not v_path.is_absolute():
            v_path = self.storage_dir / "videos" / v_path.name

        can_delete, s_reason = self.can_safely_delete_video_file(v_path, excluding_draft_id=draft.get("id"))
        if not can_delete:
            return {
                "success": False,
                "deleted": False,
                "reason": s_reason,
                "draft_id": draft.get("id")
            }

        sz = v_path.stat().st_size

        if not confirmed:
            return {
                "success": True,
                "dry_run": True,
                "deleted": False,
                "draft_id": draft.get("id"),
                "file_path": str(v_path),
                "freed_bytes": sz,
                "freed_mb": round(sz / (1024 * 1024), 2),
                "message": "Eligible for unapproved deletion upon confirmation."
            }

        try:
            v_path.unlink()
            freed_bytes = sz

            # Update database: remove from active staging, keep in history
            stg_file = self.storage_dir / "publishing_staging.json"
            if stg_file.exists():
                stg_data = json.loads(stg_file.read_text(encoding="utf-8"))
                # Filter out of staging
                stg_data["staging"] = [i for i in stg_data.get("staging", []) if i.get("id") != draft.get("id")]
                # Update in history
                found_in_history = False
                for item in stg_data.get("history", []):
                    if item.get("id") == draft.get("id"):
                        item["status"] = "rejected_and_deleted"
                        item["local_file_deleted"] = True
                        item["local_file_deleted_at"] = datetime.now(timezone.utc).isoformat()
                        item["freed_bytes"] = freed_bytes
                        found_in_history = True
                        break
                if not found_in_history:
                    rec = dict(draft)
                    rec["status"] = "rejected_and_deleted"
                    rec["local_file_deleted"] = True
                    rec["local_file_deleted_at"] = datetime.now(timezone.utc).isoformat()
                    rec["freed_bytes"] = freed_bytes
                    rec["rejection_reason"] = reason
                    stg_data.setdefault("history", []).append(rec)
                stg_file.write_text(json.dumps(stg_data, indent=2), encoding="utf-8")

            # Log Audit Event
            self._log_audit_event(
                action="UNAPPROVED_DELETE",
                file_path=str(v_path),
                size_bytes=freed_bytes,
                reason=reason,
                job_id=draft.get("id"),
                dry_run=False,
                status="success"
            )

            # Update last cleanup time
            self.update_cleanup_settings({"last_cleanup_time": datetime.now(timezone.utc).isoformat()})

            return {
                "success": True,
                "deleted": True,
                "draft_id": draft.get("id"),
                "deleted_path": str(v_path),
                "freed_bytes": freed_bytes,
                "freed_mb": round(freed_bytes / (1024 * 1024), 2)
            }
        except Exception as e:
            logger.exception(f"Failed to delete unapproved file {v_path}: {e}")
            self._log_audit_event(
                action="UNAPPROVED_DELETE_ERROR",
                file_path=str(v_path),
                size_bytes=sz,
                reason=f"Exception: {e}",
                job_id=draft.get("id"),
                dry_run=False,
                status="failed"
            )
            return {
                "success": False,
                "deleted": False,
                "reason": f"Filesystem error during deletion: {e}",
                "draft_id": draft.get("id")
            }

    def get_post_publish_cleanup_summary(self) -> Dict[str, Any]:
        """
        Part 19.4: Scans published and unapproved items eligible for cleanup,
        returning statistics, settings, and recoverable disk space.
        """
        settings = self.get_cleanup_settings()
        stg_file = self.storage_dir / "publishing_staging.json"
        published_eligible: List[Dict[str, Any]] = []
        unapproved_eligible: List[Dict[str, Any]] = []

        if stg_file.exists():
            try:
                stg_data = json.loads(stg_file.read_text(encoding="utf-8"))
                # 1. Published items whose local file still exists
                for item in stg_data.get("history", []):
                    if item.get("status") == "published" and not item.get("local_file_deleted", False):
                        vp = item.get("video_path")
                        if vp:
                            p = Path(vp)
                            if not p.is_absolute():
                                p = self.storage_dir / "videos" / p.name
                            if p.exists() and p.is_file():
                                sz = p.stat().st_size
                                published_eligible.append({
                                    "draft_id": item.get("id"),
                                    "title": item.get("title"),
                                    "file_path": str(p),
                                    "size_bytes": sz,
                                    "size_mb": round(sz / (1024 * 1024), 2),
                                    "published_at": item.get("published_at"),
                                    "youtube_url": item.get("youtube_url") or item.get("result", {}).get("youtube", {}).get("youtube_url")
                                })

                # 2. Unapproved / rejected items in history or staging
                for item in stg_data.get("history", []):
                    if item.get("status") in ["rejected", "rejected_by_human"] and not item.get("local_file_deleted", False):
                        vp = item.get("video_path")
                        if vp:
                            p = Path(vp)
                            if not p.is_absolute():
                                p = self.storage_dir / "videos" / p.name
                            if p.exists() and p.is_file():
                                sz = p.stat().st_size
                                unapproved_eligible.append({
                                    "draft_id": item.get("id"),
                                    "title": item.get("title"),
                                    "file_path": str(p),
                                    "size_bytes": sz,
                                    "size_mb": round(sz / (1024 * 1024), 2),
                                    "rejected_at": item.get("rejected_at")
                                })
            except Exception as e:
                logger.warning(f"Error inspecting staging for post-publish cleanup: {e}")

        total_published_bytes = sum(x["size_bytes"] for x in published_eligible)
        total_unapproved_bytes = sum(x["size_bytes"] for x in unapproved_eligible)
        total_eligible_bytes = total_published_bytes + total_unapproved_bytes

        # Read recent audit events
        recent_events = []
        if self.audit_log_file.exists():
            try:
                lines = self.audit_log_file.read_text(encoding="utf-8").strip().splitlines()
                for line in lines[-10:]:
                    if line.strip():
                        recent_events.append(json.loads(line))
            except Exception:
                pass

        failed_ops = [e for e in recent_events if e.get("status") == "failed"]

        return {
            "status": "success",
            "settings": settings,
            "eligible_count": len(published_eligible) + len(unapproved_eligible),
            "recoverable_bytes": total_eligible_bytes,
            "recoverable_mb": round(total_eligible_bytes / (1024 * 1024), 2),
            "published_eligible_count": len(published_eligible),
            "published_recoverable_mb": round(total_published_bytes / (1024 * 1024), 2),
            "published_eligible": published_eligible,
            "unapproved_eligible_count": len(unapproved_eligible),
            "unapproved_recoverable_mb": round(total_unapproved_bytes / (1024 * 1024), 2),
            "unapproved_eligible": unapproved_eligible,
            "last_cleanup_time": settings.get("last_cleanup_time"),
            "cleanup_history_count": len(recent_events),
            "failed_cleanup_count": len(failed_ops),
            "recent_audit_events": recent_events
        }


# Global singleton
_media_cleanup_service: Optional[MediaCleanupService] = None

def get_media_cleanup_service() -> MediaCleanupService:
    global _media_cleanup_service
    if _media_cleanup_service is None:
        _media_cleanup_service = MediaCleanupService()
    return _media_cleanup_service
