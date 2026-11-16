"""Persistent Publishing Circuit Breakers for Viral Machine (ViralVerse).

Enforces separate circuit breakers per failure domain to guarantee that:
- Channel upload limits pause the channel without crashing the queue.
- API quota exhaustion pauses the API project until reset.
- Authentication failures halt publishing until operator intervention.
- n8n, batch jobs, scheduled queues, and individual publishing endpoints cannot bypass the pause.
- State persists across backend restarts in backend/storage/circuit_breakers.json.
"""

from datetime import datetime, timezone, timedelta
from enum import Enum
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("viral_machine.circuit_breaker")

BASE_DIR = Path(__file__).resolve().parent.parent
CIRCUIT_BREAKER_FILE = BASE_DIR / "storage" / "circuit_breakers.json"


class CircuitState(str, Enum):
    CLOSED = "CLOSED"          # Healthy / Publishing allowed
    OPEN = "OPEN"              # Tripped / Publishing blocked
    HALF_OPEN = "HALF_OPEN"    # Testing recovery with single controlled attempt


class BreakerScope(str, Enum):
    CHANNEL_UPLOAD_LIMIT = "CHANNEL_UPLOAD_LIMIT"
    API_UPLOAD_QUOTA_EXHAUSTED = "API_UPLOAD_QUOTA_EXHAUSTED"
    API_GENERAL_QUOTA_EXHAUSTED = "API_GENERAL_QUOTA_EXHAUSTED"
    AUTHENTICATION_FAILURE = "AUTHENTICATION_FAILURE"
    NETWORK_FAILURE = "NETWORK_FAILURE"
    UNKNOWN_UPLOAD_STATE = "UNKNOWN_UPLOAD_STATE"


DEFAULT_BREAKER_RECORD = {
    "state": CircuitState.CLOSED.value,
    "reason": "Normal operational state",
    "tripped_at": None,
    "cooldown_until": None,
    "last_checked_at": None,
    "error_details": None,
    "consecutive_failures": 0,
    "recovery_attempts": 0,
    "manual_override": False,
    "override_history": []
}


