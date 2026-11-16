from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from content_factory import router as content_factory_router
from video_router import router as video_router, provider_router
from queue_router import router as queue_router
from analytics_router import router as analytics_router
from footage_router import router as footage_router
from topic_router import router as topic_router
from script_router import router as script_router
from serialized_router import router as serialized_router
from publish_router import router as publish_router
from bulk_import_router import router as bulk_import_router
from animation_router import router as animation_router
from trend_router import router as trend_router
from business_router import router as business_router
from providers.manager import get_provider_manager
from generators.pipeline import get_video_pipeline
from generators.queue_manager import get_queue_manager
from generators.rights_manager import get_rights_registry


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure queue background worker, YouTube limit monitor, and cloud sync worker are running
    queue_mgr = get_queue_manager()
    queue_mgr.ensure_worker_running()

    from services.youtube_limit_monitor import get_limit_monitor
    monitor = get_limit_monitor()
    monitor.start()

    from services.cloud_sync_service import get_cloud_sync_service
    cloud_sync = get_cloud_sync_service()
    cloud_sync.start_worker()

    from services.backlog_migration_service import get_backlog_migration_service
    migration_svc = get_backlog_migration_service()
    migration_svc.start_worker()

    yield

    # Shutdown: stop background monitoring, cloud sync, and backlog migration cleanly
    monitor.stop()
    cloud_sync.stop_worker()
    migration_svc.stop_worker()


app = FastAPI(
    title="VIRAL MACHINE",
    description="AI-powered automated content production system",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5678",
        "http://127.0.0.1:5678",
        "http://host.docker.internal:5678",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(content_factory_router)
app.include_router(video_router)
app.include_router(provider_router)
app.include_router(queue_router)
app.include_router(analytics_router)
app.include_router(footage_router)
app.include_router(topic_router)
app.include_router(script_router)
app.include_router(serialized_router)
app.include_router(publish_router)
app.include_router(bulk_import_router)
app.include_router(animation_router)
app.include_router(trend_router)
app.include_router(business_router)

@app.get("/api/rights")
def list_asset_rights():
    """Lists registered assets and their commercial verification status."""
    registry = get_rights_registry()
    assets = registry.list_assets()
    return {"status": "success", "total": len(assets), "assets": [a.model_dump() for a in assets]}

# Mount local storage directory for direct video and audio streaming
STORAGE_DIR = Path(__file__).parent / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")


@app.get("/")
def home():
    return {
        "name": "VIRAL MACHINE",
        "status": "online",
        "version": "0.2.0",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "backend": "operational",
        "content_factory": "enabled",
        "video_engine": "enabled",
        "provider_manager": "active",
        "production_queue": "active",
        "quality_control": "active",
        "footage_engine": "active",
    }


@app.get("/api/dashboard")
def dashboard():
    pipeline = get_video_pipeline()
    manager = get_provider_manager()
    queue = get_queue_manager()

    videos = pipeline.list_exported_videos()
    configured_providers = [p for p in manager.providers.values() if p.is_configured()]
    q_summary = queue.get_summary()
    queued_count = q_summary["queue_counts"]["pending"] + q_summary["queue_counts"]["running"]

    return {
        "videos_created": len(videos),
        "videos_queued": queued_count,
        "connected_providers": len(configured_providers),
        "total_views": 0,
        "status": "ready",
        "queue_summary": q_summary,
    }
