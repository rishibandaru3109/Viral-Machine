"""Pollinations AI Visual Generation Provider (Cloud First Visuals).

Generates high-resolution vertical 9:16 (1080x1920) cinematic scene visuals.
100% free, zero API key required, zero spending policy compliant.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import urllib.parse
import httpx

from .base import BaseProvider, Capability, ProviderHealth, ProviderTier


class PollinationsProvider(BaseProvider):
    """Cloud-First Visual Generator using free high-throughput AI inference."""

    def __init__(self):
        super().__init__(
            provider_id="pollinations_ai",
            name="Pollinations AI Visuals (Cloud)",
            capabilities={Capability.IMAGE_GENERATION},
            tier=ProviderTier.CLOUD_FREE_UNLIMITED,
            priority=1,
            description="Cloud AI image synthesis in vertical 1080x1920 format (Free, zero API key).",
            auth_type="none",
        )
        self.quota.requests_per_minute_limit = 30

    def is_configured(self) -> bool:
        return True

    async def check_health(self) -> ProviderHealth:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get("https://image.pollinations.ai/prompt/test?width=64&height=64")
                if res.status_code in (200, 301, 302):
                    self.health = ProviderHealth.HEALTHY
                else:
                    self.health = ProviderHealth.DEGRADED
        except Exception as exc:
            self.health = ProviderHealth.OFFLINE
            self.quota.record_error(str(exc))

        return self.health

    def build_scene_prompt(self, niche: str, scene_narration: str) -> str:
        """Constructs an optimized cinematic prompt in 9:16 vertical composition."""
        clean_text = scene_narration.replace('"', '').strip()
        niche_tags = {
            "horror": "dark eerie atmosphere, volumetric fog, dramatic cinematic shadow, photorealistic thriller, 8k",
            "drama": "emotional cinematic lighting, shallow depth of field, dramatic tension, photorealistic film still",
            "brainrot": "vibrant surreal neon colors, chaotic high energy, sharp focus, 3d render digital art",
            "facts": "documentary photography, mysterious macro discovery, national geographic style, ultra-detailed 8k",
        }
        style_keywords = niche_tags.get(niche.lower(), "cinematic composition, dramatic lighting, 8k")
        return f"{clean_text}, {style_keywords}, vertical 9:16 framing, no text, no watermark"

    async def generate_image(
        self,
        prompt: str,
        output_image_path: Path,
        width: int = 1080,
        height: int = 1920,
    ) -> Dict[str, Any]:
        """Fetches and saves a vertical AI visual asset locally."""
        output_image_path.parent.mkdir(parents=True, exist_ok=True)
        encoded_prompt = urllib.parse.quote(prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&nologo=true&seed=42"

        async def _fetch():
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                res = await client.get(url)
                res.raise_for_status()
                with open(output_image_path, "wb") as f:
                    f.write(res.content)

            return {
                "image_path": str(output_image_path),
                "width": width,
                "height": height,
                "prompt": prompt,
            }

        return await self.execute_with_retry(_fetch)
