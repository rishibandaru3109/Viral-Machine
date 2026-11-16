"""Story-to-Animation Director & Audio Word Synchronization for Viral Machine 2D Engine.

Translates narrative scripts and Edge-TTS word-level timestamps into structured visual beats:
- Semantic keyword parsing (extracts characters, props, actions, locations).
- Synchronizes scene cut points to spoken sentence completion.
- Configures camera framing, zooms, and interactive prop states.
"""

import re
from typing import Any, Dict, List, Optional


class StoryDirector:
    """Orchestrates story script decomposition and audio-visual synchronization."""

    def __init__(self):
        pass

    def align_scenes_to_audio_words(
        self,
        raw_scenes: List[Dict[str, Any]],
        word_timings: List[Dict[str, Any]],
        fallback_total_duration: float = 50.0
    ) -> List[Dict[str, Any]]:
        """Synchronizes scene start and end times to Edge-TTS spoken word timestamps."""
        if not raw_scenes:
            return []

        if not word_timings:
            avg_dur = round(fallback_total_duration / len(raw_scenes), 2)
            cur = 0.0
            for s in raw_scenes:
                s["start_sec"] = cur
                s["duration"] = avg_dur
                cur = round(cur + avg_dur, 2)
                s["end_sec"] = cur
            return raw_scenes

        total_audio_end = word_timings[-1].get("end_sec", fallback_total_duration)
        cur_word_idx = 0
        cur_time = 0.0
        n_scenes = len(raw_scenes)

        for idx, scene in enumerate(raw_scenes):
            narration = scene.get("narration_text", "")
            words = [w for w in re.sub(r"[^\w\s]", "", narration).lower().split() if w]
            n_words = len(words)

            if idx == n_scenes - 1:
                # Final scene runs until audio completion + tail buffer
                s_start = cur_time
                s_end = round(total_audio_end + 0.5, 2)
                s_dur = round(max(2.0, s_end - s_start), 2)
            else:
                target_idx = min(len(word_timings) - 1, cur_word_idx + n_words)
                matched_end = word_timings[target_idx].get("end_sec", cur_time + 8.0)
                s_start = cur_time
                s_end = round(matched_end, 2)
                s_dur = round(max(2.0, s_end - s_start), 2)
                cur_word_idx = target_idx + 1

            scene["start_sec"] = s_start
            scene["end_sec"] = s_end
            scene["duration"] = s_dur
            cur_time = s_end

        return raw_scenes

    def create_mirror_anomaly_manifest(self, word_timings: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Creates the canonical 5-scene 'Observatory Mirror Anomaly' story manifest."""
        scenes = [
            {
                "scene_id": "scene_1_approach",
                "scene_name": "Scene 1: Approach to the Mountain Observatory",
                "scene_type": "door",
                "environment_id": "env_abandoned_observatory",
                "narration_text": (
                    "Deep inside the abandoned mountain observatory, investigator Noah Vance climbed the frostbitten steps "
                    "carrying the ancient brass key. Behind him, wind howled through shattered granite columns, warning him not to proceed."
                ),
                "actions": ["walk_approach"],
                "transition_in": "fade_from_black",
                "camera": { "start_zoom": 1.0, "end_zoom": 1.15, "pan_distance": 50.0, "shake": 0.04 },
                "characters": [
                    {
                        "character_id": "char_noah_vance",
                        "pos_x_start": 220,
                        "pos_x_end": 520,
                        "pos_y": 1480,
                        "scale": 1.75,
                        "pose": "walk",
                        "expression": "tense",
                        "facing_right": True,
                        "is_speaking": True,
                        "prop": "brass_key",
                        "gaze_target": (720, 1100)
                    }
                ]
            },
            {
                "scene_id": "scene_2_unlock",
                "scene_name": "Scene 2: Turning the Key & Opening the Heavy Door",
                "scene_type": "door",
                "environment_id": "env_abandoned_observatory",
                "narration_text": (
                    "Reaching the massive iron-banded door, Noah slid the tarnished key into the ancient lock. "
                    "With a resonant metallic groan that echoed through the mountain, the heavy barrier swung inward into total darkness."
                ),
                "actions": ["door_open"],
                "transition_in": "cut",
                "camera": { "start_zoom": 1.18, "end_zoom": 1.32, "pan_distance": -30.0, "shake": 0.08 },
                "characters": [
                    {
                        "character_id": "char_noah_vance",
                        "pos_x_start": 520,
                        "pos_x_end": 540,
                        "pos_y": 1480,
                        "scale": 1.82,
                        "pose": "reach",
                        "expression": "determined",
                        "facing_right": True,
                        "is_speaking": False,
                        "prop": "brass_key",
                        "gaze_target": (680, 1200)
                    }
                ]
            },
            {
                "scene_id": "scene_3_warning",
                "scene_name": "Scene 3: Dr. Elena Cross's Warning",
                "scene_type": "general",
                "environment_id": "env_abandoned_observatory",
                "narration_text": (
                    "Dr. Elena Cross raised her quantum scanner, her voice trembling as alarm lights flared crimson. "
                    "Stop, Noah. The energy readings are off the charts. Whatever was trapped inside is waking up."
                ),
                "actions": ["partner_warning"],
                "transition_in": "cut",
                "camera": { "start_zoom": 1.20, "end_zoom": 1.35, "pan_distance": 40.0, "shake": 0.06 },
                "characters": [
                    {
                        "character_id": "char_elena_cross",
                        "pos_x_start": 360,
                        "pos_x_end": 380,
                        "pos_y": 1480,
                        "scale": 1.76,
                        "pose": "warning",
                        "expression": "shocked",
                        "facing_right": True,
                        "is_speaking": True,
                        "prop": "scanner",
                        "gaze_target": (700, 1200)
                    },
                    {
                        "character_id": "char_noah_vance",
                        "pos_x_start": 700,
                        "pos_x_end": 680,
                        "pos_y": 1480,
                        "scale": 1.75,
                        "pose": "idle",
                        "expression": "tense",
                        "facing_right": False,
                        "is_speaking": False,
                        "prop": None,
                        "gaze_target": (360, 1200)
                    }
                ]
            },
            {
                "scene_id": "scene_4_chamber",
                "scene_name": "Scene 4: The Chamber & Towering Obsidian Mirror",
                "scene_type": "mirror",
                "environment_id": "env_abandoned_observatory",
                "narration_text": (
                    "Ignoring the warning, Noah stepped into the circular chamber where a towering obsidian mirror stood untouched for a century. "
                    "The pitch-black glass hummed with violet static, swallowing their flashlight beams whole."
                ),
                "actions": ["inspect_mirror"],
                "transition_in": "cut",
                "camera": { "start_zoom": 1.15, "end_zoom": 1.30, "pan_distance": -45.0, "shake": 0.05 },
                "characters": [
                    {
                        "character_id": "char_noah_vance",
                        "pos_x_start": 280,
                        "pos_x_end": 440,
                        "pos_y": 1480,
                        "scale": 1.80,
                        "pose": "walk",
                        "expression": "determined",
                        "facing_right": True,
                        "is_speaking": False,
                        "prop": None,
                        "gaze_target": (540, 950)
                    }
                ]
            },
            {
                "scene_id": "scene_5_reveal",
                "scene_name": "Scene 5: The Mirror Presence Emerges",
                "scene_type": "mirror",
                "environment_id": "env_abandoned_observatory",
                "narration_text": (
                    "Suddenly, the smooth glass surface began to ripple like liquid oil. "
                    "From within the dark reflection, a terrifying silhouette stretched its arm directly through the solid mirror, "
                    "reaching straight for Noah's throat."
                ),
                "actions": ["mirror_reach"],
                "transition_in": "cut",
                "transition_out": "fade_to_black",
                "camera": { "start_zoom": 1.30, "end_zoom": 1.55, "pan_distance": 25.0, "shake": 0.22 },
                "characters": [
                    {
                        "character_id": "char_mirror_presence",
                        "pos_x_start": 580,
                        "pos_x_end": 640,
                        "pos_y": 1480,
                        "scale": 1.95,
                        "pose": "emerge",
                        "expression": "determined",
                        "facing_right": False,
                        "is_speaking": False,
                        "prop": None,
                        "gaze_target": (320, 1200)
                    },
                    {
                        "character_id": "char_noah_vance",
                        "pos_x_start": 340,
                        "pos_x_end": 300,
                        "pos_y": 1480,
                        "scale": 1.82,
                        "pose": "recoil",
                        "expression": "shocked",
                        "facing_right": True,
                        "is_speaking": False,
                        "prop": None,
                        "gaze_target": (600, 1100)
                    }
                ]
            }
        ]

        aligned_scenes = self.align_scenes_to_audio_words(scenes, word_timings or [], fallback_total_duration=50.0)
        total_dur = sum(s["duration"] for s in aligned_scenes)

        return {
            "id": "sb_observatory_mirror_anomaly",
            "title": "The Observatory Mirror Anomaly",
            "script": " ".join(s["narration_text"] for s in aligned_scenes),
            "total_duration": round(total_dur, 2),
            "scenes": aligned_scenes
        }
