"""VIRAL MACHINE 0.2.0 - Provider Manager & Abstraction Layer
Prioritizes Cloud-First multi-provider generation with 100% local fallback.
Strictly enforces ₹0 spending policy.
"""

from .base import (
    Capability,
    ProviderTier,
    ProviderHealth,
    ProviderQuota,
    BaseProvider,
)
from .manager import ProviderManager, get_provider_manager

__all__ = [
    "Capability",
    "ProviderTier",
    "ProviderHealth",
    "ProviderQuota",
    "BaseProvider",
    "ProviderManager",
    "get_provider_manager",
]
