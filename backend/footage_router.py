"""FastAPI Router for Background Footage Library & Remote Footage Management in VIRAL MACHINE 0.2.0."""

import asyncio
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from generators.footage import (
    FOOTAGE_CATEGORIES,
    DEFAULT_NICHE_FOOTAGE_MAP,
    get_footage_engine,
)
from generators.remote_footage import (
    REMOTE_CATEGORIES,
    STATUS_AUTHORIZED,
    STATUS_UNVERIFIED,
    STATUS_RESTRICTED,
    STATUS_REJECTED,
    STATUS_UNAVAILABLE,
    DL_NOT_DOWNLOADED,
    DL_CACHED,
    DL_DOWNLOADING,
    get_remote_footage_manager,
)

router = APIRouter(prefix="/api/footage", tags=["Background Footage"])

CATEGORY_METADATA = {
    "gameplay": {
        "label": "Gameplay & Action",
        "icon": "🎮",
        "description": "High-energy gameplay, parkour, racing, and fast action clips.",
        "recommended_niches": ["brainrot", "facts", "drama"],
    },
    "minecraft": {
        "label": "Minecraft Parkour",
        "icon": "⛏️",
        "description": "Minecraft parkour and flythroughs, ideal for Reddit stories and confessions.",
        "recommended_niches": ["drama", "brainrot"],
    },
    "subway_surfers": {
        "label": "Subway Surfers",
        "icon": "🛹",
        "description": "High-speed endless running subway gameplay, ideal for fast-paced viral clips.",
        "recommended_niches": ["brainrot", "facts", "drama"],
    },
    "gta": {
        "label": "GTA Gameplay & Stunts",
        "icon": "🚗",
        "description": "GTA vehicle stunts, ramps, and open-world gameplay.",
        "recommended_niches": ["brainrot", "drama", "facts"],
    },
    "satisfying": {
        "label": "Satisfying & ASMR",
        "icon": "✨",
        "description": "Kinetic sand, soap cutting, hydraulic press, pottery, and mesmerizing loops.",
        "recommended_niches": ["facts", "brainrot", "paradoxes"],
    },
    "cooking": {
        "label": "Cooking & Culinary",
        "icon": "🍳",
        "description": "Sizzling pans, food preparation, street food, and gourmet recipes.",
        "recommended_niches": ["cooking", "facts"],
    },
    "nature": {
        "label": "Nature & Landscapes",
        "icon": "🌿",
        "description": "Timelapses, oceans, storms, forest drone shots, and wildlife.",
        "recommended_niches": ["facts", "paradoxes", "urban_legends"],
    },
    "horror": {
        "label": "Dark Atmospheric & Horror",
        "icon": "🕯️",
        "description": "Creepy corridors, abandoned buildings, dense fog, and eerie shadows.",
        "recommended_niches": ["horror", "urban_legends"],
    },
    "miscellaneous": {
        "label": "Abstract & Miscellaneous",
        "icon": "🌀",
        "description": "General-purpose aesthetic loops, tech visuals, and abstract motion.",
        "recommended_niches": ["facts", "drama", "paradoxes"],
    },
}


# --- LOCAL FOOTAGE ENDPOINTS ---

@router.get("/status")
def get_footage_status():
    """Returns local footage library stats, clip counts, and disk category status."""
    engine = get_footage_engine()
    status = engine.scan_library()
    return status


@router.get("/categories")
def list_footage_categories():
    """Returns enriched category list with metadata and clip counts."""
    engine = get_footage_engine()
    status = engine.scan_library()
    cats_data = status.get("categories", {})

    result = []
    for cat_id in FOOTAGE_CATEGORIES:
        meta = CATEGORY_METADATA.get(cat_id, {
            "label": cat_id.capitalize(),
            "icon": "📁",
            "description": "Video clips for background production.",
            "recommended_niches": [],
        })
        cat_stats = cats_data.get(cat_id, {})
        result.append({
            "id": cat_id,
            "label": meta["label"],
            "icon": meta["icon"],
            "description": meta["description"],
            "recommended_niches": meta["recommended_niches"],
            "clip_count": cat_stats.get("clip_count", 0),
            "total_duration": cat_stats.get("total_duration", 0.0),
            "has_sufficient_footage": cat_stats.get("has_sufficient_footage", False),
            "folder_path": f"backend/storage/footage/{cat_id}",
            "clips": cat_stats.get("clips", []),
        })

    return {
        "categories": result,
        "niche_defaults": DEFAULT_NICHE_FOOTAGE_MAP,
        "total_clips": status.get("total_clips", 0),
        "total_duration": status.get("total_duration", 0.0),
        "library_path": status.get("library_path", ""),
    }


