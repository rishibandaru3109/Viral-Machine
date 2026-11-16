"""FastAPI Router for Production Queue Management in VIRAL MACHINE 0.2.0."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from generators.queue_manager import get_queue_manager

router = APIRouter(prefix="/api/queue", tags=["Production Queue"])


class EnqueueJobRequest(BaseModel):
    script: Dict[str, Any]
    voice_id: Optional[str] = None
    style: Optional[str] = None
    include_music: bool = True
    music_volume: float = 0.12
    resolution_preset: str = "fast_preview"
    visual_mode: str = "background_footage"
    footage_category: Optional[str] = None


class BatchEnqueueRequest(BaseModel):
    scripts: List[Dict[str, Any]] = Field(min_length=1)
    voice_id: Optional[str] = None
    style: Optional[str] = None
    include_music: bool = True
    music_volume: float = 0.12
    resolution_preset: str = "fast_preview"
    visual_mode: str = "background_footage"
    footage_category: Optional[str] = None


@router.post("/enqueue")
def enqueue_job(req: EnqueueJobRequest):
    if not isinstance(req.script, dict) or not req.script.get("title"):
        raise HTTPException(status_code=400, detail="Valid script with title is required.")

    manager = get_queue_manager()
    job = manager.enqueue(
        script_data=req.script,
        voice_id=req.voice_id,
        style=req.style,
        include_music=req.include_music,
        music_volume=req.music_volume,
        resolution_preset=req.resolution_preset,
        visual_mode=req.visual_mode,
        footage_category=req.footage_category,
    )
    return {"status": "enqueued", "job": job}


@router.post("/batch-enqueue")
def batch_enqueue(req: BatchEnqueueRequest):
    manager = get_queue_manager()
    jobs = manager.batch_enqueue(
        scripts=req.scripts,
        voice_id=req.voice_id,
        style=req.style,
        include_music=req.include_music,
        music_volume=req.music_volume,
        resolution_preset=req.resolution_preset,
        visual_mode=req.visual_mode,
        footage_category=req.footage_category,
    )
    return {"status": "enqueued_batch", "total": len(jobs), "jobs": jobs}


@router.get("/list")
def list_queue_jobs(status: Optional[str] = None):
    manager = get_queue_manager()
    jobs = manager.list_jobs(status_filter=status)
    return {"jobs": jobs, "total": len(jobs)}


@router.get("/summary")
def get_queue_summary():
    manager = get_queue_manager()
    return manager.get_summary()


@router.get("/{job_id}")
def get_job_by_id(job_id: str):
    manager = get_queue_manager()
    job = manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str):
    manager = get_queue_manager()
    success = manager.cancel_job(job_id)
    if not success:
        raise HTTPException(
            status_code=400,
            detail="Job cannot be cancelled (must be in pending state).",
        )
    return {"status": "cancelled", "job_id": job_id}


@router.post("/{job_id}/retry")
def retry_job(job_id: str):
    manager = get_queue_manager()
    success = manager.retry_job(job_id)
    if not success:
        raise HTTPException(
            status_code=400,
            detail="Job cannot be retried (must be in failed or cancelled state).",
        )
    return {"status": "retried", "job_id": job_id}


@router.delete("/{job_id}")
def delete_job(job_id: str):
    manager = get_queue_manager()
    success = manager.delete_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"deleted": True, "job_id": job_id}


@router.post("/clear-completed")
def clear_completed_jobs():
    manager = get_queue_manager()
    count = manager.clear_completed()
    return {"cleared": count}
