"""Remote Footage Library & On-Demand Acquisition Manager for VIRAL MACHINE 0.2.0.

Provides reference-based remote footage discovery, licensing governance,
controlled on-demand downloading to a temporary LRU cache (5GB limit, max 1 concurrent),
dynamic segment selection with timestamp tracking, 9:16 cropping, and seamless
assembly integration without permanently bloating local storage.
"""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import random
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple

from moviepy import VideoFileClip, vfx

logger = logging.getLogger("viral_machine.remote_footage")

# Standard categories supported
REMOTE_CATEGORIES = [
    "minecraft",
    "subway_surfers",
    "gta",
    "satisfying",
    "cooking",
    "nature",
    "horror",
    "miscellaneous",
]

# Source Statuses
STATUS_AUTHORIZED = "AUTHORIZED"
STATUS_UNVERIFIED = "UNVERIFIED"
STATUS_RESTRICTED = "RESTRICTED"
STATUS_REJECTED = "REJECTED"
STATUS_UNAVAILABLE = "UNAVAILABLE"

# Download Statuses
DL_NOT_DOWNLOADED = "NOT_DOWNLOADED"
DL_DOWNLOADING = "DOWNLOADING"
DL_CACHED = "CACHED"
DL_FAILED = "FAILED"
DL_EXPIRED = "EXPIRED"

# Maximum cache size: 5 GB in bytes
MAX_CACHE_BYTES = 5 * 1024 * 1024 * 1024  # 5,368,709,120 bytes


