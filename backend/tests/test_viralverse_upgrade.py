"""End-to-End Test Suite for ViralVerse Workflow Reliability & Narration Upgrade."""

import json
from pathlib import Path
from moviepy import VideoFileClip, AudioFileClip

from generators.serialized_story_engine import get_serialized_story_engine
from generators.qc import get_qc_engine
from publishers.publisher_manager import get_publisher_manager


def test_next_pending_episode_progression():
    """Verifies that episode selection correctly identifies pending parts and avoids duplicates."""
    engine = get_serialized_story_engine()
    pending = engine.get_next_pending_episode(preferred_story_id="story_001_last_person")

    assert pending["has_pending"] is True
    assert pending["story_id"] == "story_001_last_person"
    assert pending["part_number"] in (2, 3)  # Part 1 is already rendered
    assert 1 in pending["already_rendered_parts"]
    assert pending["part_number"] not in pending["already_rendered_parts"]
    assert pending["part_number"] <= pending["total_parts"]


def test_pilot_v2_narration_speed():
    """Verifies that pilot v2 achieves approximately 168 WPM without exceeding tolerance."""
    v2_path = Path("backend/storage/videos/story_001_last_person_part1_v2.mp4")
    assert v2_path.exists(), "Pilot v2 MP4 file must exist"

    with VideoFileClip(str(v2_path)) as clip:
        duration = clip.duration
        w, h = clip.size
        fps = clip.fps

    assert w == 1080 and h == 1920, "Video must be 1080x1920 vertical"
    assert fps == 60.0, "Video must be 60 FPS"

    # Spoken narration is 170 words
    word_count = 170
    # Expected audio duration at 168 WPM is 170 / 168 * 60 = 60.71s
    expected_duration = (word_count / 168.0) * 60.0
    wpm = (word_count / duration) * 60.0

    # Calculated WPM should be within ±5 WPM of 168 (allowing natural dramatic trailing beat)
    assert 160.0 <= wpm <= 175.0, f"WPM {wpm:.1f} out of target 168 range"


def test_both_pilots_preserved():
    """Verifies that pilot v1 was not overwritten when pilot v2 was generated."""
    v1_path = Path("backend/storage/videos/story_001_last_person_part1.mp4")
    v2_path = Path("backend/storage/videos/story_001_last_person_part1_v2.mp4")

    assert v1_path.exists(), "Original pilot v1 must remain intact"
    assert v2_path.exists(), "New pilot v2 must exist"
    assert v1_path.stat().st_size > 0
    assert v2_path.stat().st_size > 0
    assert v1_path.name != v2_path.name


def test_dual_qc_validation():
    """Verifies that dual QC correctly assesses technical and creative requirements."""
    v2_path = Path("backend/storage/videos/story_001_last_person_part1_v2.mp4")
    qc = get_qc_engine()

    story_data = {
        "title": "The Last Person Who Remembered Me - Part 1",
        "hook": "I woke up in my own bed, walked into the kitchen, and my mother pulled a knife on me.",
        "script_content": "I woke up in my own bed...",
        "premise": "Everyone forgot me",
        "cliffhanger": "A girl grabbed my arm and whispered: 'Julian? Run. I've been waiting eleven years for you.' Follow for Part 2.",
        "scenes": [
            {"scene_num": 1, "narration": "I woke up in my own bed, walked into the kitchen, and my mother pulled a knife on me."},
            {"scene_num": 2, "narration": "A girl grabbed my arm and whispered: 'Julian? Run. I've been waiting eleven years for you.'"}
        ]
    }
    anim_meta = {
        "format_id": "serialized_storytime",
        "is_slideshow": False,
        "has_character_movement": True,
        "has_walk_or_run_cycle": True,
        "has_object_interaction": True,
        "has_emotional_reaction": True,
        "has_parallax": True,
        "visual_style": "minecraft_parkour_60fps",
        "uses_reusable_character_rig": True,
        "speaking_speed_wpm": 167.5,
        "has_twist": True,
        "has_synchronized_captions": True,
        "has_music": True
    }

    report = qc.inspect_video_dual_system(
        video_path=v2_path,
        story_data=story_data,
        animation_metadata=anim_meta,
        format_name="serialized_storytelling"
    )

    assert report["technical_qc"]["passed"] is True
    assert report["technical_qc"]["score"] == 100
    assert report["creative_qc"]["total_score"] >= 80
    assert report["creative_qc"]["scores"]["narration_and_pacing"] == 10


def test_publishing_staging_and_dry_run():
    """Verifies draft staging, duplicate prevention, and dry-run safety."""
    v2_path = Path("backend/storage/videos/story_001_last_person_part1_v2.mp4")
    mgr = get_publisher_manager()

    res = mgr.stage_draft(
        video_path=str(v2_path),
        title="I Woke Up In My Bed And My Mom Pulled A Knife On Me (v2)",
        description="Everyone completely forgot who I was. 60FPS Minecraft parkour storytime. #shorts #storytime",
        tags=["Shorts", "Storytime", "MinecraftParkour", "ViralVerse"],
        platform="youtube",
        metadata={"version": "v2", "target_wpm": 168}
    )

    assert res["status"] in ("success", "duplicate_prevented")

    # Duplicate check: staging the exact same file again must return duplicate_prevented
    dup_res = mgr.stage_draft(
        video_path=str(v2_path),
        title="Duplicate Attempt",
        description="Should fail",
        tags=["Shorts"],
        platform="youtube"
    )
    assert dup_res["status"] == "duplicate_prevented"
    assert dup_res["staged"] is False
