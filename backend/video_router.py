"""FastAPI Router for Video Generation Engine & Provider Management in VIRAL MACHINE 0.2.0."""

import asyncio
from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from providers.manager import get_provider_manager
from generators.voiceover import get_voiceover_engine
from generators.pipeline import get_video_pipeline

router = APIRouter(prefix="/api/video", tags=["Video Engine"])
provider_router = APIRouter(prefix="/api/providers", tags=["Provider Manager"])


# Request Models
class VoicePreviewRequest(BaseModel):
    voice_id: str
    text: str = Field(default="This is a test of VIRAL MACHINE neural voiceover.")
    style: str = "storytelling"


class GenerateVideoRequest(BaseModel):
    script: Dict[str, Any]
    voice_id: Optional[str] = None
    style: Optional[str] = None
    include_music: bool = True
    music_volume: float = 0.15
    resolution_preset: str = "fast_preview"  # "fast_preview" (720x1280) or "full_hd" (1080x1920)
    visual_mode: str = "background_footage"
    footage_category: Optional[str] = None
    use_dynamic_captions: bool = True
    caption_accent_color: str = "yellow"
    pacing_profile: Optional[str] = None


class GeminiKeyRequest(BaseModel):
    api_key: str = Field(min_length=10)


# --- VIDEO ENGINE ENDPOINTS ---

@router.get("/voices")
def list_voices():
    engine = get_voiceover_engine()
    return {"voices": engine.list_voices()}


@router.get("/pacing-profiles")
def list_pacing_profiles():
    engine = get_voiceover_engine()
    return {"profiles": engine.list_pacing_profiles()}


@router.post("/voiceover/preview")
async def preview_voiceover(req: VoicePreviewRequest):
    engine = get_voiceover_engine()
    storage_dir = Path(__file__).parent / "storage" / "audio" / "previews"
    storage_dir.mkdir(parents=True, exist_ok=True)
    out_path = storage_dir / f"preview_{req.voice_id}.mp3"

    res = await engine.generate_speech_clip(
        text=req.text,
        output_path=out_path,
        voice_id=req.voice_id,
        style=req.style,
    )

    return {
        "voice_id": req.voice_id,
        "audio_url": f"/storage/audio/previews/{out_path.name}",
        "duration": res.get("duration", 2.0),
        "word_timings": res.get("word_timings", []),
    }


@router.post("/generate")
async def start_video_generation(req: GenerateVideoRequest, background_tasks: BackgroundTasks):
    pipeline = get_video_pipeline()

    if not isinstance(req.script, dict) or not req.script.get("title"):
        raise HTTPException(status_code=400, detail="Invalid script data provided.")

    target_w, target_h = (720, 1280) if req.resolution_preset == "fast_preview" else (1080, 1920)

    # Generate directly or run in task
    # For responsiveness, we can generate synchronously or via background task
    try:
        video_record = await pipeline.run_pipeline(
            script_data=req.script,
            voice_id=req.voice_id,
            style=req.style,
            include_music=req.include_music,
            music_volume=req.music_volume,
            target_width=target_w,
            target_height=target_h,
            visual_mode=req.visual_mode,
            footage_category=req.footage_category,
            use_dynamic_captions=req.use_dynamic_captions,
            caption_accent_color=req.caption_accent_color,
            pacing_profile=req.pacing_profile or req.style,
        )
        return {
            "status": "completed",
            "video": video_record,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Video generation error: {str(exc)}")


@router.get("/gallery")
def get_video_gallery(
    category: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 0,
    include_footage: bool = False
):
    pipeline = get_video_pipeline()
    return pipeline.list_vault_videos(
        category=category,
        status=status,
        search=search,
        page=page,
        limit=limit,
        include_footage=include_footage
    )


@router.get("/cleanup/preview")
def get_cleanup_preview(include_cache: bool = False, max_age_hours: float = 0.0):
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    return svc.preview_cleanup(include_cache=include_cache, max_age_hours=max_age_hours)


@router.post("/cleanup/run")
def run_cleanup(include_cache: bool = False, max_age_hours: float = 0.0, confirmed: bool = False):
    from services.media_cleanup_service import get_media_cleanup_service
    svc = get_media_cleanup_service()
    return svc.execute_cleanup(include_cache=include_cache, max_age_hours=max_age_hours, confirmed=confirmed)


@router.get("/{video_id}")
def get_video_by_id(video_id: str):
    pipeline = get_video_pipeline()
    video = pipeline.get_exported_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")
    return video


@router.delete("/{video_id}")
def delete_video(video_id: str):
    pipeline = get_video_pipeline()
    success = pipeline.delete_exported_video(video_id)
    if not success:
        raise HTTPException(status_code=404, detail="Video not found.")
    return {"deleted": True, "id": video_id}


# --- PROVIDER MANAGER ENDPOINTS ---

@provider_router.get("/status")
def get_provider_status():
    manager = get_provider_manager()
    return manager.get_system_status()


@provider_router.get("/health")
async def check_providers_health():
    manager = get_provider_manager()
    health = await manager.check_all_health()
    return {"health": health}


@provider_router.post("/gemini-key")
async def set_gemini_key(req: GeminiKeyRequest):
    manager = get_provider_manager()
    manager.set_gemini_api_key(req.api_key)
    gemini = manager.get_provider("gemini_api")
    if gemini:
        health = await gemini.check_health()
        return {
            "configured": True,
            "provider": "gemini_api",
            "health": health.value,
            "message": "Gemini API key configured successfully." if health.value == "healthy" else "Key saved, but health check returned " + health.value,
        }
    raise HTTPException(status_code=500, detail="Gemini provider not registered")
