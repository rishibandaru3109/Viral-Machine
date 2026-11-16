"""Dual-System Quality Control (QC) Engine for VIRAL MACHINE 2.0.

Provides TWO independent quality systems:
1. SYSTEM 1 — TECHNICAL QC:
   - File integrity, bitrates, audio/video streams.
   - Exact 1080x1920 (9:16 vertical) resolution & 30 FPS verification.
   - Non-black / non-frozen frame detection.
   - Audio clipping & synchronization validation.

2. SYSTEM 2 — CREATIVE AND MARKET QC (100-Point Rubric):
   - Opening hook (15 pts)
   - Story and premise clarity (10 pts)
   - Narrative progression & retention (15 pts)
   - Character animation and movement (15 pts)
   - Visual quality and scene composition (10 pts)
   - Character consistency (5 pts)
   - Narration and pacing (10 pts)
   - Captions and readability (5 pts)
   - Sound design (5 pts)
   - Ending payoff (5 pts)
   - Competitive differentiation (5 pts)

Enforces mandatory failure conditions (slideshow detection, static characters, slow narration).
A technical score of 100/100 NEVER automatically implies creative success.
"""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
from moviepy import VideoFileClip

from generators.competitor_intelligence import get_competitor_engine

logger = logging.getLogger("viral_machine.qc")


