"""Procedural Royalty-Free Background Music Synthesizer for VIRAL MACHINE 0.2.0.

Vectorized with NumPy for instant (<0.1s) generation of ambient audio loops
tailored to each content niche with zero copyright and 100% offline reliability.
"""

from pathlib import Path
from typing import Dict
import numpy as np
import wave


def generate_ambient_track(niche: str, duration_seconds: float, output_path: Path) -> Path:
    """Generates an ambient musical backdrop tailored to the niche in milliseconds."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 44100
    num_samples = int(duration_seconds * sample_rate)
    t = np.linspace(0, duration_seconds, num_samples, endpoint=False)

    niche_lower = niche.lower()
    if "horror" in niche_lower:
        base_freqs = [55.0, 82.4, 110.0]  # Dark minor drone
        mod_rate = 0.2
        volume = 0.12
    elif "drama" in niche_lower:
        base_freqs = [130.8, 164.8, 196.0]  # Warm chord swell
        mod_rate = 0.35
        volume = 0.14
    elif "brainrot" in niche_lower:
        base_freqs = [146.8, 220.0, 293.6]  # Energetic pulse
        mod_rate = 1.8
        volume = 0.15
    else:  # Facts / Documentary
        base_freqs = [110.0, 146.8, 220.0]  # Mystery pulse
        mod_rate = 0.6
        volume = 0.13

    left = np.zeros(num_samples, dtype=np.float32)
    right = np.zeros(num_samples, dtype=np.float32)

    for idx, freq in enumerate(base_freqs):
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * mod_rate * t + idx * 0.7)
        tone = np.sin(2 * np.pi * freq * t)
        left += tone * lfo * (0.8 + 0.2 * np.sin(t * 0.4))
        right += tone * lfo * (0.8 + 0.2 * np.cos(t * 0.4))

    left = np.clip(left * 32767 * volume / len(base_freqs), -32767, 32767).astype(np.int16)
    right = np.clip(right * 32767 * volume / len(base_freqs), -32767, 32767).astype(np.int16)

    # Interleave left and right for stereo
    stereo = np.empty((num_samples * 2,), dtype=np.int16)
    stereo[0::2] = left
    stereo[1::2] = right

    with wave.open(str(output_path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(stereo.tobytes())

    return output_path


def ensure_ambient_library(storage_dir: Path) -> Dict[str, Path]:
    """Pre-generates ambient loops for all niches."""
    music_dir = storage_dir / "music"
    music_dir.mkdir(parents=True, exist_ok=True)
    tracks = {}
    for niche in ["horror", "drama", "brainrot", "facts"]:
        track_path = music_dir / f"{niche}_ambient.wav"
        if not track_path.exists() or track_path.stat().st_size < 1000:
            generate_ambient_track(niche, 60.0, track_path)
        tracks[niche] = track_path
    return tracks
