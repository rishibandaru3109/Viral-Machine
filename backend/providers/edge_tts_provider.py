"""Microsoft Edge Neural TTS Provider (Cloud First Voiceover).

Provides natural AI voices across styles with zero API key requirements and ₹0 cost.
Extracts audio and word-level synchronized subtitle timing data.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
import edge_tts

from .base import BaseProvider, Capability, ProviderHealth, ProviderTier


class EdgeTTSProvider(BaseProvider):
    """Cloud-First Neural TTS Provider powered by Microsoft Edge Neural Voices."""

    VOICE_PRESETS = {
        "storytelling": {
            "voice": "en-US-AndrewMultilingualNeural",
            "rate": "+3%",
            "pitch": "+0Hz",
            "label": "Andrew (Warm Natural Storyteller)",
            "gender": "Male",
        },
        "horror": {
            "voice": "en-US-ChristopherNeural",
            "rate": "-3%",
            "pitch": "-3Hz",
            "label": "Christopher (Deep Suspense & Mystery)",
            "gender": "Male",
        },
        "drama": {
            "voice": "en-US-GuyNeural",
            "rate": "+3%",
            "pitch": "+0Hz",
            "label": "Guy (Expressive Creator & Viral)",
            "gender": "Male",
        },
        "documentary": {
            "voice": "en-US-BrianMultilingualNeural",
            "rate": "+1%",
            "pitch": "+0Hz",
            "label": "Brian (Authoritative Facts & Documentary)",
            "gender": "Male",
        },
        "drama_female": {
            "voice": "en-US-AvaMultilingualNeural",
            "rate": "+2%",
            "pitch": "+0Hz",
            "label": "Ava (Expressive Female Storyteller)",
            "gender": "Female",
        },
        "facts_female": {
            "voice": "en-US-EmmaMultilingualNeural",
            "rate": "+2%",
            "pitch": "+0Hz",
            "label": "Emma (Clear & Informative Female)",
            "gender": "Female",
        },
        "brainrot": {
            "voice": "en-US-EricNeural",
            "rate": "+10%",
            "pitch": "+2Hz",
            "label": "Eric (High-Energy Creator)",
            "gender": "Male",
        },
        "british_documentary": {
            "voice": "en-GB-RyanNeural",
            "rate": "-1%",
            "pitch": "-1Hz",
            "label": "Ryan (British Documentary)",
            "gender": "Male",
        },
    }

    def __init__(self):
        super().__init__(
            provider_id="edge_tts",
            name="Edge Neural Voice (Cloud)",
            capabilities={Capability.VOICEOVER},
            tier=ProviderTier.CLOUD_FREE_UNLIMITED,
            priority=1,
            description="Ultra-realistic cloud neural voice synthesis with word-level subtitle alignment (Free, zero API key).",
            auth_type="none",
        )
        self.quota.requests_per_minute_limit = 60

    def is_configured(self) -> bool:
        # Edge TTS is pre-configured and requires zero credentials
        return True

    async def check_health(self) -> ProviderHealth:
        try:
            # Perform a lightweight ping by synthesizing 1 word in memory
            communicate = edge_tts.Communicate("test", "en-US-ChristopherNeural")
            async for _ in communicate.stream():
                break
            self.health = ProviderHealth.HEALTHY
        except Exception as exc:
            self.health = ProviderHealth.OFFLINE
            self.quota.record_error(str(exc))

        return self.health

    def get_voice_presets(self) -> Dict[str, Any]:
        return self.VOICE_PRESETS

    async def generate_speech(
        self,
        text: str,
        output_audio_path: Path,
        voice: Optional[str] = None,
        rate: str = "+0%",
        pitch: str = "+0Hz",
    ) -> Dict[str, Any]:
        """Synthesizes speech to an MP3 file and captures word-level subtitle timings."""
        selected_voice = voice or "en-US-ChristopherNeural"
        output_audio_path.parent.mkdir(parents=True, exist_ok=True)

        async def _synthesize():
            communicate = edge_tts.Communicate(
                text=text,
                voice=selected_voice,
                rate=rate,
                pitch=pitch,
                boundary="WordBoundary",
            )

            word_timings: List[Dict[str, Any]] = []
            sub_maker = edge_tts.SubMaker()

            with open(output_audio_path, "wb") as file:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        file.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        sub_maker.feed(chunk)
                        offset_sec = chunk["offset"] / 10000000.0
                        duration_sec = chunk["duration"] / 10000000.0
                        offset_ms = chunk["offset"] / 10000.0
                        duration_ms = chunk["duration"] / 10000.0
                        word_text = chunk.get("text", "")
                        word_timings.append({
                            "word": word_text,
                            "start_sec": round(offset_sec, 3),
                            "end_sec": round(offset_sec + duration_sec, 3),
                            "duration_sec": round(duration_sec, 3),
                            "offset_ms": round(offset_ms, 1),
                            "duration_ms": round(duration_ms, 1),
                        })

            return {
                "audio_path": str(output_audio_path),
                "voice": selected_voice,
                "segments_count": len(word_timings),
                "word_timings": word_timings,
                "words": word_timings,
                "srt_subtitles": sub_maker.get_srt(),
            }

        return await self.execute_with_retry(_synthesize)