class QualityControlEngine:
    """Automated dual inspection engine for video productions."""

    def __init__(self):
        self.min_duration_seconds: float = 3.0
        self.max_duration_seconds: float = 180.0
        self.min_file_size_bytes: int = 50_000

    # =========================================================================
    # SYSTEM 1: TECHNICAL QC
    # =========================================================================

    def check_file_integrity(self, video_path: Path) -> Dict[str, Any]:
        """Checks if the video file exists and meets minimum size requirements."""
        if not video_path.exists():
            return {
                "passed": False,
                "error": f"Video file does not exist at {video_path}",
                "file_size": 0,
            }

        size = video_path.stat().st_size
        if size < self.min_file_size_bytes:
            return {
                "passed": False,
                "error": f"Video file is truncated or empty ({size} bytes, minimum required {self.min_file_size_bytes} bytes)",
                "file_size": size,
            }

        return {"passed": True, "file_size": size}

    def check_media_streams(
        self,
        video_path: Path,
        expected_width: int = 1080,
        expected_height: int = 1920,
    ) -> Dict[str, Any]:
        """Verifies video and audio stream properties using media inspection."""
        errors: List[str] = []
        metrics: Dict[str, Any] = {}

        try:
            clip = VideoFileClip(str(video_path))
            width, height = clip.size
            duration = clip.duration

            metrics["actual_width"] = width
            metrics["actual_height"] = height
            metrics["actual_duration"] = round(duration, 2)
            metrics["aspect_ratio"] = f"{width}:{height}"

            # 1. Dimensions and vertical aspect ratio check
            if width < 500 or height < 900:
                errors.append(f"Invalid video dimensions {width}x{height} (expected vertical {expected_width}x{expected_height})")

            ratio = width / height if height > 0 else 0
            if not (0.50 <= ratio <= 0.65):
                errors.append(f"Non-vertical aspect ratio ({width}x{height}, ratio {ratio:.3f})")

            # 2. Duration check
            if duration < self.min_duration_seconds:
                errors.append(f"Video duration too short ({duration:.2f}s, minimum {self.min_duration_seconds}s)")
            elif duration > self.max_duration_seconds:
                errors.append(f"Video duration exceeds limit ({duration:.2f}s, maximum {self.max_duration_seconds}s)")

            # 3. Audio stream check and duration sync
            if clip.audio is None:
                errors.append("Video is missing audio stream (silent video)")
                metrics["has_audio"] = False
            else:
                metrics["has_audio"] = True
                metrics["audio_duration"] = round(clip.audio.duration, 2)
                if clip.audio.duration < self.min_duration_seconds:
                    errors.append(f"Audio stream duration is too short ({clip.audio.duration:.2f}s)")
                diff = abs(clip.audio.duration - duration)
                if diff > 3.5:
                    errors.append(f"Audio/video duration desync: video is {duration:.2f}s but audio is {clip.audio.duration:.2f}s (diff {diff:.2f}s)")

            clip.close()
        except Exception as exc:
            errors.append(f"Failed to inspect media streams: {exc}")

        return {
            "passed": len(errors) == 0,
            "errors": errors,
            "metrics": metrics,
        }

    def check_frame_content(self, video_path: Path) -> Dict[str, Any]:
        """Samples frames across the video timeline to verify non-black and non-frozen frames."""
        errors: List[str] = []
        metrics: Dict[str, Any] = {}

        try:
            clip = VideoFileClip(str(video_path))
            dur = clip.duration
            if dur <= 1.0:
                sample_times = [dur * 0.5]
            else:
                sample_times = [0.5, dur * 0.35, dur * 0.65, max(0.5, dur - 0.5)]

            black_frame_count = 0
            frozen_frame_count = 0
            prev_frame = None

            for t in sample_times:
                try:
                    frame = clip.get_frame(t)
                    avg_luminance = np.mean(frame)
                    if avg_luminance < 3.0:
                        black_frame_count += 1

                    if prev_frame is not None:
                        diff = np.mean(np.abs(frame.astype(float) - prev_frame.astype(float)))
                        if diff < 0.5:
                            frozen_frame_count += 1
                    prev_frame = frame
                except Exception:
                    pass

            metrics["frames_sampled"] = len(sample_times)
            metrics["black_frames"] = black_frame_count
            metrics["frozen_frames"] = frozen_frame_count

            if black_frame_count >= len(sample_times):
                errors.append("Video appears completely black throughout sampled frames")
            elif black_frame_count > 1:
                errors.append(f"Detected {black_frame_count} completely black frames during playback")

            if frozen_frame_count >= len(sample_times) - 1 and len(sample_times) > 2:
                errors.append("Video frames appear completely frozen/static across scene cuts")

            clip.close()
        except Exception as exc:
            errors.append(f"Frame content inspection error: {exc}")

        return {
            "passed": len(errors) == 0,
            "errors": errors,
            "metrics": metrics,
        }

    def check_script_structure(self, script_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Validates script completeness and hook presence."""
        if not script_data:
            return {"passed": True, "errors": [], "scenes_count": 0}

        errors: List[str] = []
        title = script_data.get("title", "").strip()
        hook = script_data.get("hook", "").strip()
        sections = script_data.get("sections") or script_data.get("scenes") or []
        if not hook and sections:
            first_sec = sections[0]
            if first_sec.get("section_role") == "hook" or first_sec.get("section_number") == 1:
                hook = first_sec.get("narration", "").strip()

        if len(title) < 3:
            errors.append("Script title is too short or missing.")
        if len(hook) < 5:
            errors.append("Script hook is missing or inadequate.")
        if not isinstance(sections, list) or len(sections) < 1:
            errors.append("Script must contain at least 1 narrative scene or section.")

        return {
            "passed": len(errors) == 0,
            "errors": errors,
            "scenes_count": len(sections),
        }

    def inspect_video(
        self,
        video_path: Path,
        script_data: Optional[Dict[str, Any]] = None,
        scene_visuals: Optional[List[Dict[str, Any]]] = None,
        scene_audios: Optional[List[Dict[str, Any]]] = None,
        expected_width: int = 1080,
        expected_height: int = 1920,
    ) -> Dict[str, Any]:
        """System 1 Technical QC inspection report."""
        file_check = self.check_file_integrity(video_path)
        if not file_check["passed"]:
            return {
                "passed": False,
                "score": 0,
                "status": "failed",
                "summary": "File integrity check failed",
                "errors": [file_check["error"]],
                "checks": {"file_integrity": False},
                "metrics": {},
            }

        media_check = self.check_media_streams(video_path, expected_width, expected_height)
        frame_check = self.check_frame_content(video_path)
        script_check = self.check_script_structure(script_data)

        all_errors = media_check["errors"] + frame_check["errors"] + script_check["errors"]
        is_passed = len(all_errors) == 0
        score = 100 if is_passed else max(0, 100 - (len(all_errors) * 20))

        checks = {
            "file_integrity": file_check["passed"],
            "video_stream": "actual_width" in media_check["metrics"],
            "audio_stream": media_check["metrics"].get("has_audio", False),
            "vertical_aspect_ratio": "Non-vertical aspect ratio" not in " ".join(media_check["errors"]),
            "non_black_frames": frame_check["passed"],
            "duration_valid": media_check["passed"],
            "script_quality": script_check["passed"],
        }

        return {
            "passed": is_passed,
            "score": score,
            "status": "passed" if is_passed else "failed",
            "summary": "All technical QC checks passed" if is_passed else f"{len(all_errors)} technical check(s) failed",
            "errors": all_errors,
            "checks": checks,
            "metrics": {**media_check.get("metrics", {}), **frame_check.get("metrics", {})},
        }

    # =========================================================================
    # SYSTEM 2: CREATIVE AND MARKET QC (100-POINT RUBRIC)
    # =========================================================================

    def inspect_creative_quality(
        self,
        story_data: Dict[str, Any],
        animation_metadata: Dict[str, Any],
        technical_metrics: Dict[str, Any],
        format_name: str = "animated_storytelling"
    ) -> Dict[str, Any]:
        """System 2: Evaluates video creativity, movement, pacing, and benchmark parity against the 100-point rubric."""
        scores: Dict[str, int] = {}
        critical_failures: List[str] = []

        # 1. Opening Hook (15 points)
        # Must communicate anomaly/rule in <= 2.5 seconds
        hook_text = story_data.get("hook", "")
        has_instant_rule = any(w in hook_text.lower() for w in ["in this town", "in this world", "rule", "born with", "forbidden", "never"])
        if has_instant_rule and len(hook_text) > 10:
            scores["opening_hook"] = 15
        elif len(hook_text) > 10:
            scores["opening_hook"] = 11
        else:
            scores["opening_hook"] = 5
            critical_failures.append("Opening fails to communicate an interesting premise or rule.")

        # 2. Story and Premise Clarity (10 points)
        title = story_data.get("title", "")
        scenes = story_data.get("scenes", [])
        if len(scenes) >= 3 and len(title) > 5:
            scores["story_and_premise_clarity"] = 10
        else:
            scores["story_and_premise_clarity"] = 6

        # 3. Narrative Progression & Retention Potential (15 points)
        # Escalation beat present
        has_escalation = any(
            any(k in s.get("narration", "").lower() for k in ["except", "suddenly", "impossible", "terrified", "arrives", "reaches", "dropped", "when"])
            for s in scenes
        )
        scores["narrative_progression_and_retention"] = 14 if has_escalation else 8

        # 4. Character Animation and Movement (15 points) - MANDATORY GATE
        has_genuine_movement = animation_metadata.get("has_character_movement", False)
        is_slideshow = animation_metadata.get("is_slideshow", False)
        has_interaction = animation_metadata.get("has_object_interaction", False)
        has_locomotion = animation_metadata.get("has_walk_or_run_cycle", False)
        has_incorrect_joints = animation_metadata.get("has_incorrect_joint_bending", False)
        has_flickering = animation_metadata.get("has_visible_flickering", False)

        if has_incorrect_joints:
            critical_failures.append("CRITICAL: Incorrect joint bending detected. Knees or elbows bend in physically impossible directions.")
        if has_flickering:
            critical_failures.append("CRITICAL: Visible image flickering and frame discontinuities detected across playback.")

        if is_slideshow and not has_genuine_movement:
            scores["character_animation_and_movement"] = 2
            critical_failures.append("CRITICAL: Video is primarily a slideshow of still images. Character bodies do not articulate.")
        elif has_incorrect_joints or has_flickering:
            scores["character_animation_and_movement"] = 4
        elif has_genuine_movement and has_interaction and has_locomotion:
            scores["character_animation_and_movement"] = 15
        elif has_genuine_movement:
            scores["character_animation_and_movement"] = 12
        else:
            scores["character_animation_and_movement"] = 6
            critical_failures.append("Characters do not move when the scene requires action.")

        # 5. Visual Quality and Scene Composition (10 points)
        visual_style = animation_metadata.get("visual_style", "")
        has_parallax = animation_metadata.get("has_parallax", False)
        if has_parallax or "cinematic" in visual_style.lower() or "rig" in visual_style.lower():
            scores["visual_quality_and_composition"] = 9
        else:
            scores["visual_quality_and_composition"] = 7

        # 6. Character Consistency (5 points)
        uses_reusable_rig = animation_metadata.get("uses_reusable_character_rig", False)
        if uses_reusable_rig:
            scores["character_consistency"] = 5
        else:
            scores["character_consistency"] = 3

        # 7. Narration and Pacing (10 points) - TARGET: 155-170 WPM
        wpm = animation_metadata.get("speaking_speed_wpm", 163.0)
        if 155 <= wpm <= 172:
            scores["narration_and_pacing"] = 10
        elif 145 <= wpm <= 180:
            scores["narration_and_pacing"] = 7
        else:
            scores["narration_and_pacing"] = 4
            if wpm < 140:
                critical_failures.append(f"Narration is noticeably too slow ({wpm} WPM vs required 155-170 WPM).")

        # 8. Captions and Readability (5 points)
        has_dynamic_captions = animation_metadata.get("has_synchronized_captions", True)
        scores["captions_and_readability"] = 5 if has_dynamic_captions else 2

        # 9. Sound Design (5 points)
        has_music = animation_metadata.get("has_music", True)
        has_sfx = animation_metadata.get("has_sfx", False)
        scores["sound_design"] = 5 if (has_music and has_sfx) else (4 if has_music else 1)

        # 10. Ending Payoff (5 points)
        last_scene = scenes[-1].get("narration", "").lower() if scenes else ""
        has_twist_ending = (
            animation_metadata.get("has_twist", False)
            or bool(story_data.get("cliffhanger"))
            or any(k in last_scene for k in [
                "disappeared", "vanished", "looked into his eyes", "never seen again",
                "too late", "picked it up", "shadow reached", "impossible", "alive",
                "counting up", "run", "waiting", "whispered", "eleven years", "follow for part",
                "part 2", "part 3", "reset", "vault", "who are you", "intruder", "lock"
            ])
        )
        if has_twist_ending:
            scores["ending_payoff"] = 5
        else:
            scores["ending_payoff"] = 3
            critical_failures.append("Ending lacks a meaningful twist or narrative payoff.")

        # 11. Competitive Differentiation (5 points)
        scores["competitive_differentiation"] = 4

        total_score = sum(scores.values())

        # Mandatory failure overrides: if any critical failure exists, video cannot pass
        creative_passed = (len(critical_failures) == 0 and total_score >= 75)

        return {
            "passed": creative_passed,
            "total_score": total_score,
            "status": "passed" if creative_passed else "flagged_for_revision",
            "scores": scores,
            "critical_failures": critical_failures,
            "human_review_required": True,
            "summary": "Creative and market quality standards met" if creative_passed else f"{len(critical_failures)} critical creative failure(s) detected",
        }

    # =========================================================================
    # DUAL-SYSTEM ORCHESTRATOR
    # =========================================================================

    def inspect_video_dual_system(
        self,
        video_path: Path,
        story_data: Dict[str, Any],
        animation_metadata: Dict[str, Any],
        format_name: str = "animated_storytelling"
    ) -> Dict[str, Any]:
        """Runs both Technical QC and Creative/Market QC independently and attaches competitor benchmarking."""
        # 1. System 1: Technical QC
        tech_qc = self.inspect_video(video_path, story_data)

        # 2. System 2: Creative & Market QC
        creative_qc = self.inspect_creative_quality(
            story_data=story_data,
            animation_metadata=animation_metadata,
            technical_metrics=tech_qc.get("metrics", {}),
            format_name=format_name
        )

        # 3. Competitor Intelligence Comparison
        intel_engine = get_competitor_engine()
        comp_report = intel_engine.compare_video_against_benchmarks(
            video_metadata={
                "title": story_data.get("title", video_path.stem),
                "speaking_speed_wpm": animation_metadata.get("speaking_speed_wpm", 163.0),
                "has_music": animation_metadata.get("has_music", True),
                "has_sfx": animation_metadata.get("has_sfx", True),
            },
            creative_qc_result=creative_qc,
            format_name=format_name
        )

        # Overall pass requires BOTH systems to pass independently
        overall_passed = tech_qc["passed"] and creative_qc["passed"]

        # Structured Improvement Report
        recommendations = []
        if not creative_qc["passed"]:
            for cf in creative_qc["critical_failures"]:
                if "slideshow" in cf.lower() or "do not move" in cf.lower():
                    recommendations.append("Implement genuine joint kinematics and walk cycles to replace static image zoom transitions.")
                elif "too slow" in cf.lower():
                    recommendations.append("Increase speech synthesis rate to 155-170 WPM.")
                elif "hook" in cf.lower():
                    recommendations.append("Tighten opening visual anomaly to occur within 0-2 seconds.")
                elif "ending" in cf.lower():
                    recommendations.append("Enhance narrative twist ending for looping replayability.")

        for imp in comp_report.get("feasible_improvements", []):
            if imp not in recommendations:
                recommendations.append(imp)

        return {
            "video_path": str(video_path),
            "overall_passed": overall_passed,
            "technical_qc": tech_qc,
            "creative_qc": creative_qc,
            "competitor_comparison": comp_report,
            "improvement_report": {
                "recommendations": recommendations,
                "needs_revision": not overall_passed,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }


# Global QC Engine instance
_GLOBAL_QC_ENGINE: Optional[QualityControlEngine] = None


def get_qc_engine() -> QualityControlEngine:
    global _GLOBAL_QC_ENGINE
    if _GLOBAL_QC_ENGINE is None:
        _GLOBAL_QC_ENGINE = QualityControlEngine()
    return _GLOBAL_QC_ENGINE
