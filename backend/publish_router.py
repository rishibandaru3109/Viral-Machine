"""API routes for Publishing Infrastructure (ViralVerse)."""

import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from publishers.publisher_manager import get_publisher_manager
from publishers.youtube_publisher import get_youtube_publisher
from publishers.instagram_publisher import get_instagram_publisher

logger = logging.getLogger("viral_machine.publish_router")

router = APIRouter(prefix="/api/publish", tags=["Publishing"])


class StageDraftRequest(BaseModel):
    video_path: str = Field(..., description="Absolute or relative path to rendered video")
    title: str = Field(..., max_length=100, description="Video title (<=100 chars)")
    description: str = Field("", description="Video description")
    tags: List[str] = Field(default_factory=list, description="Relevant tags")
    platform: str = Field("youtube", description="Target platform ('youtube', 'instagram', or 'all')")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional episode/story metadata")


class ApproveDraftRequest(BaseModel):
    draft_id: str = Field(..., description="ID of staged draft")
    dry_run: bool = Field(True, description="Enforce dry run (defaults to True for safety)")
    human_approved: bool = Field(False, description="Explicit human approval for live upload")
    privacy_status: Optional[str] = Field("private", description="Target privacy status: 'private' or 'public'")


class BatchPublishRequest(BaseModel):
    draft_ids: List[str] = Field(..., description="List of staged draft IDs to publish sequentially")
    privacy_status: str = Field("private", description="Target privacy status: 'private' or 'public'")
    dry_run: bool = Field(True, description="Enforce dry run (defaults to True for safety)")
    human_approved: bool = Field(False, description="Explicit human approval confirmation")


class RejectDraftRequest(BaseModel):
    draft_id: str = Field(..., description="ID of staged draft to reject")
    reason: Optional[str] = Field("Rejected by operator", description="Reason for rejection")


class EmergencyStopRequest(BaseModel):
    reason: Optional[str] = Field("Emergency stop triggered by operator", description="Reason for halt")


class CleanupSettingsRequest(BaseModel):
    auto_delete_published: Optional[bool] = Field(None, description="Automatically delete local MP4 after verified successful publishing")
    auto_delete_unapproved: Optional[bool] = Field(None, description="Automatically delete local MP4 when draft is rejected or unapproved")
    retention_hours_unapproved: Optional[float] = Field(None, description="Retention hours for unapproved drafts before cleanup eligibility")


class CleanupActionRequest(BaseModel):
    draft_ids: Optional[List[str]] = Field(default_factory=list, description="Specific draft IDs to clean (empty = all eligible)")
    confirmed: bool = Field(False, description="Pass True to confirm permanent deletion of local video files")


@router.get("/status")
def get_publishing_status():
    """Checks credentials and readiness status for YouTube Shorts (@hitverse001) and Instagram Reels (@hitve.rse)."""
    yt = get_youtube_publisher()
    ig = get_instagram_publisher()
    mgr = get_publisher_manager()
    drafts = mgr.list_drafts()

    return {
        "status": "success",
        "dry_run_mode_enforced": True,
        "staging_count": len(drafts),
        "platforms": {
            "youtube_shorts": {
                "target_channel": yt.channel_handle,
                "channel_name": yt.channel_name,
                "credentials_present": yt.has_credentials(),
                "default_privacy": "private",
                "status": "ready_staged" if yt.has_credentials() else "needs_oauth_token"
            },
            "instagram_reels": {
                "target_account": ig.account_handle,
                "account_name": ig.account_name,
                "credentials_present": ig.has_credentials(),
                "status": "ready_staged" if ig.has_credentials() else "needs_access_token"
            }
        }
    }


@router.get("/accounts")
def get_accounts_info():
    """Returns detailed account integration status, scopes, and setup instructions for @hitverse001 and @hitve.rse."""
    mgr = get_publisher_manager()
    return mgr.get_accounts_status()


@router.get("/drafts")
def list_drafts(status: Optional[str] = None):
    """Lists staged drafts awaiting review or verification."""
    mgr = get_publisher_manager()
    drafts = mgr.list_drafts(status=status)
    return {
        "status": "success",
        "total": len(drafts),
        "drafts": drafts
    }


