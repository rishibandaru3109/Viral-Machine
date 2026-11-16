"""API Router for Tech Script Intelligence & Human Editorial Gateway in VIRAL MACHINE 2.0.

Provides endpoints for reading, editing, evaluating, and approving
factual technology explainer scripts.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from generators.tech_script_engine import (
    TechScript,
    get_tech_script_engine,
)

router = APIRouter(prefix="/api/scripts", tags=["Script Intelligence & Editorial Gateway"])


class SectionEditRequest(BaseModel):
    narration: str = Field(min_length=5)
    visual_description: Optional[str] = None
    visual_type: Optional[str] = None


class ApprovalRequest(BaseModel):
    approved_by: str = Field(default="Lead Editor", min_length=2)


@router.get("/")
def list_scripts():
    """Lists all stored technology explainer scripts."""
    engine = get_tech_script_engine()
    scripts = engine.list_scripts()
    return {"status": "success", "total": len(scripts), "scripts": scripts}


@router.get("/{script_id}")
def get_script(script_id: str):
    """Retrieves full script details, including factual claims, visual specs, and critique."""
    engine = get_tech_script_engine()
    script = engine.get_script(script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")
    return {"status": "success", "script": script.model_dump()}


@router.post("/{script_id}/approve")
def approve_script(script_id: str, request: ApprovalRequest):
    """Stage E Human Editorial Gateway: signs off on a verified script."""
    engine = get_tech_script_engine()
    try:
        approved = engine.human_approve_script(script_id, approved_by=request.approved_by)
        return {
            "status": "success",
            "message": f"Script {script_id} successfully human-approved by {request.approved_by}.",
            "script": approved.model_dump(),
        }
    except KeyError:
        raise HTTPException(status_code=404, detail="Script not found")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{script_id}/section/{section_number}")
def update_section(script_id: str, section_number: int, request: SectionEditRequest):
    """Edits a specific narration section and recalculates quality critique."""
    engine = get_tech_script_engine()
    try:
        updated = engine.update_section(
            script_id=script_id,
            section_number=section_number,
            new_narration=request.narration,
            new_visual_description=request.visual_description,
            new_visual_type=request.visual_type,
        )
        return {
            "status": "success",
            "message": f"Section {section_number} updated.",
            "script": updated.model_dump(),
        }
    except KeyError:
        raise HTTPException(status_code=404, detail="Script or section not found")
