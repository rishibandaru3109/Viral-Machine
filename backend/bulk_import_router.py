"""
FastAPI Router for Bulk Story Import & Automatic Production
Prefix: /api/bulk-import
"""

import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.story_parser_service import get_story_parser_service
from services.bulk_production_service import get_bulk_production_service

logger = logging.getLogger("viral_machine.bulk_import_router")

router = APIRouter(prefix="/api/bulk-import", tags=["Bulk Story Import"])


class ParseStoryRequest(BaseModel):
    raw_text: str = Field(..., description="Raw text containing one or more stories with or without markers.")
    default_genre: str = Field("Storytime", description="Fallback genre if not detected.")
    target_wpm: float = Field(210.0, description="Target narration speech rate (WPM).")
    footage_category: str = Field("minecraft", description="Footage category from format registry.")


class ApprovePlanRequest(BaseModel):
    plan: Dict[str, Any] = Field(..., description="Structured story and episode segmentation plan.")
    selected_episode_keys: Optional[List[str]] = Field(None, description="Subset of episode keys to produce.")
    auto_start: bool = Field(True, description="Whether to begin background production immediately.")


@router.post("/parse")
def parse_bulk_stories(req: ParseStoryRequest):
    """
    Parses raw text into one or more structured stories with complete episode plans.
    Performs intelligent semantic segmentation, cliffhanger identification,
    and engagement call-to-action synthesis without losing source material.
    """
    parser = get_story_parser_service()
    try:
        result = parser.parse_raw_text(
            raw_text=req.raw_text,
            default_genre=req.default_genre,
            target_wpm=req.target_wpm,
            footage_category=req.footage_category
        )
        if result.get("status") == "error":
            raise HTTPException(status_code=400, detail=result.get("message"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to parse bulk stories")
        raise HTTPException(status_code=500, detail=f"Story parsing error: {str(e)}")


@router.post("/approve-plan")
async def approve_production_plan(req: ApprovePlanRequest):
    """
    Approves the segmentation plan, persists stories into serialized_stories/,
    creates a persistent production job, and optionally launches automated rendering.
    """
    bulk_svc = get_bulk_production_service()
    try:
        job = bulk_svc.create_job(
            plan=req.plan,
            selected_episode_keys=req.selected_episode_keys
        )
        job_id = job["job_id"]

        if req.auto_start:
            await bulk_svc.start_job(job_id)

        return {
            "status": "success",
            "message": f"Production job {job_id} initialized with {job['total_episodes']} episodes.",
            "job_id": job_id,
            "job": bulk_svc.get_job(job_id)
        }
    except Exception as e:
        logger.exception("Failed to approve plan and create job")
        raise HTTPException(status_code=500, detail=f"Failed to create production job: {str(e)}")


@router.get("/jobs")
def list_bulk_jobs():
    """Returns all bulk production jobs."""
    bulk_svc = get_bulk_production_service()
    jobs = bulk_svc.list_jobs()
    return {
        "status": "success",
        "total": len(jobs),
        "jobs": jobs
    }


@router.get("/jobs/{job_id}")
def get_bulk_job(job_id: str):
    """Returns detailed status and episode progress of a specific bulk job."""
    bulk_svc = get_bulk_production_service()
    job = bulk_svc.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
    return {
        "status": "success",
        "job": job
    }


@router.post("/jobs/{job_id}/start")
async def start_bulk_job(job_id: str):
    """Starts or resumes production for a bulk job."""
    bulk_svc = get_bulk_production_service()
    try:
        res = await bulk_svc.start_job(job_id)
        return {"status": "success", "result": res}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Failed to start job")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/jobs/{job_id}/pause")
def pause_bulk_job(job_id: str):
    """Pauses background production of a bulk job."""
    bulk_svc = get_bulk_production_service()
    try:
        res = bulk_svc.pause_job(job_id)
        return {"status": "success", "result": res}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/jobs/{job_id}/resume")
def resume_bulk_job(job_id: str):
    """Resumes background production of a bulk job."""
    bulk_svc = get_bulk_production_service()
    try:
        res = bulk_svc.resume_job(job_id)
        return {"status": "success", "result": res}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/jobs/{job_id}/cancel")
def cancel_bulk_job(job_id: str):
    """Cancels a bulk job and remaining episodes."""
    bulk_svc = get_bulk_production_service()
    try:
        res = bulk_svc.cancel_job(job_id)
        return {"status": "success", "result": res}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/jobs/{job_id}/retry")
async def retry_bulk_job(job_id: str):
    """Retries failed episodes in a bulk job without repeating successful ones."""
    bulk_svc = get_bulk_production_service()
    try:
        res = await bulk_svc.retry_failed_episodes(job_id)
        return {"status": "success", "result": res}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Failed to retry job")
        raise HTTPException(status_code=500, detail=str(e))
