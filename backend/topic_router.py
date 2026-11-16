"""API Router for Topic Discovery & Research Workspace in VIRAL MACHINE 2.0.

Provides endpoints for browsing, filtering, approving, and submitting
factual research topics for tech explainer production.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from generators.topic_discovery import (
    CATEGORIES,
    SERIES,
    get_topic_discovery_engine,
)

router = APIRouter(prefix="/api/topics", tags=["Topic Discovery & Research"])


class SourceLink(BaseModel):
    title: str = Field(min_length=2)
    url: str = Field(min_length=5)
    publication_date: Optional[str] = None
    is_primary: bool = True


class ManualTopicRequest(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    short_explanation: str = Field(min_length=10, max_length=1000)
    topic_category: str
    series: str
    audience_interest: str = Field(min_length=10, max_length=500)
    source_links: List[SourceLink]
    originality_potential: str = "High"
    visual_feasibility: str = "High"
    commercial_relevance: str = "High"
    research_confidence: float = Field(default=0.90, ge=0.1, le=1.0)
    misinformation_risks: str = "Low"


class StatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(discovered|approved|rejected|saved)$")


@router.get("/")
def list_topics(
    category: Optional[str] = None,
    series: Optional[str] = None,
    status: Optional[str] = None,
):
    """Returns a filtered list of researched topics with source links."""
    engine = get_topic_discovery_engine()
    topics = engine.list_topics(category=category, series=series, status=status)
    return {
        "status": "success",
        "total": len(topics),
        "topics": topics,
        "categories": CATEGORIES,
        "series": SERIES,
    }


@router.get("/{topic_id}")
def get_topic(topic_id: str):
    """Retrieves full research dossier and sources for a single topic."""
    engine = get_topic_discovery_engine()
    topic = engine.get_topic(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    return {"status": "success", "topic": topic}


@router.post("/discover")
def trigger_discovery():
    """Triggers multi-source research ingestion from official tech feeds."""
    engine = get_topic_discovery_engine()
    updated_topics = engine.discover_fresh_topics()
    return {
        "status": "success",
        "message": "Topic discovery cycle completed successfully.",
        "total_topics": len(updated_topics),
    }


@router.post("/manual")
def add_manual_topic(request: ManualTopicRequest):
    """Submits an original researched topic with human-verified primary sources."""
    engine = get_topic_discovery_engine()
    try:
        topic = engine.add_manual_topic(
            title=request.title,
            short_explanation=request.short_explanation,
            topic_category=request.topic_category,
            series=request.series,
            audience_interest=request.audience_interest,
            source_links=[s.model_dump() for s in request.source_links],
            originality_potential=request.originality_potential,
            visual_feasibility=request.visual_feasibility,
            commercial_relevance=request.commercial_relevance,
            research_confidence=request.research_confidence,
            misinformation_risks=request.misinformation_risks,
        )
        return {"status": "success", "topic": topic}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{topic_id}/status")
def update_topic_status(topic_id: str, request: StatusUpdateRequest):
    """Human Editorial Gateway: approve, reject, save or discover a research topic."""
    engine = get_topic_discovery_engine()
    try:
        updated = engine.update_topic_status(topic_id, request.status)
        return {
            "status": "success",
            "message": f"Topic marked as '{request.status}'",
            "topic": updated,
        }
    except KeyError:
        raise HTTPException(status_code=404, detail="Topic not found")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