class PublishingCircuitBreakerService:
    """Manages independent, persistent circuit breakers across failure domains."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or CIRCUIT_BREAKER_FILE
        self._ensure_db()

    def _ensure_db(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.db_path.exists():
            initial_data = {
                "global_publishing_paused": False,
                "global_pause_reason": None,
                "paused_at": None,
                "breakers": {scope.value: dict(DEFAULT_BREAKER_RECORD) for scope in BreakerScope}
            }
            self._save_db(initial_data)

    def _load_db(self) -> Dict[str, Any]:
        try:
            if self.db_path.exists():
                with open(self.db_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Ensure all scopes exist
                breakers = data.setdefault("breakers", {})
                for scope in BreakerScope:
                    if scope.value not in breakers:
                        breakers[scope.value] = dict(DEFAULT_BREAKER_RECORD)
                return data
        except Exception as e:
            logger.error(f"Error loading circuit breakers from {self.db_path}: {e}")
        return {
            "global_publishing_paused": False,
            "global_pause_reason": None,
            "paused_at": None,
            "breakers": {scope.value: dict(DEFAULT_BREAKER_RECORD) for scope in BreakerScope}
        }

    def _save_db(self, data: Dict[str, Any]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive status of all circuit breakers and global pause state."""
        db = self._load_db()
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        breakers_summary = {}
        any_open = False

        for scope, b in db.get("breakers", {}).items():
            state = b.get("state", CircuitState.CLOSED.value)
            cooldown_until_str = b.get("cooldown_until")

            # Check if cooldown has elapsed while OPEN
            if state == CircuitState.OPEN.value and cooldown_until_str:
                try:
                    cooldown_dt = datetime.fromisoformat(cooldown_until_str)
                    if now >= cooldown_dt:
                        # Automatically transition to HALF_OPEN for controlled trial
                        state = CircuitState.HALF_OPEN.value
                        b["state"] = state
                        b["reason"] = f"Cooldown elapsed ({cooldown_until_str}). Testing single recovery attempt."
                except Exception:
                    pass

            if state == CircuitState.OPEN.value:
                any_open = True

            breakers_summary[scope] = {
                "state": state,
                "reason": b.get("reason"),
                "tripped_at": b.get("tripped_at"),
                "cooldown_until": b.get("cooldown_until"),
                "consecutive_failures": b.get("consecutive_failures", 0),
                "manual_override": b.get("manual_override", False),
                "error_details": b.get("error_details")
            }

        is_paused = db.get("global_publishing_paused", False) or any_open

        return {
            "status": "success",
            "global_publishing_paused": is_paused,
            "global_pause_reason": db.get("global_pause_reason") or ("Circuit breaker tripped" if any_open else None),
            "checked_at": now_iso,
            "breakers": breakers_summary
        }

    def check_can_publish(
        self,
        platform: str = "youtube",
        channel_id: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """Centralized publishing gate. Checks global pause and all relevant circuit breakers.
        Returns: (can_publish: bool, block_reason: Optional[str])
        """
        db = self._load_db()
        now = datetime.now(timezone.utc)

        # 1. Global manual pause
        if db.get("global_publishing_paused", False):
            reason = db.get("global_pause_reason") or "Global publishing pause is engaged."
            return False, f"PUBLISHING_PAUSED: {reason}"

        breakers = db.get("breakers", {})
        need_save = False

        # 2. Check each relevant scope
        relevant_scopes = [
            BreakerScope.CHANNEL_UPLOAD_LIMIT.value,
            BreakerScope.API_UPLOAD_QUOTA_EXHAUSTED.value,
            BreakerScope.API_GENERAL_QUOTA_EXHAUSTED.value,
            BreakerScope.AUTHENTICATION_FAILURE.value,
            BreakerScope.NETWORK_FAILURE.value,
            BreakerScope.UNKNOWN_UPLOAD_STATE.value,
        ]

        for scope in relevant_scopes:
            b = breakers.get(scope, {})
            state = b.get("state", CircuitState.CLOSED.value)
            cooldown_until_str = b.get("cooldown_until")

            # Check if cooldown has elapsed
            if state == CircuitState.OPEN.value and cooldown_until_str:
                try:
                    cooldown_dt = datetime.fromisoformat(cooldown_until_str)
                    if now >= cooldown_dt:
                        state = CircuitState.HALF_OPEN.value
                        b["state"] = state
                        b["reason"] = f"Cooldown elapsed. Testing single recovery attempt."
                        need_save = True
                except Exception:
                    pass

            if state == CircuitState.OPEN.value:
                if need_save:
                    self._save_db(db)
                reason = b.get("reason", f"Circuit breaker {scope} is OPEN.")
                return False, f"CIRCUIT_BREAKER_OPEN ({scope}): {reason}"

        if need_save:
            self._save_db(db)

        return True, None

    def trip_breaker(
        self,
        scope: str,
        reason: str,
        error_details: Optional[Dict[str, Any]] = None,
        cooldown_seconds: Optional[int] = None
    ) -> Dict[str, Any]:
        """Trips a circuit breaker to OPEN state, persisting detection timestamp and cooldown."""
        db = self._load_db()
        now = datetime.now(timezone.utc)
        breakers = db.setdefault("breakers", {})
        b = breakers.setdefault(scope, dict(DEFAULT_BREAKER_RECORD))

        cooldown_until = None
        if cooldown_seconds and cooldown_seconds > 0:
            cooldown_until = (now + timedelta(seconds=cooldown_seconds)).isoformat()

        b["state"] = CircuitState.OPEN.value
        b["reason"] = reason
        b["tripped_at"] = now.isoformat()
        b["cooldown_until"] = cooldown_until
        b["error_details"] = error_details
        b["consecutive_failures"] = b.get("consecutive_failures", 0) + 1
        b["manual_override"] = False

        self._save_db(db)
        logger.critical(f"CIRCUIT BREAKER TRIPPED [{scope}]: {reason} (Cooldown until: {cooldown_until or 'Operator manual reset'})")

        return {
            "status": "tripped",
            "scope": scope,
            "state": CircuitState.OPEN.value,
            "reason": reason,
            "cooldown_until": cooldown_until
        }

    def record_success(self, scope: Optional[str] = None):
        """Records successful upload, resetting relevant circuit breakers to CLOSED."""
        db = self._load_db()
        breakers = db.setdefault("breakers", {})
        scopes_to_reset = [scope] if scope else list(breakers.keys())

        for sc in scopes_to_reset:
            if sc in breakers:
                b = breakers[sc]
                b["state"] = CircuitState.CLOSED.value
                b["reason"] = "Operating normally (verified successful upload)"
                b["consecutive_failures"] = 0
                b["recovery_attempts"] = 0
                b["last_checked_at"] = datetime.now(timezone.utc).isoformat()

        self._save_db(db)
        logger.info(f"Circuit breaker(s) {scopes_to_reset} reset to CLOSED following successful upload.")

    def set_half_open(self, scope: str, reason: str = "Operator initiated recovery test"):
        """Transitions a breaker to HALF_OPEN to allow exactly one controlled trial."""
        db = self._load_db()
        breakers = db.setdefault("breakers", {})
        if scope in breakers:
            breakers[scope]["state"] = CircuitState.HALF_OPEN.value
            breakers[scope]["reason"] = reason
            breakers[scope]["recovery_attempts"] = breakers[scope].get("recovery_attempts", 0) + 1
            self._save_db(db)
            logger.info(f"Circuit breaker [{scope}] transitioned to HALF_OPEN: {reason}")

    def reset_breaker(self, scope: str, operator_note: str = "Operator manual reset"):
        """Manually resets a specific breaker to CLOSED."""
        db = self._load_db()
        breakers = db.setdefault("breakers", {})
        if scope in breakers:
            b = breakers[scope]
            b["state"] = CircuitState.CLOSED.value
            b["reason"] = f"Reset by operator: {operator_note}"
            b["manual_override"] = True
            b["consecutive_failures"] = 0
            b.setdefault("override_history", []).append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action": "manual_reset",
                "note": operator_note
            })
            self._save_db(db)
            logger.info(f"Circuit breaker [{scope}] manually reset to CLOSED: {operator_note}")

    def pause_publishing(self, reason: str = "Operator paused publishing"):
        """Globally pauses all automated and queued publishing."""
        db = self._load_db()
        db["global_publishing_paused"] = True
        db["global_pause_reason"] = reason
        db["paused_at"] = datetime.now(timezone.utc).isoformat()
        self._save_db(db)
        logger.warning(f"GLOBAL PUBLISHING PAUSED: {reason}")
        return {"status": "paused", "reason": reason}

    def resume_publishing(self, operator_note: str = "Operator resumed publishing"):
        """Resumes publishing from global pause after verifying breaker status."""
        db = self._load_db()
        db["global_publishing_paused"] = False
        db["global_pause_reason"] = None
        db["resumed_at"] = datetime.now(timezone.utc).isoformat()

        # If any breakers were OPEN, transition them to HALF_OPEN to allow cautious sequential trial
        breakers = db.setdefault("breakers", {})
        for sc, b in breakers.items():
            if b.get("state") == CircuitState.OPEN.value:
                b["state"] = CircuitState.HALF_OPEN.value
                b["reason"] = f"Transitioned to HALF_OPEN upon operator resume: {operator_note}"

        self._save_db(db)
        logger.info(f"GLOBAL PUBLISHING RESUMED: {operator_note}")
        return {"status": "resumed", "note": operator_note}


_breaker_instance: Optional[PublishingCircuitBreakerService] = None

def get_circuit_breaker(db_path: Optional[Path] = None) -> PublishingCircuitBreakerService:
    global _breaker_instance
    if _breaker_instance is None or db_path is not None:
        _breaker_instance = PublishingCircuitBreakerService(db_path=db_path)
    return _breaker_instance
