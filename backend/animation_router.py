"""Animation Studio API Router for VIRAL MACHINE 2.0.

Provides endpoints for:
- Browsing character rigs and environment presets
- Converting scripts into structured multi-scene storyboards
- Rendering complete 1080x1920 60FPS animated episodes with Christopher Neural voiceover
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from services.animation_service import get_animation_service

router = APIRouter(prefix="/api/animation", tags=["Animation Studio"])


class GenerateStoryboardRequest(BaseModel):
    title: str = Field(..., description="Project title")
    script: str = Field(..., description="Full story narrative text")
    character_ids: Optional[List[str]] = Field(default=None, description="Character IDs to cast in scenes")
    primary_environment_id: str = Field("env_abandoned_observatory", description="Environment preset ID")


class RenderStoryboardRequest(BaseModel):
    storyboard: Dict[str, Any] = Field(..., description="Complete storyboard manifest")
    output_filename: Optional[str] = Field(None, description="Target MP4 filename")


@router.get("/characters")
def list_characters():
    """Lists all persistent character profiles with vector rigging specs and color palettes."""
    svc = get_animation_service()
    return {"characters": svc.list_characters(), "total": len(svc.list_characters())}


@router.get("/environments")
def list_environments():
    """Lists all persistent atmospheric multi-plane parallax environments."""
    svc = get_animation_service()
    return {"environments": svc.list_environments(), "total": len(svc.list_environments())}


@router.get("/storyboards")
def list_storyboards():
    """Lists all saved storyboard projects."""
    svc = get_animation_service()
    return {"storyboards": svc.list_storyboards(), "total": len(svc.list_storyboards())}


@router.post("/storyboard/generate")
def generate_storyboard(req: GenerateStoryboardRequest):
    """Decomposes narrative script into structured 3+ multi-character scenes with camera directives."""
    svc = get_animation_service()
    try:
        sb = svc.decompose_script_to_storyboard(
            title=req.title,
            script_text=req.script,
            character_ids=req.character_ids,
            primary_env_id=req.primary_environment_id
        )
        return {"status": "success", "storyboard": sb}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Storyboard decomposition failed: {str(e)}")


@router.post("/render")
async def render_storyboard_video(req: RenderStoryboardRequest):
    """Renders complete multi-scene animated vertical short with Edge-TTS voiceover and ASS subtitles."""
    svc = get_animation_service()
    try:
        res = await svc.render_animated_storyboard_video(
            storyboard=req.storyboard,
            output_filename=req.output_filename
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Animation render failed: {str(e)}")


@router.post("/demo")
async def render_demonstration():
    """Produces the official multi-scene 2-character demonstration video."""
    svc = get_animation_service()
    demo_script = (
        "Noah gripped the brass key, staring into the dark observatory. "
        "Behind him, Dr. Cross warned that touching the mirror boundary would collapse the quantum seal. "
        "He turned to face the glass, but the silhouette inside smiled... and reached through first."
    )
    sb = svc.decompose_script_to_storyboard(
        title="The Mirror Anomaly",
        script_text=demo_script,
        character_ids=["char_noah_vance", "char_elena_cross"],
        primary_env_id="env_abandoned_observatory"
    )
    res = await svc.render_animated_storyboard_video(
        storyboard=sb,
        output_filename="demo_cinematic_animation.mp4"
    )
    return res