@router.post("/rescan")
def rescan_footage_library():
    """Forces an immediate rescan of all local footage folders on disk."""
    engine = get_footage_engine()
    refreshed = engine.scan_library(force_refresh=True)
    return {
        "status": "rescanned",
        "total_clips": refreshed.get("total_clips", 0),
        "total_duration": refreshed.get("total_duration", 0.0),
        "categories": refreshed.get("categories", {}),
    }


# --- REMOTE FOOTAGE LIBRARY ENDPOINTS ---

class AuthorizeSourceRequest(BaseModel):
    evidence: Optional[str] = None
    commercial_use: bool = True


class CleanCacheRequest(BaseModel):
    force_all_unused: bool = False


@router.get("/remote/overview")
def get_remote_footage_overview():
    """Returns executive overview statistics for the Remote Footage Library."""
    remote_mgr = get_remote_footage_manager()
    sources = remote_mgr.list_sources()
    cache_stats = remote_mgr.get_cache_stats()

    total_sources = len(sources)
    authorized = sum(1 for s in sources if s.get("source_status") == STATUS_AUTHORIZED)
    unverified = sum(1 for s in sources if s.get("source_status") == STATUS_UNVERIFIED)
    restricted = sum(1 for s in sources if s.get("source_status") in [STATUS_RESTRICTED, STATUS_REJECTED])
    unavailable = sum(1 for s in sources if s.get("source_status") == STATUS_UNAVAILABLE)
    cached = sum(1 for s in sources if s.get("download_status") == DL_CACHED)

    # Category breakdown
    category_counts: Dict[str, Dict[str, Any]] = {}
    for cat in REMOTE_CATEGORIES:
        cat_sources = [s for s in sources if s.get("category") == cat]
        meta = CATEGORY_METADATA.get(cat, {"label": cat.capitalize(), "icon": "📁"})
        category_counts[cat] = {
            "id": cat,
            "label": meta["label"],
            "icon": meta["icon"],
            "total": len(cat_sources),
            "authorized": sum(1 for s in cat_sources if s.get("source_status") == STATUS_AUTHORIZED),
            "unverified": sum(1 for s in cat_sources if s.get("source_status") == STATUS_UNVERIFIED),
            "cached": sum(1 for s in cat_sources if s.get("download_status") == DL_CACHED),
            "total_duration": round(sum(s.get("duration", 0.0) for s in cat_sources), 1),
        }

    return {
        "total_sources": total_sources,
        "authorized_sources": authorized,
        "unverified_sources": unverified,
        "restricted_sources": restricted,
        "unavailable_sources": unavailable,
        "cached_sources": cached,
        "cache": cache_stats,
        "categories": category_counts,
    }


@router.get("/remote/sources")
def list_remote_sources(
    category: Optional[str] = Query(None, description="Filter by category"),
    status: Optional[str] = Query(None, description="Filter by status (AUTHORIZED, UNVERIFIED, etc.)"),
):
    """Lists remote footage sources with optional filtering."""
    remote_mgr = get_remote_footage_manager()
    sources = remote_mgr.list_sources(category=category, status=status)
    return {
        "total": len(sources),
        "sources": sources,
    }


@router.get("/remote/sources/{source_id}")
def get_remote_source_detail(source_id: str):
    """Retrieves full details and license evidence for a single remote source."""
    remote_mgr = get_remote_footage_manager()
    source = remote_mgr.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail=f"Remote source '{source_id}' not found")
    return source