@router.post("/stage")
def stage_draft(req: StageDraftRequest):
    """Stages a rendered video for publishing approval with duplicate detection."""
    mgr = get_publisher_manager()
    try:
        res = mgr.stage_draft(
            video_path=req.video_path,
            title=req.title,
            description=req.description,
            tags=req.tags,
            platform=req.platform,
            metadata=req.metadata
        )
        return res
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.exception("Failed to stage draft")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/approve")
def approve_draft(req: ApproveDraftRequest):
    """Approves a staged draft. In dry-run mode, thoroughly validates parameters without live public upload."""
    mgr = get_publisher_manager()
    try:
        res = mgr.approve_draft(
            draft_id=req.draft_id,
            dry_run=req.dry_run,
            human_approved=req.human_approved,
            privacy_status=req.privacy_status or "private"
        )
        return res
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.exception("Approval failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch-publish")
def batch_publish_drafts(req: BatchPublishRequest):
    """Publishes multiple staged drafts sequentially with explicit safety gates, duplicate prevention,
    and individual status reporting."""
    mgr = get_publisher_manager()
    try:
        res = mgr.batch_publish(
            draft_ids=req.draft_ids,
            dry_run=req.dry_run,
            human_approved=req.human_approved,
            privacy_status=req.privacy_status or "private"
        )
        return res
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.exception("Batch publish failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reject")
def reject_draft(req: RejectDraftRequest):
    """Rejects a staged draft and purges it from the active approval queue."""
    mgr = get_publisher_manager()
    try:
        res = mgr.reject_draft(draft_id=req.draft_id, reason=req.reason or "Rejected by operator")
        return res
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Rejection failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/emergency-status")
def get_emergency_status():
    """Returns current global emergency stop status and active locks."""
    mgr = get_publisher_manager()
    return mgr.get_emergency_status()


@router.post("/emergency-stop")
def trigger_emergency_stop(req: EmergencyStopRequest = EmergencyStopRequest()):
    """Engages persistent global emergency halt across all workflows, rendering, and publishing."""
    mgr = get_publisher_manager()
    res = mgr.emergency_stop(reason=req.reason or "Emergency stop triggered by operator")
    return res


@router.post("/emergency-resume")
def resume_from_emergency_stop():
    """Clears persistent global emergency halt and restores system operations."""
    mgr = get_publisher_manager()
    res = mgr.resume_emergency_stop()
    return res


@router.post("/test-connection")
def test_publishing_connections():
    """Tests connection, quota, scopes, and target identities for @hitverse001 and @hitve.rse in Test Mode."""
    mgr = get_publisher_manager()
    return mgr.test_connections()


@router.get("/reconciliation")
def get_publishing_reconciliation_audit():
    """Returns read-only audit classifying confirmed uploads, dry-run simulations, staged, and unverified records."""
    from services.publishing_reconciliation_service import get_reconciliation_service
    svc = get_reconciliation_service()
    return svc.audit_records()


@router.post("/reconciliation/apply")
def apply_publishing_reconciliation(dry_run: bool = True):
    """Applies non-destructive state reconciliation migrating contradictory records to 'unverified' while preserving all files and history."""
    from services.publishing_reconciliation_service import get_reconciliation_service
    svc = get_reconciliation_service()
    return svc.apply_reconciliation(dry_run=dry_run)


# =========================================================================
# PART 19: POST-PUBLISHING & UNAPPROVED CLEANUP ROUTES
# =========================================================================

@router.get("/cleanup-stats")
def get_cleanup_stats():
    """Part 19.4: Returns post-publishing and unapproved cleanup statistics, recoverable storage, and history."""
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    return svc.get_post_publish_cleanup_summary()


@router.get("/cleanup-settings")
def get_cleanup_settings():
    """Part 19.4: Returns current cleanup settings."""
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    return svc.get_cleanup_settings()


