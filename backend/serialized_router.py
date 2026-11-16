"""API routes for Serialized Story Production Engine (ViralVerse)."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from generators.serialized_story_engine import get_serialized_story_engine
from generators.format_registry import get_format_registry

logger = logging.getLogger("viral_machine.serialized_router")

router = APIRouter(prefix="/api/serialized", tags=["Serialized Stories"])


class RenderEpisodeRequest(BaseModel):
    story_id: str = Field(..., description="Unique story ID (e.g. story_001_last_person)")
    part_number: int = Field(..., ge=1, le=10, description="Episode part number (1, 2, or 3)")
    footage_category: str = Field("minecraft", description="Footage category (default: minecraft)")
    version: Optional[str] = Field(None, description="Optional version tag (e.g. 'v2') to prevent overwriting existing videos")
    target_wpm: Optional[float] = Field(None, description="Target narration speed in WPM (e.g. 180.0)")
    optimize_pauses: Optional[bool] = Field(None, description="Optimize inter-sentence pause durations")


class RenderMasterRequest(BaseModel):
    story_id: str = Field(..., description="Unique story ID (e.g. story_001_last_person)")


class TogglePauseRequest(BaseModel):
    pause: Optional[bool] = Field(None, description="Set pause state directly or toggle if None")


class RetryRenderRequest(BaseModel):
    story_id: str = Field(..., description="Unique story ID")
    part_number: int = Field(..., ge=1, le=10, description="Episode part number")
    footage_category: str = Field("minecraft", description="Footage category")


@router.get("/stories")
def list_stories():
    """Lists all available serialized story projects with bibles and episode counts."""
    engine = get_serialized_story_engine()
    stories = engine.list_stories()
    return {
        "status": "success",
        "total": len(stories),
        "stories": stories
    }


@router.get("/stories/{story_id}")
def get_story(story_id: str):
    """Retrieves full story bible, world rules, characters, master script, and episode breakdown."""
    engine = get_serialized_story_engine()
    story = engine.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail=f"Story project '{story_id}' not found.")
    return {
        "status": "success",
        "story": story
    }


@router.get("/next-pending")
def get_next_pending_episode(preferred_story_id: Optional[str] = None):
    """Finds the next unrendered episode in sequence to prevent duplicate renders and ensure progression."""
    engine = get_serialized_story_engine()
    pending = engine.get_next_pending_episode(preferred_story_id=preferred_story_id)
    return {
        "status": "success",
        "data": pending
    }


@router.get("/formats")
def list_visual_formats():
    """Lists all available visual production formats in ViralVerse multi-format architecture."""
    registry = get_format_registry()
    formats = registry.list_formats()
    return {
        "status": "success",
        "total": len(formats),
        "formats": formats
    }


@router.get("/footage")
def list_minecraft_footage():
    """Lists available authentic 1080x1920 60FPS Minecraft parkour gameplay clips."""
    engine = get_serialized_story_engine()
    clips = engine.get_minecraft_footage_clips()
    footage_info = []
    for c in clips:
        footage_info.append({
            "filename": c.name,
            "path": str(c),
            "size_mb": round(c.stat().st_size / (1024 * 1024), 2),
            "resolution": "1080x1920",
            "fps": 60,
            "license": "Creative Commons Attribution / Royalty-Free Commercial Use (Jellevate Library)"
        })
    return {
        "status": "success",
        "category": "minecraft_parkour_60fps",
        "total_clips": len(footage_info),
        "clips": footage_info
    }


@router.post("/render-episode")
async def render_episode(req: RenderEpisodeRequest):
    """Renders an individual high-retention Short episode (45-60s) with Minecraft parkour and dual QC."""
    engine = get_serialized_story_engine()
    try:
        result = await engine.render_episode_video(
            story_id=req.story_id,
            part_number=req.part_number,
            footage_category=req.footage_category,
            version=req.version,
            target_wpm=req.target_wpm,
            optimize_pauses=req.optimize_pauses
        )
        return {
            "status": "success",
            "message": f"Rendered episode {req.part_number} for {req.story_id}",
            "result": result
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Episode render failed")
        raise HTTPException(status_code=500, detail=f"Rendering failed: {str(e)}")


@router.post("/render-master")
async def render_master(req: RenderMasterRequest):
    """Renders the complete uninterrupted long-form story compilation (2.5-3.5 minutes)."""
    engine = get_serialized_story_engine()
    try:
        result = await engine.render_master_story_video(story_id=req.story_id)
        return {
            "status": "success",
            "message": f"Rendered master compilation for {req.story_id}",
            "result": result
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Master compilation render failed")
        raise HTTPException(status_code=500, detail=f"Rendering failed: {str(e)}")


@router.get("/engine-status")
def get_engine_status():
    """Returns current automation pause/resume state and system health."""
    engine = get_serialized_story_engine()
    return {
        "status": "success",
        "is_paused": engine.is_paused,
        "engine_state": "PAUSED" if engine.is_paused else "ACTIVE",
        "total_stories": len(engine.list_stories()),
        "failed_jobs": engine.get_failed_jobs()
    }


@router.post("/toggle-pause")
def toggle_engine_pause(req: TogglePauseRequest):
    """Pauses or resumes the automated production engine."""
    engine = get_serialized_story_engine()
    new_state = (not engine.is_paused) if req.pause is None else req.pause
    engine.set_paused(new_state)
    return {
        "status": "success",
        "is_paused": engine.is_paused,
        "engine_state": "PAUSED" if engine.is_paused else "ACTIVE",
        "message": f"Automation engine {'PAUSED' if engine.is_paused else 'RESUMED'} successfully."
    }


@router.get("/logs")
def get_engine_logs(limit: int = 50):
    """Returns circular execution logs and event stream."""
    engine = get_serialized_story_engine()
    logs = engine.get_logs(limit=limit)
    return {
        "status": "success",
        "total": len(logs),
        "logs": logs
    }


@router.post("/clear-logs")
def clear_engine_logs():
    """Clears circular execution logs."""
    engine = get_serialized_story_engine()
    engine.clear_logs()
    return {"status": "success", "message": "Execution logs cleared."}


@router.post("/retry-render")
async def retry_failed_render(req: RetryRenderRequest):
    """Retries rendering for an episode that failed or was blocked."""
    engine = get_serialized_story_engine()
    try:
        result = await engine.render_episode_video(
            story_id=req.story_id,
            part_number=req.part_number,
            footage_category=req.footage_category,
            version="v3_2_210wpm",
            target_wpm=210.0,
            optimize_pauses=False
        )
        return {
            "status": "success",
            "message": f"Retried and rendered episode {req.part_number} for {req.story_id}",
            "result": result
        }
    except Exception as e:
        engine.record_failed_job({"story_id": req.story_id, "part_number": req.part_number, "error": str(e)})
        raise HTTPException(status_code=500, detail=f"Retry failed: {str(e)}")

