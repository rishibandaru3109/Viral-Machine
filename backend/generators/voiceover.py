"""Voiceover Generation Engine for VIRAL MACHINE 0.2.0.

Cloud-first neural voice synthesis with local fallback and synchronized
word-level subtitle alignment.
"""

from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import edge_tts

from providers.base import Capability
from providers.manager import get_provider_manager
from providers.edge_tts_provider import EdgeTTSProvider
from providers.local_providers import LocalVoiceoverFallbackProvider

import re

logger = logging.getLogger("viral_machine.voiceover")


@dataclass
class VoicePreset:
    id: str
    name: str
    edge_voice: str
    gender: str
    accent: str
    niche_recommendation: str
    description: str


VOICE_CATALOG: Dict[str, VoicePreset] = {
    "andrew": VoicePreset(
        id="andrew",
        name="Andrew",
        edge_voice="en-US-AndrewMultilingualNeural",
        gender="Male",
        accent="US",
        niche_recommendation="drama",
        description="Warm, natural, conversational neural storyteller — best overall for short-form video retention.",
    ),
    "brian": VoicePreset(
        id="brian",
        name="Brian",
        edge_voice="en-US-BrianMultilingualNeural",
        gender="Male",
        accent="US",
        niche_recommendation="facts",
        description="Clear, authoritative, and engaging documentary & facts narrator.",
    ),
    "guy": VoicePreset(
        id="guy",
        name="Guy",
        edge_voice="en-US-GuyNeural",
        gender="Male",
        accent="US",
        niche_recommendation="brainrot",
        description="Punchy, conversational YouTube/Shorts creator delivery.",
    ),
    "christopher": VoicePreset(
        id="christopher",
        name="Christopher",
        edge_voice="en-US-ChristopherNeural",
        gender="Male",
        accent="US",
        niche_recommendation="horror",
        description="Deep, authoritative, and suspenseful tone for dark mysteries and horror.",
    ),
    "ava": VoicePreset(
        id="ava",
        name="Ava",
        edge_voice="en-US-AvaMultilingualNeural",
        gender="Female",
        accent="US",
        niche_recommendation="drama",
        description="Intimate, warm, and highly expressive female storyteller.",
    ),
    "emma": VoicePreset(
        id="emma",
        name="Emma",
        edge_voice="en-US-EmmaMultilingualNeural",
        gender="Female",
        accent="US",
        niche_recommendation="facts",
        description="Articulate, crisp, and informative female narrator.",
    ),
    "eric": VoicePreset(
        id="eric",
        name="Eric",
        edge_voice="en-US-EricNeural",
        gender="Male",
        accent="US",
        niche_recommendation="brainrot",
        description="High-energy, punchy, modern creator voice.",
    ),
    "ryan": VoicePreset(
        id="ryan",
        name="Ryan",
        edge_voice="en-GB-RyanNeural",
        gender="Male",
        accent="UK",
        niche_recommendation="documentary",
        description="Distinguished British documentary narrator.",
    ),
    "jenny": VoicePreset(
        id="jenny",
        name="Jenny",
        edge_voice="en-US-JennyNeural",
        gender="Female",
        accent="US",
        niche_recommendation="drama",
        description="Clear, emotive, and intimate storyteller.",
    ),
    "ana": VoicePreset(
        id="ana",
        name="Ana",
        edge_voice="en-US-AnaNeural",
        gender="Female",
        accent="US",
        niche_recommendation="brainrot",
        description="Youthful, fast-paced, and punchy cadence.",
    ),
    "adam": VoicePreset(
        id="adam",
        name="Adam (Kokoro Local)",
        edge_voice="am_adam",
        gender="Male",
        accent="US",
        niche_recommendation="hardware_infra",
        description="Clear, authoritative local American male explainer.",
    ),
    "michael": VoicePreset(
        id="michael",
        name="Michael (Kokoro Local)",
        edge_voice="am_michael",
        gender="Male",
        accent="US",
        niche_recommendation="programming",
        description="Deep, natural local American technical explainer.",
    ),
    "sarah": VoicePreset(
        id="sarah",
        name="Sarah (Kokoro Local)",
        edge_voice="af_sarah",
        gender="Female",
        accent="US",
        niche_recommendation="ai_tools",
        description="Crisp, engaging local American female tech lead.",
    ),
}

