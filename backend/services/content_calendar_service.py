"""Content Calendar and Release Strategy Engine for VIRAL MACHINE 2.0.

Provides dynamic publishing slot planning, format variety balance,
and channel release schedules without automatic unapproved uploads.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

STORAGE_DIR = Path(__file__).parent.parent / "storage"
CALENDAR_FILE = STORAGE_DIR / "content_calendar.json"

DEFAULT_POSTING_WINDOWS = [
    {"slot": "Morning Peak", "time_utc": "13:30", "target_audience": "Global / US Early"},
    {"slot": "Evening Drive", "time_utc": "18:00", "target_audience": "US Peak / Europe Night"},
    {"slot": "Late Prime", "time_utc": "22:30", "target_audience": "Asia Morning / US Night"}
]


class ContentCalendarService:
    """Manages publishing schedules, series pacing, and format rotation."""

    def __init__(self):
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        if not CALENDAR_FILE.exists():
            CALENDAR_FILE.write_text(json.dumps([], indent=2), encoding="utf-8")

    def list_calendar_entries(self) -> List[Dict[str, Any]]:
        """Returns all scheduled content calendar items."""
        if CALENDAR_FILE.exists():
            try:
                return json.loads(CALENDAR_FILE.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def _save_entries(self, entries: List[Dict[str, Any]]):
        CALENDAR_FILE.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")

    def schedule_draft_slot(
        self,
        draft_id: str,
        title: str,
        channel_id: str = "UCHhRxmRU8Dgkzn0NzY9bpVA",
        channel_name: str = "Hit-Verse (@hitverse001)",
        format_type: str = "cinematic_2d_animation",
        scheduled_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Schedules a video draft into an optimal upcoming publishing window."""
        entries = self.list_calendar_entries()
        now = datetime.now(timezone.utc)

        if not scheduled_date:
            # Default to tomorrow at the next available slot
            next_day = now + timedelta(days=1)
            scheduled_date = next_day.strftime("%Y-%m-%d")

        slot = DEFAULT_POSTING_WINDOWS[len(entries) % len(DEFAULT_POSTING_WINDOWS)]
        scheduled_iso = f"{scheduled_date}T{slot['time_utc']}:00Z"

        entry_id = f"cal_{int(now.timestamp())}_{len(entries)+1}"
        entry = {
            "id": entry_id,
            "draft_id": draft_id,
            "title": title,
            "channel_id": channel_id,
            "channel_name": channel_name,
            "format_type": format_type,
            "slot_name": slot["slot"],
            "target_audience": slot["target_audience"],
            "scheduled_time": scheduled_iso,
            "status": "scheduled",
            "approval_required": True,
            "created_at": now.isoformat()
        }
        entries.append(entry)
        self._save_entries(entries)
        return entry

    def generate_weekly_plan(
        self,
        trends: List[Dict[str, Any]],
        channel_id: str = "UCHhRxmRU8Dgkzn0NzY9bpVA"
    ) -> List[Dict[str, Any]]:
        """Generates a recommended 7-day content schedule balancing formats and trend opportunities."""
        plan = []
        now = datetime.now(timezone.utc)
        formats = ["cinematic_2d_animation", "minecraft_parkour", "remote_footage", "cinematic_2d_animation"]

        for day in range(7):
            target_date = now + timedelta(days=day + 1)
            date_str = target_date.strftime("%Y-%m-%d")
            fmt = formats[day % len(formats)]
            slot = DEFAULT_POSTING_WINDOWS[day % len(DEFAULT_POSTING_WINDOWS)]

            trend_topic = trends[day % len(trends)]["title"] if trends else f"Autonomous Tech Insight #{day+1}"

            plan.append({
                "day_number": day + 1,
                "date": date_str,
                "slot_name": slot["slot"],
                "target_time_utc": f"{date_str}T{slot['time_utc']}:00Z",
                "topic": trend_topic,
                "format": fmt,
                "target_channel": "Hit-Verse (@hitverse001)",
                "channel_id": channel_id,
                "duration_target": "50.0s",
                "recommended_hook_type": "Curiosity Question" if day % 2 == 0 else "High-Stakes Warning"
            })

        return plan


_calendar_service_instance: Optional[ContentCalendarService] = None


def get_content_calendar_service() -> ContentCalendarService:
    global _calendar_service_instance
    if _calendar_service_instance is None:
        _calendar_service_instance = ContentCalendarService()
    return _calendar_service_instance