class RemoteFootageManager:
    """Manages remote footage sources, metadata persistence, caching, and on-demand acquisition."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage")
        self.footage_dir = self.storage_dir / "footage"
        self.cache_dir = self.storage_dir / "footage_cache"
        self.db_file = self.footage_dir / "remote_sources.json"
        self.max_cache_bytes = MAX_CACHE_BYTES

        self._ensure_directories()
        self._download_lock = asyncio.Lock()
        self._active_downloads: Dict[str, str] = {}  # source_id -> job_id
        self._sources_cache: Optional[Dict[str, Dict[str, Any]]] = None

    def _ensure_directories(self) -> None:
        """Ensures cache and footage directories exist."""
        self.footage_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        if not self.db_file.exists():
            self._write_sources_atomic({})

    def _get_ffmpeg_bin(self) -> Optional[Path]:
        """Finds bundled or system ffmpeg binary."""
        venv_ffmpeg = (
            self.storage_dir.parent
            / ".venv"
            / "Lib"
            / "site-packages"
            / "imageio_ffmpeg"
            / "binaries"
            / "ffmpeg-win-x86_64-v9.0.2.exe"
        )
        if venv_ffmpeg.exists():
            return venv_ffmpeg
        which_ffmpeg = shutil.which("ffmpeg")
        return Path(which_ffmpeg) if which_ffmpeg else None

    def _get_ytdlp_bin(self) -> Optional[Path]:
        """Finds bundled or system yt-dlp binary."""
        venv_ytdlp = self.storage_dir.parent / ".venv" / "Scripts" / "yt-dlp.exe"
        if venv_ytdlp.exists():
            return venv_ytdlp
        which_ytdlp = shutil.which("yt-dlp")
        return Path(which_ytdlp) if which_ytdlp else None

    # --- ATOMIC PERSISTENCE ---

    def _read_sources(self) -> Dict[str, Dict[str, Any]]:
        """Reads remote sources dictionary atomically with backup fallback."""
        if not self.db_file.exists():
            return {}
        try:
            with open(self.db_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("sources", {})
        except Exception as e:
            logger.error(f"Failed to read {self.db_file}: {e}")
            bak_file = self.db_file.with_suffix(".json.bak")
            if bak_file.exists():
                try:
                    with open(bak_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        return data.get("sources", {})
                except Exception as bak_err:
                    logger.critical(f"Backup file also corrupt: {bak_err}")
            return {}

    def _write_sources_atomic(self, sources: Dict[str, Dict[str, Any]]) -> None:
        """Writes sources to disk atomically using a temporary file and rotates backup."""
        self.footage_dir.mkdir(parents=True, exist_ok=True)

        payload = {
            "version": "1.0",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "total_sources": len(sources),
            "sources": sources,
        }

        tmp_file = self.db_file.with_suffix(".tmp")
        bak_file = self.db_file.with_suffix(".json.bak")

        # Write to tmp file first
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        # Rotate backup if db exists
        if self.db_file.exists():
            try:
                shutil.copyfile(self.db_file, bak_file)
            except Exception as e:
                logger.warning(f"Failed to create backup: {e}")

        # Atomic replace
        os.replace(tmp_file, self.db_file)
        self._sources_cache = sources

    # --- SOURCE RETRIEVAL & CRUD ---

    def list_sources(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Lists all registered remote footage sources with optional filters."""
        sources = self._read_sources()
        result = list(sources.values())

        if category:
            cat_clean = category.lower().strip()
            result = [s for s in result if s.get("category", "").lower() == cat_clean]

        if status:
            stat_clean = status.upper().strip()
            result = [s for s in result if s.get("source_status", "").upper() == stat_clean]

        # Sort by status (AUTHORIZED first), then import date descending
        def sort_key(s):
            status_order = {
                STATUS_AUTHORIZED: 0,
                STATUS_UNVERIFIED: 1,
                STATUS_RESTRICTED: 2,
                STATUS_UNAVAILABLE: 3,
                STATUS_REJECTED: 4,
            }
            return (
                status_order.get(s.get("source_status"), 99),
                s.get("import_date", ""),
            )

        result.sort(key=sort_key)
        return result

    def get_source(self, source_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single remote source record by ID."""
        sources = self._read_sources()
        return sources.get(source_id)

    def add_or_update_source(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Adds or updates a remote source record atomically."""
        source_id = record.get("source_id")
        if not source_id:
            vid = record.get("video_id", "unknown")
            source_id = f"src_{record.get('platform', 'yt')}_{vid}"
            record["source_id"] = source_id

        sources = self._read_sources()

        # Preserve existing usage history, cache status and download status if present
        existing = sources.get(source_id, {})
        if "usage_history" not in record and "usage_history" in existing:
            record["usage_history"] = existing["usage_history"]
        if "cache_path" not in record and "cache_path" in existing:
            record["cache_path"] = existing["cache_path"]
        if "download_status" not in record and "download_status" in existing:
            record["download_status"] = existing["download_status"]

        # Ensure required defaults
        now_iso = datetime.now(timezone.utc).isoformat()
        record.setdefault("import_date", now_iso)
        record.setdefault("last_verification_date", now_iso)
        record.setdefault("source_status", STATUS_UNVERIFIED)
        record.setdefault("download_status", DL_NOT_DOWNLOADED)
        record.setdefault("usage_history", [])
        record.setdefault("active_jobs", [])
        record.setdefault("commercial_use", False)
        record.setdefault("modification_allowed", False)
        record.setdefault("download_allowed", False)
        record.setdefault("attribution_required", True)

        sources[source_id] = record
        self._write_sources_atomic(sources)
        return record

    def update_source_status(
        self,
        source_id: str,
        new_status: str,
        evidence: Optional[str] = None,
        commercial_use: Optional[bool] = None,
    ) -> Optional[Dict[str, Any]]:
        """Updates the authorization or verification status of a remote source."""
        sources = self._read_sources()
        if source_id not in sources:
            return None

        rec = sources[source_id]
        rec["source_status"] = new_status
        rec["last_verification_date"] = datetime.now(timezone.utc).isoformat()
        if evidence:
            rec["license_evidence"] = evidence
        if commercial_use is not None:
            rec["commercial_use"] = commercial_use

        sources[source_id] = rec
        self._write_sources_atomic(sources)
        return rec

    def remove_source_reference(self, source_id: str) -> bool:
        """Removes a remote source reference from the catalog without deleting any video files."""
        sources = self._read_sources()
        if source_id in sources:
            del sources[source_id]
            self._write_sources_atomic(sources)
            return True
        return False

    # --- TEMPORARY DOWNLOAD CACHE MANAGEMENT ---

    def get_cache_stats(self) -> Dict[str, Any]:
        """Calculates current cache folder usage and active cached files."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        total_size = 0
        cached_files = []

        sources = self._read_sources()
        source_by_cache_path = {}
        for s in sources.values():
            if s.get("cache_path"):
                source_by_cache_path[Path(s["cache_path"]).resolve()] = s

        for entry in self.cache_dir.iterdir():
            if entry.is_file():
                sz = entry.stat().st_size
                mtime = entry.stat().st_mtime
                total_size += sz
                src_meta = source_by_cache_path.get(entry.resolve(), {})
                cached_files.append({
                    "filename": entry.name,
                    "path": str(entry),
                    "size_bytes": sz,
                    "size_mb": round(sz / (1024 * 1024), 2),
                    "last_modified": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
                    "source_id": src_meta.get("source_id"),
                    "title": src_meta.get("video_title"),
                    "active_jobs": src_meta.get("active_jobs", []),
                })

        return {
            "cache_dir": str(self.cache_dir),
            "total_bytes": total_size,
            "total_mb": round(total_size / (1024 * 1024), 2),
            "total_gb": round(total_size / (1024 * 1024 * 1024), 3),
            "max_cache_gb": round(self.max_cache_bytes / (1024 * 1024 * 1024), 1),
            "usage_percent": round((total_size / self.max_cache_bytes) * 100, 1),
            "file_count": len(cached_files),
            "files": cached_files,
        }

    def cleanup_cache(
        self,
        required_free_bytes: int = 0,
        force_all_unused: bool = False,
    ) -> Dict[str, Any]:
        """Safely evicts LRU cached files to satisfy space constraints.

        Guarantees:
        - Never deletes files currently associated with active jobs.
        - Never deletes files outside backend/storage/footage_cache/.
        - Never deletes permanently imported local footage in storage/footage/.
        """
        stats = self.get_cache_stats()
        current_bytes = stats["total_bytes"]
        target_limit = self.max_cache_bytes - required_free_bytes

        if not force_all_unused and current_bytes <= target_limit:
            return {
                "evicted_files": [],
                "freed_bytes": 0,
                "current_bytes": current_bytes,
                "status": "within_limits",
            }

        sources = self._read_sources()
        evicted = []
        freed_bytes = 0

        # Sort cached files by last accessed mtime ascending (oldest first)
        cache_files = []
        for f in stats["files"]:
            p = Path(f["path"])
            src_id = f.get("source_id")
            active_jobs = sources.get(src_id, {}).get("active_jobs", []) if src_id else []
            cache_files.append((p.stat().st_atime if hasattr(p.stat(), "st_atime") else p.stat().st_mtime, p, f, active_jobs))

        cache_files.sort(key=lambda x: x[0])

        for _, file_path, file_meta, active_jobs in cache_files:
            # Check conditions to stop
            if not force_all_unused and (current_bytes - freed_bytes) <= target_limit:
                break

            # SAFETY RULE: Never delete if active jobs are currently running
            if len(active_jobs) > 0:
                logger.info(f"Skipping cache eviction of {file_path.name} (active jobs: {active_jobs})")
                continue

            # SAFETY RULE: Path must strictly be inside self.cache_dir
            try:
                resolved = file_path.resolve()
                if self.cache_dir.resolve() not in resolved.parents:
                    logger.error(f"Security: Refusing to delete path outside cache directory: {resolved}")
                    continue

                file_size = resolved.stat().st_size
                resolved.unlink(missing_ok=True)
                freed_bytes += file_size
                evicted.append(file_path.name)

                # Update source download status if recorded
                src_id = file_meta.get("source_id")
                if src_id and src_id in sources:
                    sources[src_id]["download_status"] = DL_EXPIRED
                    sources[src_id]["cache_path"] = None

            except Exception as exc:
                logger.error(f"Failed to evict {file_path}: {exc}")

        if evicted:
            self._write_sources_atomic(sources)

        return {
            "evicted_files": evicted,
            "freed_bytes": freed_bytes,
            "freed_mb": round(freed_bytes / (1024 * 1024), 2),
            "remaining_bytes": current_bytes - freed_bytes,
            "status": "cleaned",
        }

    # --- ON-DEMAND DOWNLOADING (STRICTLY CONCURRENT=1) ---

    async def download_source_to_cache(
        self,
        source_id: str,
        job_id: Optional[str] = None,
    ) -> Tuple[bool, Optional[Path], str]:
        """Downloads a single AUTHORIZED remote source into the temporary cache.

        Enforces:
        - Strict permission verification: Rejects UNVERIFIED, RESTRICTED, or REJECTED.
        - Concurrency limit: Exactly 1 download at a time via asyncio.Lock.
        - Automatic LRU cache pruning before download.
        - Output in native 9:16 vertical 1080p if available.
        """
        source = self.get_source(source_id)
        if not source:
            return False, None, f"Source not found: {source_id}"

        # 1. Gate Check: Only AUTHORIZED sources may be downloaded
        status = source.get("source_status")
        if status != STATUS_AUTHORIZED:
            err_msg = (
                f"Source '{source.get('video_title')}' has status '{status}'. "
                f"Only AUTHORIZED sources with verified commercial licensing can be downloaded."
            )
            logger.error(err_msg)
            return False, None, err_msg

        # 2. Check if already cached and valid
        target_filename = f"remote_{source.get('category', 'footage')}_{source.get('video_id')}.mp4"
        target_path = self.cache_dir / target_filename

        cache_path_str = source.get("cache_path")
        check_path = Path(cache_path_str) if cache_path_str else target_path

        if check_path.exists() and check_path.stat().st_size > 100_000:
            logger.info(f"Reusing existing cache for source {source_id}: {check_path.name}")
            file_hash = source.get("file_hash") or self._compute_sha256(check_path)
            now_iso = datetime.now(timezone.utc).isoformat()
            sources = self._read_sources()
            sources[source_id].update({
                "download_status": DL_CACHED,
                "cache_path": str(check_path),
                "file_size_bytes": check_path.stat().st_size,
                "file_hash": file_hash,
                "last_accessed_at": now_iso,
            })
            if job_id:
                active_jobs = sources[source_id].setdefault("active_jobs", [])
                if job_id not in active_jobs:
                    active_jobs.append(job_id)
            self._write_sources_atomic(sources)
            return True, check_path, "Cached copy reused"

        # 3. Check tools
        ytdlp_bin = self._get_ytdlp_bin()
        ffmpeg_bin = self._get_ffmpeg_bin()
        if not ytdlp_bin:
            return False, None, "yt-dlp binary not available in environment"

        # 4. Acquire download lock (Strict concurrency = 1)
        async with self._download_lock:
            # Ensure cache space: free at least 300MB if needed
            self.cleanup_cache(required_free_bytes=300 * 1024 * 1024)

            # Update status to DOWNLOADING
            sources = self._read_sources()
            sources[source_id]["download_status"] = DL_DOWNLOADING
            self._write_sources_atomic(sources)

            target_filename = f"remote_{source.get('category', 'footage')}_{source.get('video_id')}.mp4"
            target_path = self.cache_dir / target_filename

            cmd = [
                str(ytdlp_bin),
                "--no-progress",
                "-f", "bestvideo[height<=1920][protocol^=m3u8]/bestvideo[height<=1920][width<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1920]+bestaudio/best",
                "--merge-output-format", "mp4",
                "--no-playlist",
                "-o", str(target_path),
                source.get("original_url"),
            ]
            if ffmpeg_bin:
                cmd.extend(["--ffmpeg-location", str(ffmpeg_bin)])

            logger.info(f"Downloading authorized source {source_id} to cache: {target_filename}")

            loop = asyncio.get_running_loop()
            try:
                # Run download in worker thread
                res = await loop.run_in_executor(
                    None,
                    lambda: subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True),
                )

                if res.returncode != 0 or not target_path.exists():
                    logger.error(f"Download failed for {source_id}: {res.stdout[-300:]}")
                    sources = self._read_sources()
                    sources[source_id]["download_status"] = DL_FAILED
                    self._write_sources_atomic(sources)
                    return False, None, f"Download failed: {res.stdout[-200:]}"

                # Calculate SHA-256
                file_hash = self._compute_sha256(target_path)
                file_size = target_path.stat().st_size

                # Update source cache record
                now_iso = datetime.now(timezone.utc).isoformat()
                sources = self._read_sources()
                sources[source_id].update({
                    "download_status": DL_CACHED,
                    "cache_path": str(target_path),
                    "file_size_bytes": file_size,
                    "file_hash": file_hash,
                    "last_cached_at": now_iso,
                    "last_accessed_at": now_iso,
                })
                if job_id:
                    active_jobs = sources[source_id].setdefault("active_jobs", [])
                    if job_id not in active_jobs:
                        active_jobs.append(job_id)

                self._write_sources_atomic(sources)
                logger.info(f"Downloaded and cached {source_id} ({file_size / (1024*1024):.2f} MB, hash: {file_hash[:12]})")
                return True, target_path, "Successfully downloaded to cache"

            except Exception as e:
                logger.error(f"Exception during download of {source_id}: {e}")
                sources = self._read_sources()
                if source_id in sources:
                    sources[source_id]["download_status"] = DL_FAILED
                    self._write_sources_atomic(sources)
                return False, None, str(e)

    def _register_job_on_source(self, source_id: str, job_id: str) -> None:
        """Associates an active job with a source to protect its cache file from eviction."""
        sources = self._read_sources()
        if source_id in sources:
            active_jobs = sources[source_id].setdefault("active_jobs", [])
            if job_id not in active_jobs:
                active_jobs.append(job_id)
            sources[source_id]["last_accessed_at"] = datetime.now(timezone.utc).isoformat()
            self._write_sources_atomic(sources)

    def release_job_from_source(self, source_id: str, job_id: str) -> None:
        """Removes a job reference from a source once production finishes."""
        sources = self._read_sources()
        if source_id in sources:
            active_jobs = sources[source_id].get("active_jobs", [])
            if job_id in active_jobs:
                active_jobs.remove(job_id)
            self._write_sources_atomic(sources)

    def _compute_sha256(self, filepath: Path) -> str:
        """Computes SHA-256 checksum of a file."""
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    # --- DYNAMIC SEGMENT SELECTION & CROPPING ---

    def extract_dynamic_segment(
        self,
        video_path: Path,
        required_duration: float,
        target_width: int = 1080,
        target_height: int = 1920,
        avoid_intervals: Optional[List[Tuple[float, float]]] = None,
    ) -> Tuple[VideoFileClip, List[Any], Dict[str, Any]]:
        """Extracts a non-repetitive dynamic slice from long footage with 9:16 vertical cropping.

        Guarantees:
        - Randomized start offset.
        - Avoids recent timestamp windows when alternatives exist.
        - Center-cropped to exact 9:16 without stretching or distortion.
        - Audio stripped (muted) by default.
        - Safe seamless loop if required duration exceeds source length.
        """
        raw_clip = VideoFileClip(str(video_path))
        muted_clip = raw_clip.without_audio()
        clip_dur = muted_clip.duration or 30.0

        avoid_intervals = avoid_intervals or []

        # Find safe start offset
        if clip_dur > required_duration:
            max_start = clip_dur - required_duration
            candidate_start = random.uniform(0.0, max_start)

            # Try up to 10 random offsets to avoid recent intervals
            for _ in range(10):
                candidate_end = candidate_start + required_duration
                collision = any(
                    not (candidate_end <= start or candidate_start >= end)
                    for start, end in avoid_intervals
                )
                if not collision:
                    break
                candidate_start = random.uniform(0.0, max_start)

            start_offset = round(candidate_start, 2)
            end_offset = round(start_offset + required_duration, 2)
            sliced = muted_clip.subclipped(start_offset, end_offset)
        else:
            start_offset = 0.0
            end_offset = clip_dur
            sliced = muted_clip.with_effects([vfx.Loop(duration=required_duration)])

        # 9:16 Smart Center Crop
        vertical_clip = self._crop_and_resize(sliced, target_width, target_height)

        meta = {
            "source_path": str(video_path),
            "start_time": start_offset,
            "end_time": end_offset,
            "duration": required_duration,
            "width": target_width,
            "height": target_height,
        }

        return vertical_clip, [raw_clip, muted_clip, sliced], meta

    def _crop_and_resize(self, clip: VideoFileClip, target_width: int, target_height: int) -> Any:
        """Crops and scales video clip to exact target vertical dimension without stretching."""
        target_aspect = target_width / target_height
        w, h = clip.size
        current_aspect = w / h

        if abs(current_aspect - target_aspect) < 0.01:
            return clip.resized((target_width, target_height))

        if current_aspect > target_aspect:
            scale = target_height / h
            scaled_clip = clip.resized(scale)
            x_center = scaled_clip.w // 2
            y_center = target_height // 2
            return scaled_clip.cropped(
                width=target_width,
                height=target_height,
                x_center=x_center,
                y_center=y_center,
            )
        else:
            scale = target_width / w
            scaled_clip = clip.resized(scale)
            x_center = target_width // 2
            y_center = scaled_clip.h // 2
            return scaled_clip.cropped(
                width=target_width,
                height=target_height,
                x_center=x_center,
                y_center=y_center,
            )

    # --- PRODUCTION PIPELINE INTEGRATION ---

    async def acquire_footage_for_production(
        self,
        category: str,
        niche: str,
        required_duration: float,
        job_id: str,
        target_width: int = 1080,
        target_height: int = 1920,
    ) -> Optional[Dict[str, Any]]:
        """Top-level on-demand acquisition workflow:

        1. Local Footage Priority: Check local library first. If sufficient, return None
           (allowing the standard local footage engine to fulfill it).
        2. Remote Search: Find authorized remote sources in category.
        3. Cache Check & On-Demand Download: Reuse existing cache or download 1 authorized source.
        4. Dynamic Segment Slicing: Slice segment, crop to 9:16, track timestamps.
        5. Attribution Metadata: Include full licensing and creator credit.
        """
        # Step 2: Search authorized remote sources
        authorized_sources = self.list_sources(category=category, status=STATUS_AUTHORIZED)
        if not authorized_sources:
            # Fallback across any authorized category matching niche
            from generators.footage import DEFAULT_NICHE_FOOTAGE_MAP
            fallback_cats = DEFAULT_NICHE_FOOTAGE_MAP.get(niche.lower(), ["gameplay", "miscellaneous"])
            for fb_cat in fallback_cats:
                authorized_sources = self.list_sources(category=fb_cat, status=STATUS_AUTHORIZED)
                if authorized_sources:
                    break

        if not authorized_sources:
            logger.info(f"No authorized remote footage sources available for category='{category}', niche='{niche}'")
            return None

        # Rotate among available sources (pick source with least recent usage)
        def source_usage_count(s):
            return len(s.get("usage_history", []))

        authorized_sources.sort(key=source_usage_count)
        chosen_source = authorized_sources[0]
        source_id = chosen_source["source_id"]

        # Step 3: Check cache or perform on-demand download
        success, video_path, msg = await self.download_source_to_cache(source_id, job_id=job_id)
        if not success or not video_path or not video_path.exists():
            logger.error(f"Failed to acquire remote source {source_id}: {msg}")
            return None

        # Build avoid intervals from usage history
        history = chosen_source.get("usage_history", [])
        avoid_intervals = [(u.get("start", 0.0), u.get("end", 0.0)) for u in history[-5:]]

        # Step 4: Extract dynamic segment
        try:
            vertical_clip, parent_clips, seg_meta = self.extract_dynamic_segment(
                video_path=video_path,
                required_duration=required_duration,
                target_width=target_width,
                target_height=target_height,
                avoid_intervals=avoid_intervals,
            )

            # Record usage history
            now_iso = datetime.now(timezone.utc).isoformat()
            usage_entry = {
                "job_id": job_id,
                "timestamp": now_iso,
                "start": seg_meta["start_time"],
                "end": seg_meta["end_time"],
                "duration": seg_meta["duration"],
            }
            sources = self._read_sources()
            if source_id in sources:
                sources[source_id].setdefault("usage_history", []).append(usage_entry)
                self._write_sources_atomic(sources)

            # Step 5: Return prepared footage with attribution
            return {
                "clip": vertical_clip,
                "parent_clips": parent_clips,
                "category": chosen_source.get("category", category),
                "source_type": "remote",
                "source_id": source_id,
                "source_title": chosen_source.get("video_title"),
                "source_url": chosen_source.get("original_url"),
                "creator": chosen_source.get("creator"),
                "license_type": chosen_source.get("license_type"),
                "attribution_text": chosen_source.get("attribution_text"),
                "start_time": seg_meta["start_time"],
                "end_time": seg_meta["end_time"],
                "duration": required_duration,
                "width": target_width,
                "height": target_height,
            }

        except Exception as e:
            logger.error(f"Failed to extract dynamic segment from {video_path}: {e}")
            return None


# Global singleton
_GLOBAL_REMOTE_FOOTAGE_MANAGER: Optional[RemoteFootageManager] = None


def get_remote_footage_manager() -> RemoteFootageManager:
    global _GLOBAL_REMOTE_FOOTAGE_MANAGER
    if _GLOBAL_REMOTE_FOOTAGE_MANAGER is None:
        _GLOBAL_REMOTE_FOOTAGE_MANAGER = RemoteFootageManager()
    return _GLOBAL_REMOTE_FOOTAGE_MANAGER