PACING_PROFILES: Dict[str, Dict[str, Any]] = {
    "high_energy": {
        "id": "high_energy",
        "name": "High Energy",
        "voice_id": "guy",
        "rate": "+12%",
        "pitch": "+1Hz",
        "target_wpm": 165,
        "segment_cut_interval": 5.5,
        "description": "Faster, punchy delivery for facts, action, and high-tempo creator videos.",
    },
    "suspense": {
        "id": "suspense",
        "name": "Suspense & Mystery",
        "voice_id": "andrew",
        "rate": "+6%",
        "pitch": "-1Hz",
        "target_wpm": 160,
        "segment_cut_interval": 7.0,
        "description": "Curiosity-driven setup with controlled pauses before chilling reveals.",
    },
    "storytelling": {
        "id": "storytelling",
        "name": "Natural Storytelling",
        "voice_id": "andrew",
        "rate": "+8%",
        "pitch": "+0Hz",
        "target_wpm": 170,
        "segment_cut_interval": 6.5,
        "description": "Conversational delivery with engaging momentum, natural emphasis, and balanced pauses.",
    },
}

STYLE_RATE_PITCH: Dict[str, Dict[str, str]] = {
    "high_energy": {"rate": "+12%", "pitch": "+1Hz"},
    "suspense": {"rate": "+6%", "pitch": "-1Hz"},
    "storytelling": {"rate": "+8%", "pitch": "+0Hz"},
    "fast-paced": {"rate": "+12%", "pitch": "+1Hz"},
    "suspenseful": {"rate": "+6%", "pitch": "-1Hz"},
    "documentary": {"rate": "+6%", "pitch": "-1Hz"},
    "humorous": {"rate": "+10%", "pitch": "+1Hz"},
}


