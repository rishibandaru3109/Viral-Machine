"""Official Google Gemini API Provider for VIRAL MACHINE.

Note:
- Gemini API access uses a Google AI Studio Developer API key (free tier: 15 RPM / 1M tokens/min).
- Gemini Subscription access (Google One / Advanced web subscription) is a consumer service
  and does NOT provide automated API credentials.
- Strict ₹0 spending: Operates exclusively within the Google AI Studio free tier.
"""

import os
from typing import Any, Dict, Optional, Set
import httpx

from .base import BaseProvider, Capability, ProviderHealth, ProviderTier


class GeminiProvider(BaseProvider):
    """Provider for Google Gemini API (Cloud First - Script & Visual Prompts)."""

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(
            provider_id="gemini_api",
            name="Google Gemini API",
            capabilities={Capability.TEXT_GENERATION},
            tier=ProviderTier.CLOUD_FREE_QUOTA,
            priority=1,
            description="Official Google AI Studio API for high-intelligence script & prompt generation (15 RPM free tier).",
            auth_type="api_key",
        )
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        # Google AI Studio Free Tier limit for Gemini Flash
        self.quota.requests_per_minute_limit = 15
        self.quota.requests_per_day_limit = 1500
        self.model_name = "gemini-2.0-flash"

    def set_api_key(self, api_key: str) -> None:
        self.api_key = api_key.strip()
        if self.api_key:
            self.health = ProviderHealth.HEALTHY
        else:
            self.health = ProviderHealth.UNCONFIGURED

    def is_configured(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10)

    async def check_health(self) -> ProviderHealth:
        if not self.is_configured():
            self.health = ProviderHealth.UNCONFIGURED
            return self.health

        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self.api_key}"
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    self.health = ProviderHealth.HEALTHY
                elif res.status_code == 429:
                    self.health = ProviderHealth.QUOTA_EXHAUSTED
                elif res.status_code in (401, 403):
                    self.health = ProviderHealth.DEGRADED
                    self.quota.record_error("Invalid or restricted Gemini API key")
                else:
                    self.health = ProviderHealth.DEGRADED
        except Exception as exc:
            self.health = ProviderHealth.OFFLINE
            self.quota.record_error(str(exc))

        return self.health

    async def generate_script(
        self,
        niche: str,
        idea: str,
        duration: int = 45,
        style: str = "storytelling",
    ) -> Dict[str, Any]:
        """Generates a structured video script via official Gemini API."""
        if not self.is_configured():
            raise RuntimeError("Gemini API key is not configured. Falling back to local template engine.")

        system_instruction = (
            "You are VIRAL MACHINE's elite short-form video director. "
            "Return a valid JSON object with keys: title, hook, scenes (array of {scene: int, narration: str}), "
            "cta, caption, hashtags (array of strings). "
            f"The video is for {niche} niche, target duration {duration}s, narrative style {style}."
        )

        prompt = f"Premise: {idea}"

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": f"{system_instruction}\n\n{prompt}\n\nOutput only raw JSON:"}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.7,
                "responseMimeType": "application/json",
            },
        }

        async def _call():
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(url, json=payload)
                if res.status_code == 429:
                    self.health = ProviderHealth.QUOTA_EXHAUSTED
                    raise RuntimeError("Gemini free quota rate limit reached (HTTP 429).")
                res.raise_for_status()
                data = res.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                import json
                return json.loads(text)

        return await self.execute_with_retry(_call)

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            "model": self.model_name,
            "has_key": bool(self.api_key),
            "subscription_note": "Developer API access via Google AI Studio API key. (Separate from consumer Gemini subscriptions)",
        })
        return base
