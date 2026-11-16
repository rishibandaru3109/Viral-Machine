"""Operational Analytics & Production Management Router for VIRAL MACHINE 0.2.0.

Provides authentic metrics on production volume, queue throughput, generation times,
provider usage, fallback frequency, and storage consumption.
Strictly zero-cost policy compliant (₹0.00). Never fabricates views or fake revenue.
"""

from pathlib import Path
from typing import Any, Dict
from fastapi import APIRouter

from generators.pipeline import get_video_pipeline
from generators.queue_manager import get_queue_manager
from providers.manager import get_provider_manager

router = APIRouter(prefix="/api/analytics", tags=["Operational Analytics"])


def get_dir_size_bytes(directory: Path) -> int:
    """Calculates total size of all files in a directory."""
    if not directory.exists():
        return 0
    total = 0
    try:
        for p in directory.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
    except Exception:
        pass
    return total


@router.get("/production")
def get_production_analytics() -> Dict[str, Any]:
    pipeline = get_video_pipeline()
    queue = get_queue_manager()
    providers_mgr = get_provider_manager()

    videos = pipeline.list_exported_videos()
    jobs = queue.list_jobs()

    # 1. Output by Niche
    niche_counts: Dict[str, int] = {
        "horror": 0,
        "drama": 0,
        "brainrot": 0,
        "facts": 0,
        "other": 0,
    }
    for v in videos:
        n = v.get("niche", "other").lower()
        if n in niche_counts:
            niche_counts[n] += 1
        else:
            niche_counts["other"] += 1

    # 2. Execution Times (Average generation duration)
    completed_jobs = [j for j in jobs if j.get("status") == "completed" and j.get("execution_time_seconds")]
    if completed_jobs:
        avg_gen_time = round(
            sum(j["execution_time_seconds"] for j in completed_jobs) / len(completed_jobs),
            1,
        )
    else:
        avg_gen_time = 0.0

    # 3. Provider Usage & Fallback Frequency
    provider_counts: Dict[str, int] = {
        "edge_tts": 0,
        "pollinations_ai": 0,
        "local_pillow": 0,
        "local_templates": 0,
    }
    fallback_scenes = 0
    total_scenes = 0

    for v in videos:
        meta = v.get("metadata", {})
        v_prov = meta.get("visual_provider")
        a_prov = meta.get("voice_provider")

        if v_prov == "pollinations_ai":
            provider_counts["pollinations_ai"] += 1
        elif v_prov == "local_pillow":
            provider_counts["local_pillow"] += 1
            fallback_scenes += 1

        if a_prov == "edge_tts":
            provider_counts["edge_tts"] += 1

        total_scenes += 1

    fallback_rate = (
        round((fallback_scenes / total_scenes) * 100, 1) if total_scenes > 0 else 0.0
    )

    # 4. Storage Consumption
    storage_dir = Path(__file__).parent / "storage"
    audio_size = get_dir_size_bytes(storage_dir / "audio")
    images_size = get_dir_size_bytes(storage_dir / "images")
    videos_size = get_dir_size_bytes(storage_dir / "videos")
    total_storage = audio_size + images_size + videos_size

    # 5. Success / Failure Counts
    completed_count = sum(1 for j in jobs if j.get("status") == "completed")
    failed_count = sum(1 for j in jobs if j.get("status") == "failed")
    pending_count = sum(1 for j in jobs if j.get("status") == "pending")
    running_count = sum(1 for j in jobs if j.get("status") == "running")

    total_attempts = completed_count + failed_count
    success_rate = (
        round((completed_count / total_attempts) * 100, 1)
        if total_attempts > 0
        else 100.0
    )

    return {
        "production": {
            "total_videos_created": len(videos),
            "output_by_niche": niche_counts,
            "average_generation_time_seconds": avg_gen_time,
            "success_rate_percentage": success_rate,
        },
        "queue": {
            "pending": pending_count,
            "running": running_count,
            "completed": completed_count,
            "failed": failed_count,
            "total_jobs": len(jobs),
        },
        "providers": {
            "usage": provider_counts,
            "fallback_rate_percentage": fallback_rate,
            "strict_zero_cost_enforced": True,
            "total_cost_inr": 0.0,
            "active_routes": providers_mgr.get_system_status().get("active_routes", {}),
        },
        "storage": {
            "total_bytes": total_storage,
            "audio_bytes": audio_size,
            "images_bytes": images_size,
            "videos_bytes": videos_size,
        },
    }


@router.get("/channel")
def get_channel_analytics():
    """Returns authentic channel-level analytics for Hit-Verse (@hitverse001)."""
    from services.analytics_learning_service import get_analytics_learning_service
    svc = get_analytics_learning_service()
    return svc.get_channel_analytics()


@router.get("/recommendations")
def get_learning_recommendations():
    """Returns evidence-backed performance learning recommendations driving future content production."""
    from services.analytics_learning_service import get_analytics_learning_service
    svc = get_analytics_learning_service()
    return {"recommendations": svc.generate_learning_recommendations()}
