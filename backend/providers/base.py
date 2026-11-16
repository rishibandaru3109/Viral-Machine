"""Base interfaces and data structures for VIRAL MACHINE Providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
import logging
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger("viral_machine.providers")


class Capability(str, Enum):
    TEXT_GENERATION = "text_generation"
    VOICEOVER = "voiceover"
    IMAGE_GENERATION = "image_generation"
    VIDEO_ASSEMBLY = "video_assembly"


class ProviderTier(str, Enum):
    CLOUD_FREE_QUOTA = "cloud_free_quota"
    CLOUD_FREE_UNLIMITED = "cloud_free_unlimited"
    LOCAL_FALLBACK = "local_fallback"
    PAID_BLOCKED = "paid_blocked"


class ProviderHealth(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    QUOTA_EXHAUSTED = "quota_exhausted"
    UNCONFIGURED = "unconfigured"
    OFFLINE = "offline"


@dataclass
class ProviderQuota:
    """Tracks provider requests and strictly enforces zero spending policy."""
    requests_per_minute_limit: Optional[int] = None
    requests_per_day_limit: Optional[int] = None
    requests_today: int = 0
    requests_current_minute: int = 0
    minute_window_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    day_window_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    total_cost_inr: float = 0.0  # Must strictly remain 0.0 under ₹0 policy
    last_request_time: Optional[datetime] = None
    last_error: Optional[str] = None

    def check_reset(self) -> None:
        now = datetime.now(timezone.utc)
        # Reset minute window
        if now - self.minute_window_start >= timedelta(minutes=1):
            self.requests_current_minute = 0
            self.minute_window_start = now
        # Reset daily window
        if now.date() > self.day_window_start.date():
            self.requests_today = 0
            self.day_window_start = now

    def can_request(self) -> bool:
        self.check_reset()
        if self.requests_per_minute_limit and self.requests_current_minute >= self.requests_per_minute_limit:
            return False
        if self.requests_per_day_limit and self.requests_today >= self.requests_per_day_limit:
            return False
        return True

    def record_request(self) -> None:
        self.check_reset()
        self.requests_current_minute += 1
        self.requests_today += 1
        self.last_request_time = datetime.now(timezone.utc)

    def record_error(self, error_msg: str) -> None:
        self.last_error = error_msg

    def to_dict(self) -> Dict[str, Any]:
        self.check_reset()
        return {
            "requests_per_minute_limit": self.requests_per_minute_limit,
            "requests_per_day_limit": self.requests_per_day_limit,
            "requests_today": self.requests_today,
            "requests_current_minute": self.requests_current_minute,
            "total_cost_inr": self.total_cost_inr,
            "can_request": self.can_request(),
            "last_request_time": self.last_request_time.isoformat() if self.last_request_time else None,
            "last_error": self.last_error,
        }


class BaseProvider(ABC):
    """Abstract Base Class for all VIRAL MACHINE AI/Media Providers."""

    def __init__(
        self,
        provider_id: str,
        name: str,
        capabilities: Set[Capability],
        tier: ProviderTier,
        priority: int,
        description: str = "",
        auth_type: str = "none",  # "api_key" | "none" | "subscription"
    ):
        self.provider_id = provider_id
        self.name = name
        self.capabilities = capabilities
        self.tier = tier
        self.priority = priority  # 1 (highest cloud free) to 100 (local fallback)
        self.description = description
        self.auth_type = auth_type
        self.health = ProviderHealth.HEALTHY
        self.quota = ProviderQuota()
        self.cooldown_until: Optional[datetime] = None

    def trigger_cooldown(self, seconds: int = 60) -> None:
        """Puts provider on cooldown after transient or quota errors."""
        self.cooldown_until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        self.health = ProviderHealth.DEGRADED
        logger.warning(f"Provider '{self.name}' placed on cooldown for {seconds}s.")

    def is_available(self) -> bool:
        """Checks if provider is configured, within quota, and not in cooldown."""
        if self.cooldown_until:
            now = datetime.now(timezone.utc)
            if now < self.cooldown_until:
                return False
            else:
                self.cooldown_until = None
                self.health = ProviderHealth.HEALTHY
        return self.is_configured() and self.quota.can_request()

    @abstractmethod
    def is_configured(self) -> bool:
        """Checks if the required credentials or dependencies exist."""
        pass

    @abstractmethod
    async def check_health(self) -> ProviderHealth:
        """Pings or inspects the service to verify operational health."""
        pass

    def enforce_zero_spend(self, potential_cost: float = 0.0) -> None:
        """Enforces a strict ₹0 spending policy. Raises an error if any cost is attempted."""
        if potential_cost > 0.0:
            raise PermissionError(
                f"Strict ₹0 policy active: Provider '{self.name}' attempted to charge ₹{potential_cost:.2f}. "
                "Paid calls are permanently blocked without explicit user authorization."
            )

    async def execute_with_retry(
        self,
        operation: Callable[..., Any],
        *args: Any,
        max_retries: int = 2,
        **kwargs: Any,
    ) -> Any:
        """Executes an operation with quota checking and exponential backoff retry."""
        import asyncio

        self.enforce_zero_spend()

        if not self.quota.can_request():
            self.health = ProviderHealth.QUOTA_EXHAUSTED
            raise RuntimeError(
                f"Free quota exhausted for provider '{self.name}'. Switching to fallback."
            )

        last_exc: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            try:
                self.quota.record_request()
                result = await operation(*args, **kwargs)
                self.health = ProviderHealth.HEALTHY
                return result
            except Exception as exc:
                last_exc = exc
                self.quota.record_error(str(exc))
                logger.warning(
                    f"Provider '{self.name}' attempt {attempt + 1}/{max_retries + 1} failed: {exc}"
                )
                if attempt < max_retries:
                    backoff = 0.5 * (2 ** attempt)
                    await asyncio.sleep(backoff)

        self.health = ProviderHealth.DEGRADED
        raise last_exc or RuntimeError(f"Operation failed on provider '{self.name}'")

    def to_dict(self) -> Dict[str, Any]:
        cooldown_left = 0
        if self.cooldown_until:
            diff = (self.cooldown_until - datetime.now(timezone.utc)).total_seconds()
            cooldown_left = max(0, int(diff))

        return {
            "id": self.provider_id,
            "name": self.name,
            "description": self.description,
            "capabilities": [c.value for c in self.capabilities],
            "tier": self.tier.value,
            "priority": self.priority,
            "auth_type": self.auth_type,
            "is_configured": self.is_configured(),
            "is_available": self.is_available(),
            "cooldown_remaining_seconds": cooldown_left,
            "health": self.health.value,
            "quota": self.quota.to_dict(),
            "cost_policy": "strict_zero_inr_enforced",
        }
