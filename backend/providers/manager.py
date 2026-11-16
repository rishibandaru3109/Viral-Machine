"""Provider Manager and Orchestration Layer for VIRAL MACHINE.

Enforces Cloud-First execution with automatic local fallback and a strict
₹0 spending budget policy.
"""

import logging
from typing import Any, Dict, List, Optional

from .base import BaseProvider, Capability, ProviderHealth
from .gemini_provider import GeminiProvider
from .edge_tts_provider import EdgeTTSProvider
from .kokoro_tts_provider import KokoroTTSProvider
from .pollinations_provider import PollinationsProvider
from .local_providers import (
    LocalTemplateProvider,
    LocalVisualsProvider,
    LocalVoiceoverFallbackProvider,
)

logger = logging.getLogger("viral_machine.provider_manager")


class ProviderManager:
    """Central registry and selector for AI and media generation providers."""

    def __init__(self):
        self.providers: Dict[str, BaseProvider] = {}
        self._initialize_default_providers()

    def _initialize_default_providers(self) -> None:
        # 1. Text Generation Providers
        self.register_provider(GeminiProvider())
        self.register_provider(LocalTemplateProvider())

        # 2. Voiceover Providers
        self.register_provider(EdgeTTSProvider())
        self.register_provider(KokoroTTSProvider())
        self.register_provider(LocalVoiceoverFallbackProvider())

        # 3. Visuals Providers
        self.register_provider(PollinationsProvider())
        self.register_provider(LocalVisualsProvider())

    def register_provider(self, provider: BaseProvider) -> None:
        self.providers[provider.provider_id] = provider

    def get_provider(self, provider_id: str) -> Optional[BaseProvider]:
        return self.providers.get(provider_id)

    def get_providers_for_capability(self, capability: Capability) -> List[BaseProvider]:
        """Returns all configured providers for a capability, sorted by priority (lowest integer = highest priority)."""
        matching = [
            p for p in self.providers.values()
            if capability in p.capabilities and p.is_configured()
        ]
        return sorted(matching, key=lambda p: p.priority)

    def get_active_provider(self, capability: Capability) -> BaseProvider:
        """Finds the highest priority healthy provider with remaining quota and not on cooldown."""
        providers = self.get_providers_for_capability(capability)
        for provider in providers:
            if provider.is_available():
                return provider

        # If all cloud providers are exhausted or on cooldown, use the local fallback
        if providers:
            return providers[-1]

        raise RuntimeError(f"No configured provider found for capability: {capability}")

    def set_gemini_api_key(self, api_key: str) -> bool:
        """Configures or updates the Gemini API key."""
        gemini = self.get_provider("gemini_api")
        if isinstance(gemini, GeminiProvider):
            gemini.set_api_key(api_key)
            return True
        return False

    async def check_all_health(self) -> Dict[str, Any]:
        """Runs health checks across all registered providers."""
        results = {}
        for pid, provider in self.providers.items():
            try:
                status = await provider.check_health()
                results[pid] = {
                    "name": provider.name,
                    "health": status.value,
                    "tier": provider.tier.value,
                    "quota": provider.quota.to_dict(),
                }
            except Exception as exc:
                results[pid] = {
                    "name": provider.name,
                    "health": ProviderHealth.OFFLINE.value,
                    "error": str(exc),
                }
        return results

    def get_system_status(self) -> Dict[str, Any]:
        """Returns a snapshot of provider status, quotas, and zero-spend compliance."""
        return {
            "total_providers": len(self.providers),
            "spending_policy": "strict_zero_inr",
            "zero_cost_enforced": True,
            "total_cost_inr": 0.0,
            "providers": [p.to_dict() for p in sorted(self.providers.values(), key=lambda p: p.priority)],
            "active_routes": {
                cap.value: self.get_active_provider(cap).name
                for cap in Capability
                if self.get_providers_for_capability(cap)
            },
        }


# Global singleton instance
_GLOBAL_MANAGER: Optional[ProviderManager] = None


def get_provider_manager() -> ProviderManager:
    global _GLOBAL_MANAGER
    if _GLOBAL_MANAGER is None:
        _GLOBAL_MANAGER = ProviderManager()
    return _GLOBAL_MANAGER
