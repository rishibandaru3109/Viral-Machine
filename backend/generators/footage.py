"""Background Footage Engine for VIRAL MACHINE 0.2.0.

Provides reusable local footage discovery, validation, category management,
niche matching, vertical 9:16 smart cropping, randomized start offsets,
and safe looping/concatenation without modifying source files.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import random
from typing import Any, Dict, List, Optional, Tuple

from moviepy import VideoFileClip, concatenate_videoclips, vfx

logger = logging.getLogger("viral_machine.footage")

# Standard local categories in backend/storage/footage/
FOOTAGE_CATEGORIES = [
    "gameplay",
    "minecraft",
    "subway_surfers",
    "gta",
    "satisfying",
    "cooking",
    "nature",
    "horror",
    "miscellaneous",
]

# Niche-to-category default fallback chains
DEFAULT_NICHE_FOOTAGE_MAP: Dict[str, List[str]] = {
    "horror": ["horror", "gameplay", "miscellaneous"],
    "drama": ["minecraft", "subway_surfers", "gameplay", "miscellaneous"],
    "brainrot": ["gameplay", "subway_surfers", "satisfying", "minecraft", "miscellaneous"],
    "facts": ["gameplay", "nature", "satisfying", "subway_surfers", "miscellaneous"],
    "cooking": ["cooking", "satisfying", "miscellaneous"],
    "urban_legends": ["horror", "nature", "miscellaneous"],
    "paradoxes": ["nature", "satisfying", "gameplay", "miscellaneous"],
}

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


class FootageEngine:
    """Manages the local reusable background footage repository."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage")
        self.footage_dir = self.storage_dir / "footage"
        self._ensure_directories()
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._last_scan: Optional[datetime] = None

    def _ensure_directories(self) -> None:
        """Ensures all footage category directories exist on disk."""
        self.footage_dir.mkdir(parents=True, exist_ok=True)
        for cat in FOOTAGE_CATEGORIES:
            (self.footage_dir / cat).mkdir(parents=True, exist_ok=True)

    def scan_library(self, force_refresh: bool = False) -> Dict[str, Any]:
        """Scans all footage folders, validating video files and extracting metadata."""
        self._ensure_directories()
        results: Dict[str, Dict[str, Any]] = {}
        total_clips = 0
        total_duration = 0.0
        empty_categories = []

        for category in FOOTAGE_CATEGORIES:
            cat_dir = self.footage_dir / category
            category_clips: List[Dict[str, Any]] = []
            category_duration = 0.0

            # Find all video files
            for file_path in cat_dir.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS:
                    meta = self._inspect_video_file(file_path, category, force_refresh=force_refresh)
                    if meta.get("is_valid", False):
                        category_clips.append(meta)
                        category_duration += meta.get("duration", 0.0)

            total_clips += len(category_clips)
            total_duration += category_duration

            has_sufficient = category_duration >= 15.0
            if len(category_clips) == 0:
                empty_categories.append(category)

            results[category] = {
                "name": category,
                "clip_count": len(category_clips),
                "total_duration": round(category_duration, 2),
                "has_sufficient_footage": has_sufficient,
                "clips": category_clips,
            }

        self._last_scan = datetime.now(timezone.utc)

        return {
            "library_path": str(self.footage_dir),
            "total_clips": total_clips,
            "total_duration": round(total_duration, 2),
            "categories": results,
            "empty_categories": empty_categories,
            "niche_defaults": DEFAULT_NICHE_FOOTAGE_MAP,
            "last_scan": self._last_scan.isoformat(),
        }

    def _inspect_video_file(
        self,
        file_path: Path,
        category: str,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """Validates a single video file and caches its metadata."""
        cache_key = str(file_path)
        stat = file_path.stat()
        mtime = stat.st_mtime
        size = stat.st_size

        if not force_refresh and cache_key in self._cache:
            cached = self._cache[cache_key]
            if cached.get("mtime") == mtime and cached.get("file_size") == size:
                return cached

        # Minimum file size check (at least 10KB to avoid empty/corrupted headers)
        if size < 10_000:
            return {
                "filename": file_path.name,
                "path": str(file_path),
                "category": category,
                "file_size": size,
                "is_valid": False,
                "error": "File size too small (<10KB)",
                "mtime": mtime,
            }

        try:
            clip = VideoFileClip(str(file_path))
            duration = clip.duration
            w, h = clip.size
            fps = clip.fps or 24.0
            has_audio = clip.audio is not None
            clip.close()

            if duration is None or duration < 1.0:
                return {
                    "filename": file_path.name,
                    "path": str(file_path),
                    "category": category,
                    "file_size": size,
                    "is_valid": False,
                    "error": "Duration is less than 1.0s or unreadable",
                    "mtime": mtime,
                }

            meta = {
                "filename": file_path.name,
                "path": str(file_path),
                "category": category,
                "duration": round(duration, 2),
                "width": w,
                "height": h,
                "aspect_ratio": f"{w}:{h}",
                "fps": round(fps, 2),
                "has_audio": has_audio,
                "file_size": size,
                "is_valid": True,
                "mtime": mtime,
            }
            self._cache[cache_key] = meta
            return meta

        except Exception as exc:
            return {
                "filename": file_path.name,
                "path": str(file_path),
                "category": category,
                "file_size": size,
                "is_valid": False,
                "error": f"Failed to read video metadata: {str(exc)}",
                "mtime": mtime,
            }

    def get_category_for_niche(self, niche: str, category_override: Optional[str] = None) -> str:
        """Determines best footage category for a given niche with override support."""
        if category_override and category_override in FOOTAGE_CATEGORIES:
            return category_override

        niche_key = niche.lower().strip()
        candidates = DEFAULT_NICHE_FOOTAGE_MAP.get(niche_key, ["gameplay", "miscellaneous"])
        return candidates[0]

    def find_best_footage_category(
        self,
        niche: str,
        category_override: Optional[str] = None,
    ) -> Tuple[Optional[str], List[Dict[str, Any]]]:
        """Finds an available category with valid footage for the given niche."""
        library = self.scan_library()

        # If override specified, check it first
        if category_override and category_override in library["categories"]:
            cat_data = library["categories"][category_override]
            if cat_data["clip_count"] > 0:
                return category_override, cat_data["clips"]

        # Check candidate categories in priority order
        niche_key = niche.lower().strip()
        candidates = DEFAULT_NICHE_FOOTAGE_MAP.get(niche_key, ["gameplay", "miscellaneous"])

        for cat in candidates:
            if cat in library["categories"]:
                cat_data = library["categories"][cat]
                if cat_data["clip_count"] > 0:
                    return cat, cat_data["clips"]

        # Final check across any category with footage
        for cat, cat_data in library["categories"].items():
            if cat_data["clip_count"] > 0:
                return cat, cat_data["clips"]

        return None, []

    def crop_and_resize_to_vertical(
        self,
        clip: VideoFileClip,
        target_width: int = 1080,
        target_height: int = 1920,
    ) -> Any:
        """Crops and resizes a video clip to vertical 9:16 without stretching."""
        target_aspect = target_width / target_height  # 9/16 = 0.5625
        w, h = clip.size
        current_aspect = w / h

        if abs(current_aspect - target_aspect) < 0.01:
            # Already 9:16 aspect ratio
            return clip.resized((target_width, target_height))

        if current_aspect > target_aspect:
            # Clip is wider than 9:16 (e.g. 16:9 landscape) -> scale height to fill, center crop width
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
            # Clip is taller/narrower than 9:16 -> scale width to fill, center crop height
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

    def prepare_background_clip(
        self,
        niche: str,
        required_duration: float,
        category_override: Optional[str] = None,
        target_width: int = 1080,
        target_height: int = 1920,
    ) -> Optional[Dict[str, Any]]:
        """Selects, slices, center-crops to 9:16, loops if necessary, and mutes footage.

        Returns a dictionary containing the prepared MoviePy clip and metadata,
        or None if no suitable footage exists.
        """
        category, clips = self.find_best_footage_category(niche, category_override)
        if not category or not clips:
            logger.info(f"No footage found for niche='{niche}', category_override='{category_override}'")
            return None

        # Pick random clip from available clips in the category
        chosen_meta = random.choice(clips)
        clip_path = Path(chosen_meta["path"])

        if not clip_path.exists():
            return None

        try:
            raw_clip = VideoFileClip(str(clip_path))
            # Always strip original footage audio
            muted_clip = raw_clip.without_audio()
            clip_dur = muted_clip.duration

            # Handle duration: slice with randomized start or safe loop
            if clip_dur >= required_duration:
                # Random start offset
                max_start = max(0.0, clip_dur - required_duration)
                start_offset = random.uniform(0.0, max_start)
                sliced_clip = muted_clip.subclipped(start_offset, start_offset + required_duration)
                logger.info(
                    f"Selected footage '{clip_path.name}' ({category}) from {start_offset:.2f}s "
                    f"to {start_offset + required_duration:.2f}s (required: {required_duration:.2f}s)"
                )
            else:
                # Clip is shorter than required duration -> apply safe loop effect
                logger.info(
                    f"Footage '{clip_path.name}' duration ({clip_dur:.2f}s) is shorter than "
                    f"required ({required_duration:.2f}s). Applying seamless loop."
                )
                sliced_clip = muted_clip.with_effects([vfx.Loop(duration=required_duration)])

            # Smart crop and resize to 9:16 vertical without stretching
            vertical_clip = self.crop_and_resize_to_vertical(
                sliced_clip,
                target_width=target_width,
                target_height=target_height,
            )

            return {
                "clip": vertical_clip,
                "parent_clips": [raw_clip, muted_clip, sliced_clip],
                "category": category,
                "source_file": chosen_meta["filename"],
                "source_path": chosen_meta["path"],
                "duration": required_duration,
                "width": target_width,
                "height": target_height,
            }

        except Exception as exc:
            logger.error(f"Failed to prepare footage clip from {clip_path}: {exc}")
            return None

    def prepare_paced_background_clip(
        self,
        niche: str,
        required_duration: float,
        target_segment_duration: float = 6.5,
        category_override: Optional[str] = None,
        target_width: int = 1080,
        target_height: int = 1920,
    ) -> Optional[Dict[str, Any]]:
        """Prepares a multi-segment background visual track with 1.0x natural playback speed.

        Changes footage segments approximately every 5–8 seconds without accelerating gameplay,
        maintaining visual immersion without competing with story narration.
        """
        category, clips = self.find_best_footage_category(niche, category_override)
        if not category or not clips:
            logger.info(f"No footage found for niche='{niche}', category_override='{category_override}'")
            return None

        # Determine number of segments so individual segments fall within 5.0s - 8.0s range
        clamped_target = max(5.0, min(target_segment_duration, 8.0))
        num_segments = max(1, round(required_duration / clamped_target))
        seg_dur = required_duration / num_segments

        chosen_meta = random.choice(clips)
        clip_path = Path(chosen_meta["path"])
        if not clip_path.exists():
            return None

        try:
            raw_clip = VideoFileClip(str(clip_path))
            muted_clip = raw_clip.without_audio()
            total_avail = muted_clip.duration

            parent_clips = [raw_clip, muted_clip]
            segment_clips = []

            if total_avail >= required_duration:
                max_offset = max(0.0, total_avail - seg_dur)
                step = max(seg_dur + 5.0, max_offset / (num_segments + 1)) if max_offset > 0 else 0.0
                start_base = random.uniform(0.0, min(15.0, max_offset)) if max_offset > 0 else 0.0

                for s_idx in range(num_segments):
                    s_start = min((start_base + s_idx * step) % max(1.0, max_offset), max_offset) if max_offset > 0 else 0.0
                    s_clip = muted_clip.subclipped(s_start, s_start + seg_dur)
                    parent_clips.append(s_clip)
                    v_seg = self.crop_and_resize_to_vertical(s_clip, target_width, target_height)
                    parent_clips.append(v_seg)
                    segment_clips.append(v_seg)
            else:
                looped = muted_clip.with_effects([vfx.Loop(duration=required_duration)])
                parent_clips.append(looped)
                for s_idx in range(num_segments):
                    s_start = s_idx * seg_dur
                    s_clip = looped.subclipped(s_start, s_start + seg_dur)
                    parent_clips.append(s_clip)
                    v_seg = self.crop_and_resize_to_vertical(s_clip, target_width, target_height)
                    parent_clips.append(v_seg)
                    segment_clips.append(v_seg)

            if len(segment_clips) == 1:
                final_track = segment_clips[0]
            else:
                final_track = concatenate_videoclips(segment_clips, method="compose")
                parent_clips.append(final_track)

            logger.info(
                f"Prepared paced background track: {num_segments} segments (~{seg_dur:.2f}s each at 1.0x speed) "
                f"from '{clip_path.name}' ({category}) totaling {required_duration:.2f}s."
            )

            return {
                "clip": final_track,
                "parent_clips": parent_clips,
                "category": category,
                "source_file": chosen_meta["filename"],
                "source_path": chosen_meta["path"],
                "duration": required_duration,
                "width": target_width,
                "height": target_height,
                "num_segments": num_segments,
                "segment_duration": round(seg_dur, 2),
                "playback_speed": 1.0,
            }
        except Exception as exc:
            logger.error(f"Failed to prepare paced background footage ({exc}), falling back to standard slice.")
            return self.prepare_background_clip(
                niche=niche,
                required_duration=required_duration,
                category_override=category_override,
                target_width=target_width,
                target_height=target_height,
            )


# Global singleton instance
_GLOBAL_FOOTAGE_ENGINE: Optional[FootageEngine] = None


def get_footage_engine() -> FootageEngine:
    global _GLOBAL_FOOTAGE_ENGINE
    if _GLOBAL_FOOTAGE_ENGINE is None:
        _GLOBAL_FOOTAGE_ENGINE = FootageEngine()
    return _GLOBAL_FOOTAGE_ENGINE
