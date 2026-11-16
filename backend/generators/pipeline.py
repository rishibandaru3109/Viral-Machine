"""Complete End-to-End AI Video Generation Pipeline for VIRAL MACHINE 0.2.0.

Orchestrates Voiceover, Visuals, Background Footage, and Assembly engines with real-time
progress tracking, job state management, automated quality control, and video registry persistence.
"""

import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from uuid import uuid4

from .voiceover import get_voiceover_engine
from .visuals import get_visuals_engine
from .assembly import get_assembly_engine
from .qc import get_qc_engine
from .footage import get_footage_engine
from .ffmpeg_assembly import get_ffmpeg_assembly_engine

logger = logging.getLogger("viral_machine.pipeline")


class VideoPipeline:
    """Manages full script-to-video generation jobs and exports."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.storage_dir / "video_registry.json"
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.voiceover_engine = get_voiceover_engine()
        self.visuals_engine = get_visuals_engine()
        self.assembly_engine = get_assembly_engine()
        self.qc_engine = get_qc_engine()
        self.footage_engine = get_footage_engine()

    def _read_registry(self) -> List[Dict[str, Any]]:
        if not self.registry_file.exists():
            return []
        try:
            data = json.loads(self.registry_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _write_registry(self, items: List[Dict[str, Any]]) -> None:
        self.registry_file.write_text(
            json.dumps(items, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def list_vault_videos(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        limit: int = 0,
        include_footage: bool = False
    ) -> Dict[str, Any]:
        """
        Comprehensive Video Vault inventory that dynamically reconciles:
        - Filesystem physical storage (backend/storage/videos/*.mp4)
        - Legacy video registry (backend/storage/video_registry.json)
        - Publishing drafts & history (backend/storage/publishing_staging.json)
        - Footage assets (backend/storage/footage, backend/storage/footage_imports) if requested
        - Detects missing files and stale registry entries
        - Enforces duration compliance tracking (target: 50s, acceptable window: 48.0s - 52.0s)
        """
        import math
        videos_dir = self.storage_dir / "videos"
        reg_items = self._read_registry()

        # Build lookup maps from registry
        reg_by_path = {}
        for r in reg_items:
            vp = r.get("video_path", "")
            if vp:
                reg_by_path[Path(vp).name] = r

        # Build lookup maps from staging
        stg_file = self.storage_dir / "publishing_staging.json"
        stg_data = json.loads(stg_file.read_text(encoding="utf-8")) if stg_file.exists() else {}
        staging_items = stg_data.get("staging", [])
        history_items = stg_data.get("history", [])

        stg_map = {}
        for item in staging_items:
            vp = item.get("video_path", "")
            if vp:
                stg_map[Path(vp).name] = ("staged", item)
        for item in history_items:
            vp = item.get("video_path", "")
            if vp:
                has_valid_vid = bool(
                    item.get("youtube_video_id") or
                    (item.get("result", {}).get("youtube", {}).get("video_id") if isinstance(item.get("result"), dict) else None)
                )
                if item.get("status") == "published" and has_valid_vid:
                    st_val = "published"
                elif item.get("status") in ("unverified", "published"):
                    st_val = "unverified"
                elif item.get("status") in ("dry_run_completed", "dry_run_verified"):
                    st_val = "dry_run_completed"
                else:
                    st_val = item.get("status", "history")
                stg_map[Path(vp).name] = (st_val, item)

        vault_items: List[Dict[str, Any]] = []
        seen_filenames = set()

        # 1. Scan all physical video files in storage/videos/
        if videos_dir.exists():
            for f in sorted(videos_dir.glob("*.mp4")):
                seen_filenames.add(f.name)
                stat = f.stat()
                sz_bytes = stat.st_size
                sz_mb = round(sz_bytes / (1024 * 1024), 2)
                created_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

                reg_match = reg_by_path.get(f.name)
                stg_match = stg_map.get(f.name)

                # Title resolution
                title = None
                if reg_match and reg_match.get("title"):
                    title = reg_match["title"]
                elif stg_match and stg_match[1].get("title"):
                    title = stg_match[1]["title"]
                else:
                    title = f.stem.replace("_", " ").title()

                # Category classification
                cat = "generated_short"
                if f.name.startswith("story_00") or f.name.startswith("story_bulk_"):
                    cat = "serialized_episode"
                elif reg_match and reg_match.get("category"):
                    cat = reg_match["category"]
                elif "explainer" in f.name or "topic" in f.name:
                    cat = "explainer"
                elif "demo" in f.name or "test" in f.name:
                    cat = "animation_preview"

                # Status resolution
                st = "ready"
                if stg_match:
                    st = stg_match[0]
                elif reg_match and reg_match.get("status"):
                    st = reg_match["status"]

                # Duration resolution
                dur = 0.0
                if reg_match and reg_match.get("duration"):
                    dur = float(reg_match["duration"])
                elif stg_match and stg_match[1].get("metadata", {}).get("duration"):
                    dur = float(stg_match[1]["metadata"]["duration"])
                elif reg_match and reg_match.get("duration_seconds"):
                    dur = float(reg_match["duration_seconds"])

                # If duration missing from metadata, probe quickly via bundled FFmpeg
                if dur == 0.0:
                    try:
                        import subprocess
                        ffmpeg_bin = self.storage_dir.parent / ".venv" / "Lib" / "site-packages" / "imageio_ffmpeg" / "binaries" / "ffmpeg-win-x86_64-v9.0.2.exe"
                        if ffmpeg_bin.exists():
                            p_res = subprocess.run([str(ffmpeg_bin), "-i", str(f)], stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                            m_d = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p_res.stderr)
                            if m_d:
                                hh, mm, ss = m_d.groups()
                                dur = round(int(hh) * 3600 + int(mm) * 60 + float(ss), 2)
                    except Exception:
                        pass

                dur_compliant = (48.0 <= dur <= 52.0) if dur > 0 else None

                item_id = (reg_match.get("id") if reg_match else None) or \
                          (stg_match[1].get("id") if stg_match else None) or \
                          f"video_{f.stem}"

                vault_items.append({
                    "id": item_id,
                    "title": title,
                    "filename": f.name,
                    "video_path": str(f.resolve()),
                    "relative_path": f"backend/storage/videos/{f.name}",
                    "url": f"/storage/videos/{f.name}",
                    "file_size": sz_bytes,
                    "file_size_mb": sz_mb,
                    "duration": dur,
                    "duration_seconds": dur,
                    "duration_formatted": f"{int(dur // 60)}:{int(dur % 60):02d}" if dur > 0 else "N/A",
                    "duration_compliant": dur_compliant,
                    "category": cat,
                    "status": st,
                    "created_at": created_iso,
                    "resolution": reg_match.get("resolution", "1080x1920") if reg_match else "1080x1920",
                    "fps": reg_match.get("fps", 60) if reg_match else 60,
                    "qc_score": reg_match.get("qc_score", 100) if reg_match else 100,
                    "is_temporary": False,
                    "missing_file": False,
                    "staged_id": stg_match[1].get("id") if stg_match else None
                })

        # 2. Check for missing files in registry (records pointing to non-existent disk files)
        for r in reg_items:
            vp = Path(r.get("video_path", ""))
            if vp.name and vp.name not in seen_filenames:
                dur = float(r.get("duration") or r.get("duration_seconds") or 0.0)
                vault_items.append({
                    "id": r.get("id", f"missing_{vp.stem}"),
                    "title": r.get("title", vp.name),
                    "filename": vp.name,
                    "video_path": str(vp),
                    "relative_path": f"backend/storage/videos/{vp.name}",
                    "url": f"/storage/videos/{vp.name}",
                    "file_size": 0,
                    "file_size_mb": 0.0,
                    "duration": dur,
                    "duration_seconds": dur,
                    "duration_formatted": f"{int(dur // 60)}:{int(dur % 60):02d}" if dur > 0 else "N/A",
                    "duration_compliant": (48.0 <= dur <= 52.0) if dur > 0 else None,
                    "category": r.get("category", "explainer"),
                    "status": "missing_file",
                    "created_at": r.get("created_at", datetime.now(timezone.utc).isoformat()),
                    "resolution": r.get("resolution", "1080x1920"),
                    "fps": r.get("fps", 60),
                    "qc_score": r.get("qc_score", 0),
                    "is_temporary": False,
                    "missing_file": True
                })

        # 2b. Check for published history items whose local files were deleted post-publishing
        for h in history_items:
            has_valid_vid = bool(
                h.get("youtube_video_id") or
                (h.get("result", {}).get("youtube", {}).get("video_id") if isinstance(h.get("result"), dict) else None)
            )
            is_pub = (h.get("status") == "published" and has_valid_vid)
            vp = Path(h.get("video_path", ""))
            if is_pub and vp.name and vp.name not in seen_filenames:
                seen_filenames.add(vp.name)
                vid_id = h.get("youtube_video_id") or (h.get("result", {}).get("youtube", {}).get("video_id") if isinstance(h.get("result"), dict) else None)
                dur = float(h.get("metadata", {}).get("duration", 0.0))
                vault_items.append({
                    "id": h.get("id", f"published_{vp.stem}"),
                    "title": h.get("title", vp.name),
                    "filename": vp.name,
                    "video_path": str(vp),
                    "relative_path": f"backend/storage/videos/{vp.name}",
                    "url": f"https://www.youtube.com/watch?v={vid_id}" if vid_id else f"/storage/videos/{vp.name}",
                    "file_size": h.get("file_size_bytes", 0),
                    "file_size_mb": round(h.get("file_size_bytes", 0) / (1024 * 1024), 2),
                    "duration": dur,
                    "duration_seconds": dur,
                    "duration_formatted": f"{int(dur // 60)}:{int(dur % 60):02d}" if dur > 0 else "N/A",
                    "duration_compliant": (48.0 <= dur <= 52.0) if dur > 0 else None,
                    "category": "serialized_episode" if vp.name.startswith("story_") else "published_video",
                    "status": "published",
                    "created_at": h.get("published_at") or h.get("created_at") or datetime.now(timezone.utc).isoformat(),
                    "resolution": "1080x1920",
                    "fps": 60,
                    "qc_score": 100,
                    "is_temporary": False,
                    "missing_file": False,
                    "local_file_deleted": h.get("local_file_deleted", True),
                    "youtube_video_id": vid_id,
                    "staged_id": h.get("id")
                })

        # 3. Include source footage assets if requested or if category involves footage
        if include_footage or category in ["source_footage", "permanent_footage", "temporary_cached_footage"]:
            # A. Permanent Library Footage (storage/footage/ and storage/footage_imports/)
            footage_dir = self.storage_dir / "footage"
            imports_dir = self.storage_dir / "footage_imports"
            for fld in [footage_dir, imports_dir]:
                if fld.exists():
                    for f in sorted(fld.rglob("*.mp4")):
                        if "footage_cache" in f.parts:
                            continue
                        stat = f.stat()
                        sz_mb = round(stat.st_size / (1024 * 1024), 2)
                        vault_items.append({
                            "id": f"footage_{f.stem}",
                            "title": f.stem.replace("_", " ").replace("-", " ").title(),
                            "filename": f.name,
                            "video_path": str(f.resolve()),
                            "relative_path": str(f.relative_to(self.storage_dir.parent)),
                            "url": f"/storage/{f.relative_to(self.storage_dir).as_posix()}",
                            "file_size": stat.st_size,
                            "file_size_mb": sz_mb,
                            "duration": 0.0,
                            "duration_seconds": 0.0,
                            "duration_formatted": "Permanent Footage",
                            "duration_compliant": None,
                            "category": "source_footage",
                            "footage_type": "permanent",
                            "status": "permanent",
                            "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                            "resolution": "1080x1920",
                            "fps": 60,
                            "qc_score": 100,
                            "is_temporary": False,
                            "missing_file": False
                        })

            # B. Temporary Downloaded Footage Cache (storage/footage_cache/*.mp4)
            cache_dir = self.storage_dir / "footage_cache"
            if cache_dir.exists():
                from generators.remote_footage import get_remote_footage_manager
                remote_mgr = get_remote_footage_manager()
                sources_dict = remote_mgr._read_sources()
                cache_to_source = {}
                for sid, srec in sources_dict.items():
                    cp = srec.get("cache_path")
                    if cp:
                        try:
                            cache_to_source[Path(cp).name] = (sid, srec)
                        except Exception:
                            pass

                for f in sorted(cache_dir.glob("*.mp4")):
                    stat = f.stat()
                    sz_mb = round(stat.st_size / (1024 * 1024), 2)
                    src_match = cache_to_source.get(f.name)
                    src_id = src_match[0] if src_match else None
                    src_rec = src_match[1] if src_match else {}
                    active_jobs = src_rec.get("active_jobs", [])

                    footage_status = "active_job" if len(active_jobs) > 0 else "temporary_cached"
                    display_title = src_rec.get("video_title") or f.stem.replace("_", " ").title()

                    vault_items.append({
                        "id": f"cached_{f.stem}",
                        "source_id": src_id,
                        "title": f"[Temporary] {display_title}",
                        "filename": f.name,
                        "video_path": str(f.resolve()),
                        "relative_path": f"backend/storage/footage_cache/{f.name}",
                        "url": f"/storage/footage_cache/{f.name}",
                        "file_size": stat.st_size,
                        "file_size_mb": sz_mb,
                        "duration": float(src_rec.get("duration", 0.0)),
                        "duration_seconds": float(src_rec.get("duration", 0.0)),
                        "duration_formatted": f"Cache ({src_rec.get('duration', 0.0):.0f}s)" if src_rec.get("duration") else "Cache",
                        "duration_compliant": None,
                        "category": "source_footage",
                        "footage_type": "temporary",
                        "status": footage_status,
                        "active_jobs": active_jobs,
                        "license_type": src_rec.get("license_type"),
                        "creator": src_rec.get("creator"),
                        "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                        "resolution": src_rec.get("resolution", "1080x1920"),
                        "fps": 60,
                        "qc_score": 100,
                        "is_temporary": True,
                        "missing_file": False
                    })

        # Compute summary counts
        counts_by_cat = {}
        counts_by_stat = {}
        perm_count = 0
        temp_count = 0
        for v in vault_items:
            cat_name = v.get("category", "other")
            stat_name = v.get("status", "unknown")
            counts_by_cat[cat_name] = counts_by_cat.get(cat_name, 0) + 1
            counts_by_stat[stat_name] = counts_by_stat.get(stat_name, 0) + 1
            if v.get("footage_type") == "permanent":
                perm_count += 1
            elif v.get("footage_type") == "temporary":
                temp_count += 1

        # Provide distinct category counts for permanent vs temporary footage
        counts_by_cat["permanent_footage"] = perm_count
        counts_by_cat["temporary_cached_footage"] = temp_count

        # Apply Filters
        filtered = vault_items
        if category and category != "all":
            if category == "source_footage":
                filtered = [v for v in filtered if v.get("category") == "source_footage"]
            elif category == "permanent_footage":
                filtered = [v for v in filtered if v.get("footage_type") == "permanent"]
            elif category == "temporary_cached_footage":
                filtered = [v for v in filtered if v.get("footage_type") == "temporary"]
            else:
                filtered = [v for v in filtered if v.get("category") == category]

        if status and status != "all":
            filtered = [v for v in filtered if v.get("status") == status]

        if search and search.strip():
            q = search.strip().lower()
            filtered = [
                v for v in filtered
                if q in v.get("title", "").lower() or q in v.get("filename", "").lower() or q in v.get("id", "").lower()
            ]

        total_matching = len(filtered)

        # Pagination
        if limit > 0:
            offset = max(0, (page - 1) * limit)
            paginated = filtered[offset : offset + limit]
            total_pages = math.ceil(total_matching / limit) if total_matching > 0 else 1
        else:
            paginated = filtered
            total_pages = 1

        return {
            "videos": paginated,
            "total": total_matching,
            "total_disk_videos": len(seen_filenames),
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
            "counts_by_category": counts_by_cat,
            "counts_by_status": counts_by_stat
        }

    def list_exported_videos(self) -> List[Dict[str, Any]]:
        """Legacy helper returning full list of vault videos for backward compatibility."""
        return self.list_vault_videos(limit=0)["videos"]

    def get_exported_video(self, video_id: str) -> Optional[Dict[str, Any]]:
        vault_res = self.list_vault_videos(limit=0)
        for item in vault_res.get("videos", []):
            if item.get("video_id") == video_id or item.get("id") == video_id or item.get("filename") == video_id:
                return item
        return None

    def delete_exported_video(self, video_id: str) -> bool:
        items = self._read_registry()
        updated = []
        found = False

        for item in items:
            if item.get("video_id") == video_id or item.get("id") == video_id:
                found = True
                p = Path(item.get("video_path", ""))
                if p.exists():
                    try:
                        p.unlink()
                    except Exception:
                        pass
            else:
                updated.append(item)

        if found:
            self._write_registry(updated)
            return True
        return False

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.jobs.get(job_id)

    async def run_pipeline(
        self,
        script_data: Dict[str, Any],
        voice_id: Optional[str] = None,
        style: Optional[str] = None,
        include_music: bool = True,
        music_volume: float = 0.15,
        target_width: int = 1080,
        target_height: int = 1920,
        visual_mode: str = "background_footage",
        footage_category: Optional[str] = None,
        use_dynamic_captions: bool = True,
        caption_accent_color: str = "yellow",
        pacing_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Executes the complete generation pipeline with live stage updates."""
        job_id = f"job_{uuid4().hex[:10]}"
        script_id = script_data.get("id", "draft")
        niche = script_data.get("niche", "horror")
        title = script_data.get("title", "Untitled Short")
        resolved_pacing = pacing_profile or style or script_data.get("pacing_profile") or script_data.get("style", "storytelling")

        self.jobs[job_id] = {
            "job_id": job_id,
            "script_id": script_id,
            "title": title,
            "niche": niche,
            "status": "processing",
            "stage": "voiceover",
            "progress": 5,
            "message": "Synthesizing neural voiceover narration...",
            "visual_mode": visual_mode,
            "footage_category": footage_category,
            "pacing_profile": resolved_pacing,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            # === SPECIALIZED PATH: TECH EXPLAINER (PROGRAMMATIC VISUALS + DIRECT FFMPEG) ===
            if visual_mode == "tech_explainer" or ("sections" in script_data and len(script_data.get("sections", [])) > 0):
                # Strict Human Editorial Gate
                if not script_data.get("human_approved", False):
                    raise PermissionError("Human Editorial Gate Enforcement: Unapproved scripts cannot enter video production.")

                self.jobs[job_id].update({
                    "stage": "voiceover",
                    "progress": 20,
                    "message": "Synthesizing section-by-section tech narration with timing synchronization...",
                })

                sections = script_data.get("sections", [])
                audio_dir = self.storage_dir / "audio" / script_id
                audio_dir.mkdir(parents=True, exist_ok=True)
                scene_audios = []

                for s_idx, sec in enumerate(sections):
                    s_num = sec.get("section_number", s_idx + 1)
                    audio_file = audio_dir / f"scene_{s_num}.wav"
                    sec_text = sec.get("narration", "")
                    clip_res = await self.voiceover_engine.generate_speech_clip(
                        text=sec_text,
                        output_path=audio_file,
                        voice_id=voice_id or "brian",
                        style=resolved_pacing,
                    )
                    scene_audios.append({
                        "section_number": s_num,
                        "audio_path": clip_res.get("audio_path", str(audio_file)),
                        "duration": clip_res.get("duration", 5.0),
                        "word_timings": clip_res.get("word_timings", []),
                    })

                self.jobs[job_id].update({
                    "stage": "assembly",
                    "progress": 60,
                    "message": "Generating programmatic technical visual scenes and assembling via direct FFmpeg NVENC...",
                })

                ffmpeg_assembly = get_ffmpeg_assembly_engine()
                explainer_meta = await ffmpeg_assembly.assemble_tech_explainer(
                    script_dict=script_data,
                    scene_audios=scene_audios,
                    output_filename=None,
                    target_width=target_width,
                    target_height=target_height,
                    include_music=include_music,
                    music_volume=music_volume,
                    caption_accent_color=caption_accent_color,
                )

                # Persist in Video Registry
                video_record = {
                    "id": explainer_meta["video_id"],
                    "video_id": explainer_meta["video_id"],
                    "script_id": script_id,
                    "title": title,
                    "niche": script_data.get("category", "hardware_infra"),
                    "series": script_data.get("series", "UNDER THE HOOD"),
                    "duration": explainer_meta["duration_sec"],
                    "duration_seconds": explainer_meta["duration_sec"],
                    "file_size": int(explainer_meta["file_size_mb"] * 1024 * 1024),
                    "file_size_bytes": int(explainer_meta["file_size_mb"] * 1024 * 1024),
                    "resolution": f"{target_width}x{target_height}",
                    "width": target_width,
                    "height": target_height,
                    "video_path": explainer_meta["video_path"],
                    "file_path": explainer_meta["video_path"],
                    "filename": Path(explainer_meta["video_path"]).name,
                    "url": f"/storage/videos/{Path(explainer_meta['video_path']).name}",
                    "video_url": f"/storage/videos/{Path(explainer_meta['video_path']).name}",
                    "voice": voice_id or "brian",
                    "visual_mode": "tech_explainer",
                    "qc": {
                        "passed": explainer_meta["qc_score"] >= 80,
                        "score": explainer_meta["qc_score"],
                        "checks": explainer_meta["qc_details"].get("checks", {}),
                    },
                    "metadata": {
                        "visual_mode": "tech_explainer",
                        "hardware_accelerated": explainer_meta["hardware_accelerated"],
                        "encoder_used": explainer_meta["encoder_used"],
                        "render_time_sec": explainer_meta["render_time_sec"],
                        "words_captioned": explainer_meta["total_words_captioned"],
                        "sections_count": len(sections),
                    },
                    "created_at": explainer_meta["assembled_at"],
                }

                registry = self._read_registry()
                registry.insert(0, video_record)
                self._write_registry(registry)

                self.jobs[job_id].update({
                    "status": "completed",
                    "stage": "done",
                    "progress": 100,
                    "message": f"Tech Explainer video exported successfully ({explainer_meta['duration_sec']}s, QC {explainer_meta['qc_score']}/100)!",
                    "result": video_record,
                })
                return video_record

            # === LEGACY PATH: BACKGROUND FOOTAGE / AI VISUALS ===
            # STAGE 1: Voiceover Synthesis (0% -> 35%)
            logger.info(f"[{job_id}] Starting Stage 1: Voiceover Synthesis (Profile: {resolved_pacing})")
            self.jobs[job_id].update({
                "stage": "voiceover",
                "progress": 15,
                "message": f"Generating natural AI voiceover ({resolved_pacing} pacing)...",
            })

            voiceover_result = await self.voiceover_engine.generate_script_voiceover(
                script_data=script_data,
                voice_id=voice_id,
                style=style,
                pacing_profile=resolved_pacing,
            )

            self.jobs[job_id].update({
                "progress": 35,
                "message": f"Voiceover synthesized ({voiceover_result['total_duration']}s total).",
            })

            # STAGE 2: Visual Asset Preparation / Footage Matching (35% -> 70%)
            visuals_result = []
            has_footage = False

            if visual_mode in ["background_footage", "auto", "hybrid", "remote_footage"]:
                cat, clips = self.footage_engine.find_best_footage_category(niche, footage_category)
                has_footage = cat is not None and len(clips) > 0
                if not has_footage:
                    # Check if an authorized remote footage source is available
                    from generators.remote_footage import get_remote_footage_manager
                    remote_mgr = get_remote_footage_manager()
                    target_cat = footage_category or self.footage_engine.get_category_for_niche(niche)
                    auth_remote = remote_mgr.list_sources(category=target_cat, status="AUTHORIZED")
                    has_footage = len(auth_remote) > 0
                    if has_footage:
                        cat = target_cat

            need_scene_visuals = (
                visual_mode == "ai_visuals"
                or visual_mode == "hybrid"
                or (not has_footage)
            )

            if need_scene_visuals:
                if not has_footage and visual_mode in ["background_footage", "auto"]:
                    logger.info(f"[{job_id}] No footage available, generating scene visuals as graceful fallback.")
                    self.jobs[job_id].update({
                        "stage": "visuals",
                        "progress": 45,
                        "message": "No local footage found, generating AI visual assets as fallback...",
                    })
                else:
                    self.jobs[job_id].update({
                        "stage": "visuals",
                        "progress": 45,
                        "message": "Generating vertical 9:16 scene visual assets...",
                    })

                visuals_result = await self.visuals_engine.generate_script_visuals(
                    script_data=script_data,
                    width=target_width,
                    height=target_height,
                )

                self.jobs[job_id].update({
                    "progress": 70,
                    "message": f"Generated {len(visuals_result)} visual assets.",
                })
            else:
                self.jobs[job_id].update({
                    "stage": "footage",
                    "progress": 70,
                    "message": f"Selected background footage from '{cat}'...",
                })

            # STAGE 3: Video Assembly & Audio Mixing (70% -> 92%)
            logger.info(f"[{job_id}] Starting Stage 3: Video Assembly ({visual_mode})")
            self.jobs[job_id].update({
                "stage": "assembly",
                "progress": 75,
                "message": "Composing vertical video, burning captions, and mixing audio...",
            })

            video_meta = await self.assembly_engine.assemble_video(
                script_id=script_id,
                niche=niche,
                title=title,
                scene_visuals=visuals_result,
                scene_audios=voiceover_result["scenes"],
                include_music=include_music,
                music_volume=music_volume,
                target_width=target_width,
                target_height=target_height,
                visual_mode=visual_mode,
                footage_category=footage_category,
                use_dynamic_captions=use_dynamic_captions,
                caption_accent_color=caption_accent_color,
                pacing_profile=resolved_pacing,
            )

            # STAGE 4: Automated Quality Control Gate (92% -> 98%)
            logger.info(f"[{job_id}] Starting Stage 4: Quality Control Inspection")
            self.jobs[job_id].update({
                "stage": "qc",
                "progress": 92,
                "message": "Validating audio/video streams, captions, frames, and file integrity...",
            })

            qc_report = self.qc_engine.inspect_video(
                video_path=Path(video_meta["video_path"]),
                script_data=script_data,
                scene_visuals=visuals_result if len(visuals_result) > 0 else None,
                scene_audios=voiceover_result["scenes"],
                expected_width=target_width,
                expected_height=target_height,
            )

            if not qc_report["passed"]:
                qc_err = f"Quality Control Rejected Video: {qc_report['summary']} ({', '.join(qc_report['errors'])})"
                logger.error(f"[{job_id}] {qc_err}")
                raise ValueError(qc_err)

            # STAGE 5: Completion & Registry Persistence (100%)
            video_record = {
                "id": video_meta["video_id"],
                "video_id": video_meta["video_id"],
                "script_id": script_id,
                "title": title,
                "niche": niche,
                "duration": video_meta["duration"],
                "duration_seconds": video_meta["duration"],
                "file_size": video_meta["file_size"],
                "file_size_bytes": video_meta["file_size"],
                "resolution": video_meta["resolution"],
                "width": target_width,
                "height": target_height,
                "video_path": video_meta["video_path"],
                "file_path": video_meta["video_path"],
                "filename": video_meta["filename"],
                "url": f"/storage/videos/{video_meta['filename']}",
                "video_url": f"/storage/videos/{video_meta['filename']}",
                "voice": voiceover_result.get("voice"),
                "voice_name": voiceover_result.get("voice_name"),
                "visual_mode": video_meta.get("visual_mode", visual_mode),
                "captions_mode": video_meta.get("captions_mode", "dynamic_word_level"),
                "pacing_profile": resolved_pacing,
                "footage_used": video_meta.get("footage_used", False),
                "footage_category": video_meta.get("footage_category"),
                "footage_source_file": video_meta.get("footage_source_file"),
                "remote_footage": video_meta.get("remote_footage"),
                "qc": {
                    "passed": True,
                    "score": qc_report["score"],
                    "checks": qc_report["checks"],
                },
                "metadata": {
                    "visual_mode": video_meta.get("visual_mode", visual_mode),
                    "captions_mode": video_meta.get("captions_mode", "dynamic_word_level"),
                    "pacing_profile": resolved_pacing,
                    "playback_speed": 1.0,
                    "segment_duration": video_meta.get("segment_duration"),
                    "words_count": video_meta.get("words_count", 0),
                    "accent_color": video_meta.get("accent_color", "yellow"),
                    "footage_used": video_meta.get("footage_used", False),
                    "footage_category": video_meta.get("footage_category"),
                    "remote_footage": video_meta.get("remote_footage"),
                    "visual_provider": "remote_footage" if video_meta.get("remote_footage") else ("background_footage" if video_meta.get("footage_used") else (visuals_result[0].get("provider") if visuals_result else "local_pillow")),
                    "voice_provider": voiceover_result.get("provider", "edge_tts"),
                    "scenes_count": len(voiceover_result.get("scenes", [])),
                },
                "created_at": video_meta["created_at"],
            }

            # Update registry
            registry = self._read_registry()
            registry.insert(0, video_record)
            self._write_registry(registry)

            self.jobs[job_id].update({
                "status": "completed",
                "stage": "done",
                "progress": 100,
                "message": f"Vertical {target_width}x{target_height} video exported successfully!",
                "result": video_record,
            })

            return video_record

        except Exception as exc:
            logger.exception(f"[{job_id}] Video generation failed: {exc}")
            self.jobs[job_id].update({
                "status": "failed",
                "stage": "error",
                "error": str(exc),
                "message": f"Generation failed: {str(exc)}",
            })
            raise


# Global pipeline instance
_GLOBAL_PIPELINE: Optional[VideoPipeline] = None


def get_video_pipeline() -> VideoPipeline:
    global _GLOBAL_PIPELINE
    if _GLOBAL_PIPELINE is None:
        _GLOBAL_PIPELINE = VideoPipeline()
    return _GLOBAL_PIPELINE