@router.post("/cleanup-settings")
def update_cleanup_settings(req: CleanupSettingsRequest):
    """Part 19.4: Updates post-publishing cleanup configuration toggles."""
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    updates = {}
    if req.auto_delete_published is not None:
        updates["auto_delete_published"] = req.auto_delete_published
    if req.auto_delete_unapproved is not None:
        updates["auto_delete_unapproved"] = req.auto_delete_unapproved
    if req.retention_hours_unapproved is not None:
        updates["retention_hours_unapproved"] = req.retention_hours_unapproved
    return svc.update_cleanup_settings(updates)


@router.post("/cleanup-published")
def cleanup_published_videos(req: CleanupActionRequest = CleanupActionRequest()):
    """Part 19.1: Cleans up local video files for verified published drafts (dry-run unless confirmed=True)."""
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    mgr = get_publisher_manager()
    db = mgr._load_db()

    target_drafts = []
    for item in db.get("history", []):
        if item.get("status") == "published" and not item.get("local_file_deleted", False):
            if not req.draft_ids or item.get("id") in req.draft_ids:
                target_drafts.append(item)

    results = []
    total_freed = 0
    for draft in target_drafts:
        res = svc.delete_published_local_video(draft, upload_result=draft.get("result"), confirmed=req.confirmed)
        results.append(res)
        if res.get("deleted"):
            total_freed += res.get("freed_bytes", 0)

    return {
        "status": "completed" if req.confirmed else "preview",
        "confirmed": req.confirmed,
        "processed_count": len(results),
        "total_freed_bytes": total_freed,
        "total_freed_mb": round(total_freed / (1024 * 1024), 2),
        "items": results
    }


@router.post("/cleanup-unapproved")
def cleanup_unapproved_videos(req: CleanupActionRequest = CleanupActionRequest()):
    """Part 19.2: Cleans up local video files for unapproved / rejected drafts (dry-run unless confirmed=True)."""
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    mgr = get_publisher_manager()
    db = mgr._load_db()

    target_drafts = []
    for item in db.get("history", []) + db.get("staging", []):
        if item.get("status") in ["rejected", "rejected_by_human"] and not item.get("local_file_deleted", False):
            if not req.draft_ids or item.get("id") in req.draft_ids:
                target_drafts.append(item)

    results = []
    total_freed = 0
    for draft in target_drafts:
        res = svc.delete_unapproved_local_video(draft, reason="Manual unapproved cleanup action", confirmed=req.confirmed)
        results.append(res)
        if res.get("deleted"):
            total_freed += res.get("freed_bytes", 0)

    return {
        "status": "completed" if req.confirmed else "preview",
        "confirmed": req.confirmed,
        "processed_count": len(results),
        "total_freed_bytes": total_freed,
        "total_freed_mb": round(total_freed / (1024 * 1024), 2),
        "items": results
    }


# ==============================================================================
# AUTONOMOUS OPERATIONS: CIRCUIT BREAKERS, CLOUD VAULT & LIMIT MONITORING
# ==============================================================================

class PausePublishingRequest(BaseModel):
    reason: Optional[str] = Field("Operator paused publishing", description="Reason for pause")


class ResumePublishingRequest(BaseModel):
    note: Optional[str] = Field("Operator confirmed resume", description="Confirmation note")


class ResetCircuitBreakerRequest(BaseModel):
    scope: str = Field(..., description="Scope of the circuit breaker to reset")
    note: Optional[str] = Field("Operator manual reset", description="Audit note")


@router.get("/circuit-breakers")
def get_circuit_breakers_status():
    """Returns the persistent status of all failure domain circuit breakers and global pause state."""
    from services.publishing_circuit_breaker import get_circuit_breaker
    cb = get_circuit_breaker()
    return cb.get_status()


@router.post("/pause")
def pause_publishing(req: PausePublishingRequest = PausePublishingRequest()):
    """Globally pauses all automated publishing workflows across the platform."""
    from services.publishing_circuit_breaker import get_circuit_breaker
    cb = get_circuit_breaker()
    return cb.pause_publishing(reason=req.reason or "Operator paused publishing")


@router.post("/resume")
def resume_publishing(req: ResumePublishingRequest = ResumePublishingRequest()):
    """Resumes global publishing after verifying circuit breaker posture."""
    from services.publishing_circuit_breaker import get_circuit_breaker
    cb = get_circuit_breaker()
    return cb.resume_publishing(operator_note=req.note or "Operator confirmed resume")