def preprocess_narration_for_speech(text: str) -> str:
    """Preprocesses narration text to maximize neural speech naturalness.
    - Strips markdown formatting.
    - Replaces dashes and ellipses with natural breath pauses.
    - Standardizes comma and punctuation spacing.
    """
    if not text:
        return ""
    clean = re.sub(r"[*_#`~]", "", text)
    clean = re.sub(r"(\.\.\.+|…)", ", ... ", clean)
    clean = re.sub(r"\s*[—–-]{2,}\s*", " - ", clean)
    clean = re.sub(r"([.,!?;:])(?=[^\s\d])", r"\1 ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


class VoiceoverEngine:
    """Manages AI voiceover generation and subtitle timing synchronization."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage" / "audio")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.manager = get_provider_manager()

    def list_voices(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": v.id,
                "name": v.name,
                "edge_voice": v.edge_voice,
                "gender": v.gender,
                "accent": v.accent,
                "niche_recommendation": v.niche_recommendation,
                "description": v.description,
            }
            for v in VOICE_CATALOG.values()
        ]

    def list_pacing_profiles(self) -> List[Dict[str, Any]]:
        """Returns the available attention-retention pacing profiles."""
        return list(PACING_PROFILES.values())

    def get_pacing_profile(self, profile_id: Optional[str]) -> Dict[str, Any]:
        """Resolves a pacing profile with fallback to Natural Storytelling."""
        pid = (profile_id or "storytelling").lower().strip()
        if pid in PACING_PROFILES:
            return PACING_PROFILES[pid]
        if pid in ["suspenseful", "horror"]:
            return PACING_PROFILES["suspense"]
        if pid in ["fast-paced", "brainrot"]:
            return PACING_PROFILES["high_energy"]
        return PACING_PROFILES["storytelling"]

    def get_voice_for_niche(self, niche: str) -> VoicePreset:
        niche_lower = niche.lower().strip()
        for v in VOICE_CATALOG.values():
            if v.niche_recommendation == niche_lower:
                return v
        return VOICE_CATALOG["andrew"]

    async def generate_speech_clip(
        self,
        text: str,
        output_path: Path,
        voice_id: Optional[str] = None,
        style: str = "storytelling",
    ) -> Dict[str, Any]:
        """Synthesizes a single text segment to audio with word-level subtitles."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        voice_preset = VOICE_CATALOG.get(voice_id or "andrew", VOICE_CATALOG["andrew"])
        style_config = STYLE_RATE_PITCH.get(style, STYLE_RATE_PITCH["storytelling"])
        processed_text = preprocess_narration_for_speech(text)

        # 1. Check if Kokoro local voice is explicitly chosen
        is_kokoro_voice = voice_preset.edge_voice.startswith(("am_", "af_", "bm_", "bf_"))
        kokoro_provider = self.manager.get_provider("kokoro_tts")

        if is_kokoro_voice and kokoro_provider and kokoro_provider.is_configured():
            try:
                wav_path = output_path.with_suffix(".wav")
                res = await kokoro_provider.generate_speech(
                    text=processed_text,
                    output_audio_path=wav_path,
                    voice=voice_preset.edge_voice,
                )
                res["provider"] = "kokoro_tts"
                return res
            except Exception as e:
                logger.warning(f"Kokoro TTS generation failed ({e}), trying fallback.")

        # 2. Try Cloud-First Voiceover Provider (Edge TTS)
        active_provider = self.manager.get_active_provider(Capability.VOICEOVER)

        if isinstance(active_provider, EdgeTTSProvider) and not is_kokoro_voice:
            try:
                res = await active_provider.generate_speech(
                    text=processed_text,
                    output_audio_path=output_path,
                    voice=voice_preset.edge_voice,
                    rate=style_config["rate"],
                    pitch=style_config["pitch"],
                )
                # Calculate duration from word timings or file size
                timings = res.get("word_timings", [])
                if timings:
                    last_word = timings[-1]
                    duration = last_word.get("end_sec") or ((last_word.get("offset_ms", 0) + last_word.get("duration_ms", 0)) / 1000.0)
                else:
                    duration = max(len(text.split()) * 0.35, 1.5)

                res["duration"] = round(duration, 2)
                res["provider"] = active_provider.provider_id
                return res
            except Exception as exc:
                logger.warning(f"EdgeTTS failed ({exc}), falling back to local TTS.")

        # 3. Fallback to Kokoro Local TTS
        if kokoro_provider and kokoro_provider.is_configured():
            try:
                wav_path = output_path.with_suffix(".wav")
                res = await kokoro_provider.generate_speech(
                    text=processed_text,
                    output_audio_path=wav_path,
                    voice="am_adam",
                )
                res["provider"] = "kokoro_tts"
                return res
            except Exception as ex:
                logger.warning(f"Local Kokoro fallback failed ({ex}), falling back to synthesizer.")

        # 4. Final Fallback to Local Audio Generator (synthetic tone)
        local_provider: LocalVoiceoverFallbackProvider = self.manager.get_provider("local_audio_fallback") # type: ignore
        estimated_duration = max(len(text.split()) * 0.4, 2.0)
        wav_path = output_path.with_suffix(".wav")
        res = local_provider.generate_narration_audio(estimated_duration, wav_path)
        res["duration"] = round(estimated_duration, 2)
        res["word_timings"] = []
        res["srt_subtitles"] = ""
        return res

    async def generate_script_voiceover(
        self,
        script_data: Dict[str, Any],
        voice_id: Optional[str] = None,
        style: Optional[str] = None,
        pacing_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generates scene-by-scene audio and a unified master track for a full script."""
        script_id = script_data.get("id", "draft")
        niche = script_data.get("niche", "horror")
        
        # Resolve pacing profile and voice configuration
        profile_key = pacing_profile or style or script_data.get("pacing_profile") or script_data.get("style", "storytelling")
        profile_cfg = self.get_pacing_profile(profile_key)
        narration_style = profile_cfg["id"]

        if voice_id and voice_id in VOICE_CATALOG:
            chosen_voice = VOICE_CATALOG[voice_id]
        elif profile_cfg.get("voice_id") and profile_cfg["voice_id"] in VOICE_CATALOG:
            chosen_voice = VOICE_CATALOG[profile_cfg["voice_id"]]
        else:
            chosen_voice = self.get_voice_for_niche(niche)

        script_audio_dir = self.storage_dir / script_id
        script_audio_dir.mkdir(parents=True, exist_ok=True)

        scenes = script_data.get("scenes", [])
        hook_text = script_data.get("hook", "")
        cta_text = script_data.get("cta", "")

        scene_results: List[Dict[str, Any]] = []
        total_duration = 0.0

        # 1. Synthesize Hook Scene
        hook_path = script_audio_dir / "scene_0_hook.mp3"
        hook_res = await self.generate_speech_clip(
            text=hook_text,
            output_path=hook_path,
            voice_id=chosen_voice.id,
            style=narration_style,
        )
        hook_res["scene"] = 0
        hook_res["type"] = "hook"
        hook_res["narration"] = hook_text
        scene_results.append(hook_res)
        total_duration += hook_res.get("duration", 2.0)

        # 2. Synthesize Narrative Scenes
        for sc in scenes:
            scene_idx = sc.get("scene", 1)
            scene_text = sc.get("narration", "")
            sc_path = script_audio_dir / f"scene_{scene_idx}.mp3"

            sc_res = await self.generate_speech_clip(
                text=scene_text,
                output_path=sc_path,
                voice_id=chosen_voice.id,
                style=narration_style,
            )
            sc_res["scene"] = scene_idx
            sc_res["type"] = "scene"
            sc_res["narration"] = scene_text
            scene_results.append(sc_res)
            total_duration += sc_res.get("duration", 2.5)

        # 3. Synthesize CTA Outro (if non-empty)
        if cta_text and cta_text.strip():
            cta_idx = len(scenes) + 1
            cta_path = script_audio_dir / f"scene_{cta_idx}_cta.mp3"
            cta_res = await self.generate_speech_clip(
                text=cta_text,
                output_path=cta_path,
                voice_id=chosen_voice.id,
                style=narration_style,
            )
            cta_res["scene"] = cta_idx
            cta_res["type"] = "cta"
            cta_res["narration"] = cta_text
            scene_results.append(cta_res)
            total_duration += cta_res.get("duration", 2.0)

        # 4. Generate Master Full Narration Track
        full_narration_text = f"{hook_text} " + " ".join([s.get("narration", "") for s in scenes]) + f" {cta_text}"
        master_audio_path = script_audio_dir / "master_voiceover.mp3"

        master_res = await self.generate_speech_clip(
            text=full_narration_text,
            output_path=master_audio_path,
            voice_id=chosen_voice.id,
            style=narration_style,
        )

        return {
            "script_id": script_id,
            "voice": chosen_voice.id,
            "voice_name": chosen_voice.name,
            "style": narration_style,
            "pacing_profile": narration_style,
            "rate": profile_cfg.get("rate", "+0%"),
            "pitch": profile_cfg.get("pitch", "+0Hz"),
            "target_wpm": profile_cfg.get("target_wpm", 160),
            "total_duration": round(total_duration, 2),
            "master_audio_path": str(master_audio_path),
            "master_duration": master_res.get("duration", total_duration),
            "master_word_timings": master_res.get("word_timings", []),
            "master_words": master_res.get("word_timings", []),
            "scenes": scene_results,
            "srt_subtitles": master_res.get("srt_subtitles", ""),
            "total_scenes": len(scene_results),
        }


# Singleton engine instance
_GLOBAL_VOICEOVER_ENGINE: Optional[VoiceoverEngine] = None


def get_voiceover_engine() -> VoiceoverEngine:
    global _GLOBAL_VOICEOVER_ENGINE
    if _GLOBAL_VOICEOVER_ENGINE is None:
        _GLOBAL_VOICEOVER_ENGINE = VoiceoverEngine()
    return _GLOBAL_VOICEOVER_ENGINE
