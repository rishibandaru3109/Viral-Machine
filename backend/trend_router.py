"""Trend Intelligence API Router for VIRAL MACHINE 2.0.

Provides endpoints for:
- Browsing real-time ranked trends with 8-dimension opportunity scores
- Managing RSS and discovery source feeds
- Triggering autonomous trend discovery
- Feed health diagnostics and ingestion audit history
- Converting trends into actionable content concepts with viral hooks
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.trend_intelligence_service import get_trend_intelligence_service

router = APIRouter(prefix="/api/trends", tags=["Trend Intelligence"])


class AddFeedRequest(BaseModel):
    name: str = Field(..., description="Feed source name")
    category: str = Field(..., description="Content category / niche")
    url: str = Field(..., description="Valid RSS or Atom feed URL")


class ToggleFeedRequest(BaseModel):
    enabled: bool = Field(..., description="Enable or disable source feed")


@router.get("/")
def list_trends(
    category: Optional[str] = None,
    min_score: float = 0.0,
    limit: int = 50
):
    """Returns ranked trends sorted by opportunity score with category filtering."""
    svc = get_trend_intelligence_service()
    trends = svc.list_ranked_trends(category=category, min_score=min_score, limit=limit)
    return {"trends": trends, "total": len(trends)}


@router.get("/health")
def get_health_summary():
    """Returns aggregated health status, per-source diagnostics, and latency across all feeds."""
    svc = get_trend_intelligence_service()
    return svc.get_feed_health_summary()


@router.get("/history")
def get_crawl_history(limit: int = 20):
    """Returns recent trend crawl audit logs."""
    svc = get_trend_intelligence_service()
    return {"history": svc.get_ingestion_history(limit=limit)}


@router.get("/feeds")
def list_feeds():
    """Returns all active RSS, Atom, and trend ingestion feeds with live health diagnostics."""
    svc = get_trend_intelligence_service()
    feeds = svc.list_feeds()
    return {"feeds": feeds, "total": len(feeds)}


@router.post("/feeds")
def add_feed(req: AddFeedRequest):
    """Adds a new configurable RSS or Atom source to the trend discovery engine."""
    svc = get_trend_intelligence_service()
    try:
        new_f = svc.add_feed(name=req.name, category=req.category, url=req.url)
        return {"status": "success", "feed": new_f}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/feeds/{feed_id}/toggle")
def toggle_feed(feed_id: str, req: ToggleFeedRequest):
    """Enables or disables an ingestion feed."""
    svc = get_trend_intelligence_service()
    res = svc.toggle_feed(feed_id=feed_id, enabled=req.enabled)
    if not res:
        raise HTTPException(status_code=404, detail=f"Feed '{feed_id}' not found.")
    return {"status": "success", "feed": res}


@router.post("/refresh")
def refresh_trends():
    """Scrapes all enabled feeds, computes 8-dimension scores, and updates persistent trend database."""
    svc = get_trend_intelligence_service()
    res = svc.discover_and_refresh_trends()
    return res


@router.get("/{trend_id}/concept")
def get_trend_concept(trend_id: str):
    """Retrieves generated hooks, story concept, and recommended visual format for a trend."""
    svc = get_trend_intelligence_service()
    trends = svc.list_ranked_trends(limit=500)
    target = next((t for t in trends if t.get("id") == trend_id), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Trend '{trend_id}' not found.")
    return {"status": "success", "trend": target, "concept": target.get("concept")}
