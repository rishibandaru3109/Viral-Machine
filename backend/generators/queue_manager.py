"""Production Job Queue Manager for VIRAL MACHINE 0.2.0.

Provides robust multi-job queuing, background worker execution, FIFO scheduling,
concurrency limiting (protects RTX 4050/CPU), JSON persistence across restarts,
cancellation, and automated retry handling.
"""

import asyncio
from datetime import datetime, timezone
from enum import Enum
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .pipeline import get_video_pipeline

logger = logging.getLogger("viral_machine.queue")


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ProductionQueueManager:
    """Manages background video rendering queue with concurrency protection."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.queue_file = self.storage_dir / "queue.json"
        self._lock = asyncio.Lock()
        self._worker_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self.max_concurrency = 1  # Strictly 1 job at a time to prevent CPU/GPU overload
        self.jobs: Dict[str, Dict[str, Any]] = self._load_queue()

    def _load_queue(self) -> Dict[str, Dict[str, Any]]:
        """Loads persistent queue state from disk and recovers interrupted jobs."""
        if not self.queue_file.exists():
            return {}
        try:
            raw = json.loads(self.queue_file.read_text(encoding="utf-8"))
            jobs = raw if isinstance(raw, dict) else {}
            # Reset any jobs left in RUNNING back to PENDING after restart
            for j in jobs.values():
                if j.get("status") == JobStatus.RUNNING.value:
                    j["status"] = JobStatus.PENDING.value
                    j["stage"] = "queued"
                    j["message"] = "Recovered after restart, queued for processing."
            return jobs
        except Exception as exc:
            logger.warning(f"Could not load queue from disk ({exc}), initializing fresh.")
            return {}

    def _save_queue(self) -> None:
        """Persists current queue state to disk."""
        try:
            self.queue_file.write_text(
                json.dumps(self.jobs, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.error(f"Failed to persist queue to disk: {exc}")

    def enqueue(
        self,
        script_data: Dict[str, Any],
        voice_id: Optional[str] = None,
        style: Optional[str] = None,
        include_music: bool = True,
        music_volume: float = 0.12,
        resolution_preset: str = "fast_preview",
        visual_mode: str = "background_footage",
        footage_category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Adds a new production job to the queue."""
        title = script_data.get("title", "Untitled Short").strip()
        niche = script_data.get("niche", "horror").lower().strip()

        # Prevent exact duplicate pending jobs
        for job in self.jobs.values():
            if (
                job.get("status") in [JobStatus.PENDING.value, JobStatus.RUNNING.value]
                and job.get("title") == title
                and job.get("niche") == niche
            ):
                logger.info(f"Duplicate job '{title}' already queued as {job['id']}.")
                return job

        job_id = f"job_q_{uuid4().hex[:8]}"
        job_record = {
            "id": job_id,
            "job_id": job_id,
            "title": title,
            "niche": niche,
            "status": JobStatus.PENDING.value,
            "stage": "queued",
            "progress": 0,
            "message": "Waiting in production queue...",
            "error": None,
            "retries": 0,
            "max_retries": 2,
            "script_data": script_data,
            "voice_id": voice_id,
            "style": style or script_data.get("style", "storytelling"),
            "include_music": include_music,
            "music_volume": music_volume,
            "resolution_preset": resolution_preset,
            "visual_mode": visual_mode,
            "footage_category": footage_category,
            "video_record": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "started_at": None,
            "completed_at": None,
            "execution_time_seconds": None,
        }

        self.jobs[job_id] = job_record
        self._save_queue()
        logger.info(f"Enqueued job {job_id} ('{title}')")

        # Ensure background worker is running
        self.ensure_worker_running()
        return job_record

    def batch_enqueue(self, scripts: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """Enqueues multiple scripts in a single batch."""
        results = []
        for script in scripts:
            res = self.enqueue(script_data=script, **kwargs)
            results.append(res)
        return results

    def cancel_job(self, job_id: str) -> bool:
        """Cancels a pending or queued job."""
        job = self.jobs.get(job_id)
        if not job:
            return False

        if job.get("status") == JobStatus.PENDING.value:
            job["status"] = JobStatus.CANCELLED.value
            job["message"] = "Cancelled by user."
            job["completed_at"] = datetime.now(timezone.utc).isoformat()
            self._save_queue()
            return True
        return False

    def retry_job(self, job_id: str) -> bool:
        """Resets a failed or cancelled job to pending."""
        job = self.jobs.get(job_id)
        if not job:
            return False

        if job.get("status") in [JobStatus.FAILED.value, JobStatus.CANCELLED.value]:
            job["status"] = JobStatus.PENDING.value
            job["stage"] = "queued"
            job["progress"] = 0
            job["message"] = "Retried, queued for production."
            job["error"] = None
            job["retries"] = job.get("retries", 0) + 1
            self._save_queue()
            self.ensure_worker_running()
            return True
        return False

    def delete_job(self, job_id: str) -> bool:
        """Removes a job from the queue history."""
        if job_id in self.jobs:
            del self.jobs[job_id]
            self._save_queue()
            return True
        return False

    def clear_completed(self) -> int:
        """Cleans up completed and cancelled jobs from memory and disk."""
        removable = [
            jid
            for jid, j in self.jobs.items()
            if j.get("status") in [JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]
        ]
        for jid in removable:
            del self.jobs[jid]
        if removable:
            self._save_queue()
        return len(removable)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.jobs.get(job_id)

    def list_jobs(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns sorted list of jobs, newest first."""
        items = list(self.jobs.values())
        if status_filter:
            items = [j for j in items if j.get("status") == status_filter]
        return sorted(items, key=lambda j: j.get("created_at", ""), reverse=True)

    def get_summary(self) -> Dict[str, Any]:
        """Provides operational metrics on the queue."""
        counts = {
            "pending": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "cancelled": 0,
            "total": len(self.jobs),
        }
        for j in self.jobs.values():
            st = j.get("status", "pending")
            if st in counts:
                counts[st] += 1

        return {
            "queue_counts": counts,
            "concurrency_limit": self.max_concurrency,
            "is_busy": counts["running"] > 0,
        }

    def ensure_worker_running(self) -> None:
        """Starts the background worker task if not currently active."""
        if self._worker_task is None or self._worker_task.done():
            try:
                loop = asyncio.get_running_loop()
                self._worker_task = loop.create_task(self._process_queue_loop())
            except RuntimeError:
                pass  # No running event loop yet (e.g. during script startup)

    async def _process_queue_loop(self) -> None:
        """Continuous background worker processing one job at a time."""
        pipeline = get_video_pipeline()

        while not self._stop_event.is_set():
            # Find next pending job
            next_job_id: Optional[str] = None
            for jid, j in self.jobs.items():
                if j.get("status") == JobStatus.PENDING.value:
                    next_job_id = jid
                    break

            if not next_job_id:
                # No pending jobs, wait briefly
                await asyncio.sleep(1.0)
                continue

            job = self.jobs[next_job_id]
            job["status"] = JobStatus.RUNNING.value
            job["stage"] = "starting"
            job["progress"] = 5
            job["started_at"] = datetime.now(timezone.utc).isoformat()
            job["message"] = f"Starting video production for '{job['title']}'..."
            self._save_queue()

            start_time = datetime.now(timezone.utc)

            try:
                logger.info(f"Starting execution of queued job {next_job_id}")
                target_w, target_h = (
                    (720, 1280)
                    if job.get("resolution_preset") == "fast_preview"
                    else (1080, 1920)
                )

                video_record = await pipeline.run_pipeline(
                    script_data=job["script_data"],
                    voice_id=job.get("voice_id"),
                    style=job.get("style"),
                    include_music=job.get("include_music", True),
                    music_volume=job.get("music_volume", 0.12),
                    target_width=target_w,
                    target_height=target_h,
                    visual_mode=job.get("visual_mode", "background_footage"),
                    footage_category=job.get("footage_category"),
                    use_dynamic_captions=job.get("use_dynamic_captions", True),
                    caption_accent_color=job.get("caption_accent_color", "yellow"),
                )

                end_time = datetime.now(timezone.utc)
                exec_sec = round((end_time - start_time).total_seconds(), 2)

                job["status"] = JobStatus.COMPLETED.value
                job["stage"] = "completed"
                job["progress"] = 100
                job["message"] = f"Produced successfully in {exec_sec}s!"
                job["video_record"] = video_record
                job["completed_at"] = end_time.isoformat()
                job["execution_time_seconds"] = exec_sec
                self._save_queue()
                logger.info(f"Queued job {next_job_id} completed in {exec_sec}s.")

            except Exception as exc:
                end_time = datetime.now(timezone.utc)
                exec_sec = round((end_time - start_time).total_seconds(), 2)
                err_msg = str(exc)
                logger.exception(f"Queued job {next_job_id} failed: {err_msg}")

                retries = job.get("retries", 0)
                if retries < job.get("max_retries", 2):
                    job["status"] = JobStatus.PENDING.value
                    job["retries"] = retries + 1
                    job["message"] = f"Job failed ({err_msg}). Auto-retrying ({retries + 1}/2)..."
                else:
                    job["status"] = JobStatus.FAILED.value
                    job["stage"] = "error"
                    job["error"] = err_msg
                    job["message"] = f"Failed after {retries} retries: {err_msg}"

                job["completed_at"] = end_time.isoformat()
                job["execution_time_seconds"] = exec_sec
                self._save_queue()

            # Small pause between jobs to let CPU/VRAM cool down
            await asyncio.sleep(0.5)


# Global singleton instance
_GLOBAL_QUEUE_MANAGER: Optional[ProductionQueueManager] = None


def get_queue_manager() -> ProductionQueueManager:
    global _GLOBAL_QUEUE_MANAGER
    if _GLOBAL_QUEUE_MANAGER is None:
        _GLOBAL_QUEUE_MANAGER = ProductionQueueManager()
    return _GLOBAL_QUEUE_MANAGER
