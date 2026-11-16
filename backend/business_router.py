"""Business Intelligence, Content Strategy & Quality Review Router for VIRAL MACHINE 2.0.

Provides endpoints for:
- Zero-cost financial budget audit and local energy estimates
- Physical storage breakdown and disk headroom monitoring
- Weekly content calendar scheduling with optimal release windows
- 7-pass structured story quality review (Hook, Structure, Continuity, Dialogue, Originality, Pacing, Feasibility)
- Content packaging and programmatic thumbnail rasterization
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.business_intelligence_service import get_business_intelligence_service
from services.content_calendar_service import get_content_calendar_service
from services.story_review_service import get_story_review_service
from services.packaging_service import get_content_packaging_service

router = APIRouter(prefix="/api/business", tags=["Business & Content Intelligence"])


class ReviewScriptRequest(BaseModel):
    title: str = Field("Untitled Story", description="Story title")
    script: str = Field(..., description="Full narrative script to evaluate")
    genre: str = Field("Mystery", description="Narrative genre")


class ScheduleSlotRequest(BaseModel):
    draft_id: str = Field(..., description="Video or draft ID")
    title: str = Field(..., description="Video title")
    channel_id: str = Field("UCHhRxmRU8Dgkzn0NzY9bpVA", description="Target channel ID")
    channel_name: str = Field("Hit-Verse (@hitverse001)", description="Target channel name")
    format_type: str = Field("cinematic_2d_animation", description="Visual format")
    scheduled_date: Optional[str] = Field(None, description="YYYY-MM-DD date")


class PackageRequest(BaseModel):
    title: str = Field(..., description="Base story title")
    concept: str = Field(..., description="Concept summary")
    genre: str = Field("Mystery", description="Content genre")
    channel_handle: str = Field("@hitverse001", description="Channel handle")


@router.get("/report")
def get_bi_report():
    """Returns combined business intelligence report: financial ledger, storage economics, and production KPIs."""
    svc = get_business_intelligence_service()
    return svc.get_complete_bi_report()


@router.get("/financial")
def get_financial():
    """Returns official zero-cost financial audit record (₹0 spend, local energy estimate)."""
    svc = get_business_intelligence_service()
    return svc.get_financial_ledger()


@router.get("/storage")
def get_storage():
    """Returns physical disk usage breakdown across videos, audio, footage, and cache."""
    svc = get_business_intelligence_service()
    return svc.get_storage_breakdown()


@router.get("/calendar")
def get_calendar():
    """Returns all scheduled content calendar items and recommended 7-day strategy."""
    c_svc = get_content_calendar_service()
    from services.trend_intelligence_service import get_trend_intelligence_service
    t_svc = get_trend_intelligence_service()
    trends = t_svc.list_ranked_trends(limit=10)
    return {
        "scheduled_entries": c_svc.list_calendar_entries(),
        "recommended_weekly_plan": c_svc.generate_weekly_plan(trends)
    }


@router.post("/calendar/schedule")
def schedule_slot(req: ScheduleSlotRequest):
    """Schedules a draft into an optimal publishing window with human approval gate."""
    c_svc = get_content_calendar_service()
    entry = c_svc.schedule_draft_slot(
        draft_id=req.draft_id,
        title=req.title,
        channel_id=req.channel_id,
        channel_name=req.channel_name,
        format_type=req.format_type,
        scheduled_date=req.scheduled_date
    )
    return {"status": "success", "calendar_entry": entry}


@router.post("/review-script")
def review_script(req: ReviewScriptRequest):
    """Executes the 7-pass structured story quality review pipeline."""
    r_svc = get_story_review_service()
    res = r_svc.review_script(
        script_text=req.script,
        title=req.title,
        genre=req.genre
    )
    return res


@router.post("/package")
def package_content(req: PackageRequest):
    """Generates SEO metadata, title variants, hashtags, and programmatic thumbnail."""
    p_svc = get_content_packaging_service()
    meta = p_svc.generate_packaging_metadata(
        title=req.title,
        concept=req.concept,
        genre=req.genre,
        channel_handle=req.channel_handle
    )
    thumb_id = f"thumb_{int(__import__('time').time())}"
    thumb_path = p_svc.render_programmatic_thumbnail(
        thumbnail_id=thumb_id,
        headline_text=req.title,
        subtext=f"{req.channel_handle.upper()} EXCLUSIVE"
    )
    return {
        "status": "success",
        "metadata": meta,
        "thumbnail_path": thumb_path,
        "thumbnail_url": f"/storage/images/{Path(thumb_path).name}"
    }
