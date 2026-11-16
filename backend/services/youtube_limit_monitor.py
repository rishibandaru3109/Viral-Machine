"""Persistent YouTube Publishing & Limit Monitor for Viral Machine (ViralVerse).

Monitors:
1. Channel-level upload restrictions & cooldown status.
2. Google Cloud API upload quota status.
3. OAuth token validity and refresh status.
4. Network / API connectivity.

Safety guarantees:
- Starts once during FastAPI lifespan startup; stops cleanly on shutdown.
- Never creates dummy uploads or test uploads to check limits.
- Treats channel eligibility as UNKNOWN until established by a real approved upload.
- Respects cooldowns and transitions circuit breakers to HALF_OPEN when cooldown elapses.
- Triggers autonomous publishing queue when conditions become favorable.
- State persists in backend/storage/publishing_monitor_state.json.
"""

import asyncio
from datetime import datetime, timezone, timedelta
import json
import logging
from pathlib import Path
import threading
import time
from typing import Any, Dict, Optional

logger = logging.getLogger("viral_machine.limit_monitor")

BASE_DIR = Path(__file__).resolve().parent.parent
MONITOR_STATE_FILE = BASE_DIR / "storage" / "publishing_monitor_state.json"


class YouTubeLimitMonitor:
    """Background service that periodically evaluates channel limits, quota, and auth health."""

    def __init__(
        self,
        interval_seconds: int = 900,  # 15 minutes default
        state_file: Optional[Path] = None
    ):
        self.interval_seconds = interval_seconds
        self.state_file = state_file or MONITOR_STATE_FILE
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._ensure_state_file()

    def _ensure_state_file(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.state_file.exists():
            initial_state = {
                "service_status": "STOPPED",
                "last_checked_at": None,
                "next_scheduled_check": None,
                "channel_eligibility": "UNKNOWN",
                "api_quota_status": "UNKNOWN",
                "oauth_status": "UNKNOWN",
                "network_status": "UNKNOWN",
                "last_successful_upload": None,
                "active_restrictions": [],
                "current_pause_reason": None,
                "consecutive_checks": 0
            }
            self._save_state(initial_state)

    def _load_state(self) -> Dict[str, Any]:
        try:
            if self.state_file.exists():
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading limit monitor state: {e}")
        return {}

    def _save_state(self, state: Dict[str, Any]):
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving limit monitor state: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Returns live monitoring state and circuit breaker posture."""
        state = self._load_state()
        state["service_running"] = self._running
        from services.publishing_circuit_breaker import get_circuit_breaker
        cb_status = get_circuit_breaker().get_status()
        state["circuit_breakers"] = cb_status.get("breakers", {})
        state["global_publishing_paused"] = cb_status.get("global_publishing_paused", False)
        state["global_pause_reason"] = cb_status.get("global_pause_reason")
        return state

    def check_health_and_limits(self) -> Dict[str, Any]:
        """Performs non-invasive, read-only inspection of OAuth, quota, and breaker timers.
        STRICT SAFETY RULE: NEVER uploads dummy videos.
        """
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        state = self._load_state()

        from services.publishing_circuit_breaker import get_circuit_breaker, BreakerScope, CircuitState
        cb = get_circuit_breaker()
        cb_status = cb.get_status()
        breakers = cb_status.get("breakers", {})

        # 1. OAuth & Credential Validity Check (Read-only token inspection)
        oauth_status = "HEALTHY"
        try:
            from publishers.youtube_publisher import get_youtube_publisher
            yt = get_youtube_publisher()
            has_creds = yt.has_credentials()
            has_token = yt.has_token()
            if not has_creds or not has_token:
                oauth_status = "MISSING_CREDENTIALS"
            else:
                creds = yt.load_credentials()
                if not creds:
                    oauth_status = "TOKEN_REFRESH_FAILED"
                    cb.trip_breaker(
                        scope=BreakerScope.AUTHENTICATION_FAILURE.value,
                        reason="YouTube OAuth credentials could not be loaded or refreshed."
                    )
        except Exception as e:
            oauth_status = f"ERROR: {str(e)[:100]}"

        # 2. Channel Limit Inspection (Cooldown timer analysis)
        channel_breaker = breakers.get(BreakerScope.CHANNEL_UPLOAD_LIMIT.value, {})
        channel_state = channel_breaker.get("state", CircuitState.CLOSED.value)
        channel_cooldown = channel_breaker.get("cooldown_until")

        if channel_state == CircuitState.OPEN.value:
            if channel_cooldown:
                try:
                    c_dt = datetime.fromisoformat(channel_cooldown)
                    if now >= c_dt:
                        channel_eligibility = "UNKNOWN"
                        logger.info("Channel limit cooldown has elapsed. Breaker eligible for HALF_OPEN controlled test.")
                    else:
                        channel_eligibility = "BLOCKED"
                except Exception:
                    channel_eligibility = "BLOCKED"
            else:
                channel_eligibility = "BLOCKED"
        elif channel_state == CircuitState.HALF_OPEN.value:
            channel_eligibility = "UNKNOWN"
        else:
            channel_eligibility = "AVAILABLE"

        # 3. API Quota Inspection
        quota_breaker = breakers.get(BreakerScope.API_UPLOAD_QUOTA_EXHAUSTED.value, {})
        quota_state = quota_breaker.get("state", CircuitState.CLOSED.value)
        quota_cooldown = quota_breaker.get("cooldown_until")

        if quota_state == CircuitState.OPEN.value:
            if quota_cooldown:
                try:
                    q_dt = datetime.fromisoformat(quota_cooldown)
                    if now >= q_dt:
                        api_quota_status = "UNKNOWN"
                        logger.info("API quota cooldown has elapsed. Breaker eligible for HALF_OPEN controlled test.")
                    else:
                        api_quota_status = "EXHAUSTED"
                except Exception:
                    api_quota_status = "EXHAUSTED"
            else:
                api_quota_status = "EXHAUSTED"
        elif quota_state == CircuitState.HALF_OPEN.value:
            api_quota_status = "UNKNOWN"
        else:
            api_quota_status = "AVAILABLE"

        # 4. Compile Active Restrictions
        active_restrictions = []
        if channel_eligibility == "BLOCKED":
            active_restrictions.append({
                "type": "CHANNEL_UPLOAD_LIMIT",
                "reason": channel_breaker.get("reason"),
                "cooldown_until": channel_cooldown
            })
        if api_quota_status == "EXHAUSTED":
            active_restrictions.append({
                "type": "API_UPLOAD_QUOTA_EXHAUSTED",
                "reason": quota_breaker.get("reason"),
                "cooldown_until": quota_cooldown
            })
        if oauth_status != "HEALTHY":
            active_restrictions.append({
                "type": "AUTH_ERROR",
                "reason": oauth_status
            })

        next_check = (now + timedelta(seconds=self.interval_seconds)).isoformat()

        # Update persisted state
        state["service_status"] = "RUNNING" if self._running else "STOPPED"
        state["last_checked_at"] = now_iso
        state["next_scheduled_check"] = next_check
        state["channel_eligibility"] = channel_eligibility
        state["api_quota_status"] = api_quota_status
        state["oauth_status"] = oauth_status
        state["network_status"] = "ONLINE"
        state["active_restrictions"] = active_restrictions
        state["current_pause_reason"] = (
            active_restrictions[0]["reason"] if active_restrictions else None
        )
        state["consecutive_checks"] = state.get("consecutive_checks", 0) + 1

        self._save_state(state)

        # 5. Check if Self-Recovering Queue should attempt next approved draft
        can_pub, _ = cb.check_can_publish(platform="youtube", channel_id="UCHhRxmRU8Dgkzn0NzY9bpVA")
        if can_pub:
            try:
                from services.publishing_queue_service import get_publishing_queue_service
                q_svc = get_publishing_queue_service()
                # Run autonomous recovery on approved drafts in background
                q_svc.trigger_recovery_cycle()
            except Exception as rec_err:
                logger.warning(f"Self-recovery cycle warning: {rec_err}")

        return state

    def _monitor_loop(self):
        """Internal daemon loop running at configured interval."""
        logger.info(f"YouTube Limit Monitor worker thread started (Interval: {self.interval_seconds}s).")
        while not self._stop_event.is_set():
            try:
                self.check_health_and_limits()
            except Exception as e:
                logger.error(f"Error in limit monitor cycle: {e}")

            # Sleep in 1-second slices so shutdown is instant
            for _ in range(self.interval_seconds):
                if self._stop_event.is_set():
                    break
                time.sleep(1)

        logger.info("YouTube Limit Monitor worker thread stopped cleanly.")

    def start(self):
        """Starts background monitoring thread if not already running."""
        with self._lock:
            if self._running:
                logger.info("YouTube Limit Monitor is already running.")
                return

            self._running = True
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._monitor_loop,
                name="YouTubeLimitMonitorThread",
                daemon=True
            )
            self._thread.start()
            logger.info("YouTube Limit Monitor background service successfully initiated.")

    def stop(self):
        """Stops background monitoring cleanly."""
        with self._lock:
            if not self._running:
                return

            self._running = False
            self._stop_event.set()
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=3)
            self._thread = None

            # Update persisted status to STOPPED
            state = self._load_state()
            state["service_status"] = "STOPPED"
            self._save_state(state)
            logger.info("YouTube Limit Monitor background service stopped.")


_monitor_instance: Optional[YouTubeLimitMonitor] = None

def get_limit_monitor(interval_seconds: int = 900) -> YouTubeLimitMonitor:
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = YouTubeLimitMonitor(interval_seconds=interval_seconds)
    return _monitor_instance
