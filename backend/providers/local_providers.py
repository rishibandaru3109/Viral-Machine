"""Local Fallback Providers for VIRAL MACHINE.

Ensures the pipeline is 100% resilient and functions offline even when
cloud services or internet access are unavailable.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
import math
import struct
import wave
from PIL import Image, ImageDraw, ImageFont

from .base import BaseProvider, Capability, ProviderHealth, ProviderTier


class LocalTemplateProvider(BaseProvider):
    """Local fallback text generation engine using deterministic algorithmic structures."""

    def __init__(self):
        super().__init__(
            provider_id="local_template",
            name="Local Algorithmic Engine",
            capabilities={Capability.TEXT_GENERATION},
            tier=ProviderTier.LOCAL_FALLBACK,
            priority=100,
            description="Offline template-driven script synthesizer with zero network dependency.",
            auth_type="none",
        )

    def is_configured(self) -> bool:
        return True

    async def check_health(self) -> ProviderHealth:
        return ProviderHealth.HEALTHY


class LocalVisualsProvider(BaseProvider):
    """Local procedural visual asset generator using Pillow (1080x1920 Vertical)."""

    def __init__(self):
        super().__init__(
            provider_id="local_pillow",
            name="Local Procedural Renderer (PIL)",
            capabilities={Capability.IMAGE_GENERATION},
            tier=ProviderTier.LOCAL_FALLBACK,
            priority=100,
            description="High-resolution vertical 1080x1920 procedural cinematic card generator.",
            auth_type="none",
        )

    def is_configured(self) -> bool:
        return True

    async def check_health(self) -> ProviderHealth:
        return ProviderHealth.HEALTHY

    def render_scene_card(
        self,
        scene_num: int,
        narration: str,
        niche: str,
        output_image_path: Path,
        width: int = 1080,
        height: int = 1920,
    ) -> Dict[str, Any]:
        """Creates a stylized 1080x1920 scene image with gradient, vignette, and typography."""
        output_image_path.parent.mkdir(parents=True, exist_ok=True)

        niche_palette = {
            "horror": ((18, 12, 28), (8, 6, 12), (168, 85, 247)),
            "drama": ((36, 24, 14), (14, 10, 8), (245, 158, 11)),
            "brainrot": ((38, 14, 28), (14, 6, 18), (244, 63, 94)),
            "facts": ((10, 24, 38), (6, 12, 20), (6, 182, 212)),
        }
        top_color, bottom_color, accent_color = niche_palette.get(
            niche.lower(), ((20, 20, 26), (10, 10, 14), (139, 92, 246))
        )

        # 1. Base gradient
        img = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(img)

        for y in range(height):
            ratio = y / height
            r = int(top_color[0] * (1 - ratio) + bottom_color[0] * ratio)
            g = int(top_color[1] * (1 - ratio) + bottom_color[1] * ratio)
            b = int(top_color[2] * (1 - ratio) + bottom_color[2] * ratio)
            draw.line([(0, y), (width, y)], fill=(r, g, b))

        # 2. Subtle geometric/cinema accent grid & vignette border
        draw.rectangle([(40, 40), (width - 40, height - 40)], outline=(255, 255, 255, 20), width=2)
        draw.rectangle([(50, 50), (width - 50, height - 50)], outline=accent_color, width=1)

        # 3. Micro Header
        header_text = f"VIRAL MACHINE // {niche.upper()} // SCENE {scene_num:02d}"
        draw.text((80, 120), header_text, fill=accent_color)

        # 4. Large Scene Number Display
        draw.text((80, 200), f"SCENE {scene_num}", fill=(255, 255, 255))

        # 5. Word-wrapped narration in center focal zone
        words = narration.split()
        lines: List[str] = []
        current_line: List[str] = []

        for word in words:
            current_line.append(word)
            if len(" ".join(current_line)) > 26:
                lines.append(" ".join(current_line))
                current_line = []
        if current_line:
            lines.append(" ".join(current_line))

        y_offset = height // 2 - (len(lines) * 45) // 2
        for line in lines:
            draw.text((90, y_offset), line, fill=(240, 240, 240))
            y_offset += 55

        # 6. Bottom Brand
        draw.text((80, height - 120), "VIRAL MACHINE 0.2.0 • LOCAL ENGINE", fill=(120, 120, 140))

        img.save(output_image_path, "PNG")

        return {
            "image_path": str(output_image_path),
            "width": width,
            "height": height,
            "provider": "local_pillow",
        }


class LocalVoiceoverFallbackProvider(BaseProvider):
    """Local offline voiceover fallback generator producing timed silence/tones."""

    def __init__(self):
        super().__init__(
            provider_id="local_audio_fallback",
            name="Local Audio Synthesizer (Fallback)",
            capabilities={Capability.VOICEOVER},
            tier=ProviderTier.LOCAL_FALLBACK,
            priority=100,
            description="Offline synthesized audio generator when cloud TTS is unavailable.",
            auth_type="none",
        )

    def is_configured(self) -> bool:
        return True

    async def check_health(self) -> ProviderHealth:
        return ProviderHealth.HEALTHY

    def generate_narration_audio(
        self,
        duration_seconds: float,
        output_wav_path: Path,
    ) -> Dict[str, Any]:
        """Generates an audible gentle rhythm track with accurate scene duration."""
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        sample_rate = 44100
        num_samples = int(duration_seconds * sample_rate)

        with wave.open(str(output_wav_path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)

            data = bytearray()
            for i in range(num_samples):
                # Gentle 220Hz ambient tone with exponential envelope
                time_s = i / sample_rate
                val = int(1200 * math.sin(2 * math.pi * 220 * time_s) * math.exp(-0.8 * (time_s % 2.0)))
                data.extend(struct.pack("<h", val))

            wav.writeframes(data)

        return {
            "audio_path": str(output_wav_path),
            "duration": duration_seconds,
            "provider": "local_audio_fallback",
        }
