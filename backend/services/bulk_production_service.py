"""
Bulk Production Service for Viral Machine
Orchestrates automated background production of multi-part serialized story episodes.
Reuses existing:
- SerializedStoryEngine (Edge TTS Christopher Neural 210 WPM, NVENC 60FPS assembly, ASS subtitles, Dual QC)
- PublisherManager (Staging queue, human approval gate, duplicate prevention)
- Global Emergency Stop & Engine Pause mechanisms
Features:
- Full job persistence in storage/bulk_import_jobs.json (survives backend restarts).
- Sequential, order-preserving episode generation.
- Idempotent retries (skips already completed episodes).
- Live progress tracking, cancellation, and pause/resume controls.
- Automatic staging in the publishing queue for human editorial review.
"""

import os
import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger("viral_machine.bulk_production")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
JOBS_FILE = STORAGE_DIR / "bulk_import_jobs.json"
STORIES_DIR = STORAGE_DIR / "serialized_stories"


class BulkProductionService:
    """Manages persistent jobs and background rendering for imported bulk stories."""

    def __init__(self):
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        STORIES_DIR.mkdir(parents=True, exist_ok=True)
        self.jobs: Dict[str, Dict[str, Any]] = self._load_jobs()
        self._active_tasks: Dict[str, asyncio.Task] = {}
        self._pause_flags: Dict[str, bool] = {}

    def _load_jobs(self) -> Dict[str, Dict[str, Any]]:
        """Loads persistent job registry from disk."""
        if JOBS_FILE.exists():
            try:
                return json.loads(JOBS_FILE.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"Failed to read bulk_import_jobs.json: {e}")
        return {}

    def _save_jobs(self):
        """Atomically saves job registry to disk."""
        tmp = JOBS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.jobs, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(JOBS_FILE)

    def create_job(self, plan: Dict[str, Any], selected_episode_keys: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Creates a new production job from an approved segmentation plan.
        Saves stories into serialized_stories storage.
        """
        job_id = f"job_bulk_{int(time.time())}_{os.urandom(3).hex()}"
        stories_data = plan.get("stories", [])

        # Persist stories into serialized_stories/
        for s in stories_data:
            story_file = STORIES_DIR / f"{s['story_id']}.json"
            story_file.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")

        # Compile flat list of episodes to produce
        episodes_to_produce = []
        for s in stories_data:
            s_id = s["story_id"]
            s_title = s.get("title", "Untitled")
            footage_cat = s.get("footage_category", "minecraft")

            for ep in s.get("episodes", []):
                part = ep["part_number"]
                ep_key = f"{s_id}_p{part}"
                if selected_episode_keys and ep_key not in selected_episode_keys:
                    continue

                episodes_to_produce.append({
                    "key": ep_key,
                    "story_id": s_id,
                    "story_title": s_title,
                    "part_number": part,
                    "total_parts": ep.get("total_parts", len(s.get("episodes", []))),
                    "episode_title": ep.get("episode_title", f"Part {part}"),
                    "hook": ep.get("hook", ""),
                    "narration": ep.get("narration", ""),
                    "cliffhanger": ep.get("cliffhanger", ""),
                    "footage_category": footage_cat,
                    "status": "pending",  # pending, rendering, completed, failed, cancelled
                    "video_path": None,
                    "staged_draft_id": None,
                    "qc_score": None,
                    "duration_sec": None,
                    "wpm": None,
                    "error": None,
                    "rendered_at": None
                })

        job_record = {
            "job_id": job_id,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "pending_approval",  # pending_approval, queued, running, paused, completed, failed, cancelled
            "total_episodes": len(episodes_to_produce),
            "completed_count": 0,
            "failed_count": 0,
            "current_index": 0,
            "current_item": None,
            "stories_count": len(stories_data),
            "stories": [
                {
                    "story_id": s["story_id"],
                    "title": s["title"],
                    "genre": s.get("genre", "Storytime"),
                    "episode_count": len(s.get("episodes", []))
                }
                for s in stories_data
            ],
            "episodes": episodes_to_produce,
            "logs": [f"[{time.strftime('%H:%M:%S')}] Job created with {len(episodes_to_produce)} episodes."]
        }

        self.jobs[job_id] = job_record
        self._save_jobs()
        return job_record

    def list_jobs(self) -> List[Dict[str, Any]]:
        """Returns all persistent bulk import jobs sorted by creation descending."""
        jobs_list = list(self.jobs.values())
        jobs_list.sort(key=lambda j: j.get("created_at", ""), reverse=True)
        return jobs_list

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves job state by ID."""
        return self.jobs.get(job_id)

    async def start_job(self, job_id: str) -> Dict[str, Any]:
        """Launches or resumes background production of the specified job."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        # If already running, return status
        if job_id in self._active_tasks and not self._active_tasks[job_id].done():
            return {"status": "already_running", "job": job}

        self._pause_flags[job_id] = False
        job["status"] = "running"
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Production started.")
        self._save_jobs()

        task = asyncio.create_task(self._run_job_loop(job_id))
        self._active_tasks[job_id] = task

        return {"status": "started", "job": job}

    def pause_job(self, job_id: str) -> Dict[str, Any]:
        """Pauses execution of the job."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        self._pause_flags[job_id] = True
        job["status"] = "paused"
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Production paused by operator.")
        self._save_jobs()
        return {"status": "paused", "job": job}

    def resume_job(self, job_id: str) -> Dict[str, Any]:
        """Resumes a paused job."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        self._pause_flags[job_id] = False
        return asyncio.run(self.start_job(job_id))

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancels a job and marks remaining pending episodes as cancelled."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        self._pause_flags[job_id] = True
        if job_id in self._active_tasks and not self._active_tasks[job_id].done():
            self._active_tasks[job_id].cancel()

        for ep in job["episodes"]:
            if ep["status"] in ("pending", "rendering"):
                ep["status"] = "cancelled"

        job["status"] = "cancelled"
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Job cancelled by operator.")
        self._save_jobs()
        return {"status": "cancelled", "job": job}

    async def retry_failed_episodes(self, job_id: str) -> Dict[str, Any]:
        """Resets failed episodes to pending and restarts production."""
        job = self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        reset_count = 0
        for ep in job["episodes"]:
            if ep["status"] in ("failed", "cancelled"):
                ep["status"] = "pending"
                ep["error"] = None
                reset_count += 1

        if reset_count == 0:
            return {"status": "no_failed_episodes", "job": job}

        job["failed_count"] = 0
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Retrying {reset_count} failed episode(s).")
        self._save_jobs()

        return await self.start_job(job_id)

    async def _run_job_loop(self, job_id: str):
        """Internal asynchronous loop processing episodes sequentially."""
        from generators.serialized_story_engine import get_serialized_story_engine
        from publishers.publisher_manager import get_publisher_manager

        engine = get_serialized_story_engine()
        pub_mgr = get_publisher_manager()

        job = self.jobs.get(job_id)
        if not job:
            return

        try:
            for idx, ep in enumerate(job["episodes"]):
                # 1. Skip already completed episodes (Idempotency)
                if ep["status"] == "completed":
                    continue

                # 2. Check cancellation or pause
                if self._pause_flags.get(job_id, False):
                    job["status"] = "paused"
                    self._save_jobs()
                    return

                # 3. Check global emergency stop or engine pause
                if pub_mgr.is_emergency_stopped():
                    job["status"] = "paused"
                    job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Frozen by Global Emergency Stop.")
                    self._save_jobs()
                    return

                if engine.is_paused:
                    job["status"] = "paused"
                    job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Paused by Engine Automation Pause.")
                    self._save_jobs()
                    return

                # 4. Mark rendering
                ep["status"] = "rendering"
                job["current_index"] = idx + 1
                job["current_item"] = f"{ep['story_title']} - Part {ep['part_number']}"
                self._save_jobs()

                story_id = ep["story_id"]
                part_num = ep["part_number"]
                footage_cat = ep.get("footage_category", "minecraft")

                job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Rendering {ep['story_title']} Part {part_num} (Edge TTS Christopher Neural 210 WPM)...")
                self._save_jobs()

                try:
                    # Execute render via existing SerializedStoryEngine
                    render_result = await engine.render_episode_video(
                        story_id=story_id,
                        part_number=part_num,
                        footage_category=footage_cat,
                        version="v3_2_210wpm",
                        target_wpm=210.0,
                        optimize_pauses=False
                    )

                    video_path = render_result["video_path"]
                    tech_score = render_result.get("qc_report", {}).get("technical_qc", {}).get("score", 100)
                    creative_score = render_result.get("qc_report", {}).get("creative_qc", {}).get("score", 85)

                    # 5. Automatically Stage in Publishing Queue (Strict Human Approval Gate)
                    publish_title = f"Part {part_num}: {ep['episode_title']} | Storytime Short #Shorts"
                    publish_desc = (
                        f"Watch Part {part_num} of {ep['story_title']}.\n\n"
                        f"{ep['hook']}\n\n"
                        f"{ep.get('cliffhanger', '')}\n\n"
                        f"Subscribe to @hitverse001 for daily high-retention serialized stories.\n"
                        f"#Shorts #Storytime #MinecraftParkour #ViralVerse #hitverse001"
                    )
                    publish_tags = ["Shorts", "Storytime", "MinecraftParkour", "ViralVerse", "hitverse001"]

                    stage_res = pub_mgr.stage_draft(
                        video_path=video_path,
                        title=publish_title,
                        description=publish_desc,
                        tags=publish_tags,
                        platform="youtube_shorts",
                        metadata={
                            "bulk_job_id": job_id,
                            "story_id": story_id,
                            "part_number": part_num,
                            "qc_report": render_result.get("qc_report"),
                            "wpm": render_result.get("wpm", 210.0),
                            "duration": render_result.get("duration"),
                            "speech_duration": render_result.get("speech_duration")
                        }
                    )
                    staged_id = stage_res.get("draft_id") or stage_res.get("record", {}).get("id") or stage_res.get("existing_item_id")

                    # Record success
                    ep["status"] = "completed"
                    ep["video_path"] = video_path
                    ep["staged_draft_id"] = staged_id
                    ep["qc_score"] = f"Tech: {tech_score} | Creative: {creative_score}"
                    dur_val = render_result.get("duration", 50.0)
                    ep["duration_sec"] = dur_val
                    ep["target_duration_sec"] = 50.0
                    ep["duration_compliant"] = (48.0 <= dur_val <= 52.0)
                    ep["wpm"] = render_result.get("wpm")
                    ep["rendered_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    job["completed_count"] += 1

                    job["logs"].append(
                        f"[{time.strftime('%H:%M:%S')}] ✓ Completed {ep['story_title']} Part {part_num} "
                        f"({dur_val:.1f}s, {render_result.get('wpm')} WPM, QC: {tech_score}/100). Staged as {staged_id}."
                    )
                    self._save_jobs()

                except Exception as render_err:
                    logger.exception(f"Error rendering episode {ep['key']}: {render_err}")
                    ep["status"] = "failed"
                    ep["error"] = str(render_err)
                    job["failed_count"] += 1
                    job["logs"].append(f"[{time.strftime('%H:%M:%S')}] ✗ FAILED Part {part_num}: {render_err}")
                    self._save_jobs()

            # Finish loop
            if job["failed_count"] > 0 and job["completed_count"] < job["total_episodes"]:
                job["status"] = "completed_with_errors"
            elif job["completed_count"] == job["total_episodes"]:
                job["status"] = "completed"
            else:
                job["status"] = "completed"

            job["current_item"] = None
            job["logs"].append(
                f"[{time.strftime('%H:%M:%S')}] Batch production finished. "
                f"{job['completed_count']} successful, {job['failed_count']} failed."
            )
            self._save_jobs()

        except asyncio.CancelledError:
            job["status"] = "cancelled"
            job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Job cancelled.")
            self._save_jobs()
        except Exception as loop_err:
            logger.exception(f"Unhandled error in job loop for {job_id}: {loop_err}")
            job["status"] = "failed"
            job["logs"].append(f"[{time.strftime('%H:%M:%S')}] Fatal loop failure: {loop_err}")
            self._save_jobs()


# Global singleton
_bulk_production_service: Optional[BulkProductionService] = None

def get_bulk_production_service() -> BulkProductionService:
    global _bulk_production_service
    if _bulk_production_service is None:
        _bulk_production_service = BulkProductionService()
    return _bulk_production_service