@router.post("/circuit-breakers/reset")
def reset_circuit_breaker(req: ResetCircuitBreakerRequest):
    """Manually resets a tripped circuit breaker to CLOSED state."""
    from services.publishing_circuit_breaker import get_circuit_breaker
    cb = get_circuit_breaker()
    cb.reset_breaker(scope=req.scope, operator_note=req.note or "Operator manual reset")
    return {"status": "success", "scope": req.scope, "message": f"Circuit breaker {req.scope} reset to CLOSED."}


@router.get("/cloud-vault/status")
def get_cloud_vault_status():
    """Returns Google Drive Cloud Vault authorization, total storage used, and pending sync counts."""
    from services.cloud_sync_service import get_cloud_sync_service
    from services.google_drive_service import get_google_drive_service
    sync_svc = get_cloud_sync_service()
    drive_svc = get_google_drive_service()

    sync_status = sync_svc.get_sync_status()
    auth_status = drive_svc.get_auth_status()

    return {
        "status": "success",
        "authorization": auth_status,
        "sync_health": sync_status
    }


@router.post("/cloud-vault/sync")
def trigger_cloud_sync():
    """Processes pending cloud sync queue items."""
    from services.cloud_sync_service import get_cloud_sync_service
    sync_svc = get_cloud_sync_service()
    return sync_svc.process_pending_syncs()


@router.get("/migration/status")
def get_migration_status():
    """Returns persistent status and telemetry of the autonomous backlog migration worker."""
    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    return {
        "status": "success",
        "migration": migration_svc.get_migration_status()
    }


@router.post("/migration/start")
def start_migration_worker():
    """Starts or ensures the background backlog migration worker is running."""
    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    return migration_svc.start_worker()


@router.post("/migration/pause")
def pause_migration_worker():
    """Pauses backlog migration operations safely."""
    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    return migration_svc.pause()


@router.post("/migration/resume")
def resume_migration_worker():
    """Resumes paused backlog migration operations."""
    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    return migration_svc.resume()


@router.post("/migration/retry-failed")
def retry_failed_migrations():
    """Clears failure status on quarantined files and resumes migration attempts."""
    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    return migration_svc.retry_failed()


@router.get("/monitor/status")
def get_monitor_status():
    """Returns YouTube Limit Monitor status, channel eligibility, and API quota posture."""
    from services.youtube_limit_monitor import get_limit_monitor
    monitor = get_limit_monitor()
    return monitor.get_status()


@router.post("/monitor/check")
def trigger_monitor_check():
    """Executes on-demand read-only health and limit check (never makes dummy uploads)."""
    from services.youtube_limit_monitor import get_limit_monitor
    monitor = get_limit_monitor()
    return monitor.check_health_and_limits()


@router.get("/queue/summary")
def get_publishing_queue_summary():
    """Returns breakdown of drafts across ready, blocked, uploading, published, and failed states."""
    from services.publishing_queue_service import get_publishing_queue_service
    q_svc = get_publishing_queue_service()
    return q_svc.get_queue_summary()


@router.post("/queue/recover")
def trigger_publishing_recovery():
    """Executes a self-recovery cycle for the next approved draft if circuit breakers allow."""
    from services.publishing_queue_service import get_publishing_queue_service
    q_svc = get_publishing_queue_service()
    return q_svc.trigger_recovery_cycle()


@router.get("/drafts/{draft_id}")
def get_draft_details(draft_id: str):
    """Inspects an individual draft's complete metadata, cloud sync status, and publishing history."""
    mgr = get_publisher_manager()
    db = mgr._load_db()

    found = None
    in_staging = False
    for d in db.get("staging", []):
        if d.get("id") == draft_id:
            found = d
            in_staging = True
            break

    if not found:
        for d in db.get("history", []):
            if d.get("id") == draft_id:
                found = d
                break

    if not found:
        raise HTTPException(status_code=404, detail=f"Draft {draft_id} not found.")

    return {
        "status": "success",
        "draft_id": draft_id,
        "in_staging": in_staging,
        "draft": found
    }