@router.post("/remote/sources/{source_id}/authorize")
def authorize_remote_source(source_id: str, payload: AuthorizeSourceRequest):
    """Authorizes an unverified source after manual rights confirmation."""
    remote_mgr = get_remote_footage_manager()
    evidence_text = payload.evidence or "Manual administrator authorization after verification"
    updated = remote_mgr.update_source_status(
        source_id=source_id,
        new_status=STATUS_AUTHORIZED,
        evidence=evidence_text,
        commercial_use=payload.commercial_use,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Remote source '{source_id}' not found")
    return {"status": "authorized", "source": updated}


@router.post("/remote/sources/{source_id}/recheck")
async def recheck_remote_source_license(source_id: str):
    """Re-inspects online metadata and license headers for a remote source."""
    remote_mgr = get_remote_footage_manager()
    source = remote_mgr.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail=f"Remote source '{source_id}' not found")

    url = source.get("original_url")
    ytdlp_bin = remote_mgr._get_ytdlp_bin()
    if not ytdlp_bin or not url:
        raise HTTPException(status_code=500, detail="yt-dlp binary or URL unavailable")

    import subprocess
    import json

    cmd = [
        str(ytdlp_bin),
        "--dump-json",
        "--skip-download",
        "--no-playlist",
        url,
    ]

    loop = asyncio.get_running_loop()
    res = await loop.run_in_executor(
        None,
        lambda: subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True),
    )

    if res.returncode != 0:
        # Mark as unavailable
        remote_mgr.update_source_status(
            source_id=source_id,
            new_status=STATUS_UNAVAILABLE,
            evidence=f"Recheck error: {res.stdout[-150:]}",
        )
        return {"status": "unavailable", "message": "Source video is no longer accessible on platform"}

    try:
        data = json.loads(res.stdout)
        platform_lic = data.get("license") or "None"
        desc = data.get("description") or ""

        # Check CC-BY keywords
        is_cc = (
            "creative commons" in platform_lic.lower()
            or "cc by" in desc.lower()
            or "creative commons attribution" in desc.lower()
        )
        is_monetizable = "commercial" in desc.lower() or "safe to monetize" in desc.lower() or is_cc

        if is_cc and is_monetizable:
            new_stat = STATUS_AUTHORIZED
            comm_use = True
        else:
            new_stat = STATUS_UNVERIFIED
            comm_use = False

        updated = remote_mgr.update_source_status(
            source_id=source_id,
            new_status=new_stat,
            evidence=f"Platform license: '{platform_lic}'. Description excerpt: {desc[:200]}",
            commercial_use=comm_use,
        )
        return {"status": "rechecked", "source": updated}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse recheck data: {e}")


@router.delete("/remote/sources/{source_id}")
def remove_remote_source(source_id: str):
    """Removes a source reference from the remote library without deleting any video files."""
    remote_mgr = get_remote_footage_manager()
    success = remote_mgr.remove_source_reference(source_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Source '{source_id}' not found")
    return {"status": "removed", "source_id": source_id}


@router.post("/remote/sources/{source_id}/download")
async def test_download_remote_source(source_id: str):
    """Downloads an authorized source to the temporary cache for testing."""
    remote_mgr = get_remote_footage_manager()
    source = remote_mgr.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail=f"Remote source '{source_id}' not found")

    if source.get("source_status") != STATUS_AUTHORIZED:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot download unverified source '{source_id}'. Authorize rights first.",
        )

    success, path, msg = await remote_mgr.download_source_to_cache(source_id, job_id="manual_test")
    if not success:
        raise HTTPException(status_code=500, detail=f"Download failed: {msg}")

    return {
        "status": "cached",
        "source_id": source_id,
        "cache_path": str(path),
        "file_size": path.stat().st_size if path else 0,
        "message": msg,
    }


@router.get("/remote/cache")
def get_remote_cache_stats():
    """Returns detailed cache statistics, disk usage, and cached file list."""
    remote_mgr = get_remote_footage_manager()
    return remote_mgr.get_cache_stats()


@router.post("/remote/cache/clean")
def clean_remote_cache(payload: CleanCacheRequest):
    """Safely cleans up unused or expired temporary download cache files."""
    remote_mgr = get_remote_footage_manager()
    result = remote_mgr.cleanup_cache(force_all_unused=payload.force_all_unused)
    return result
