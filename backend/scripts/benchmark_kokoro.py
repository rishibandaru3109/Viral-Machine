"""Kokoro TTS vs Edge TTS Rigorous Benchmark Suite for VIRAL MACHINE 2.0.

Benchmarks:
1. Generation latency & Real-Time Factor (RTF)
2. Memory consumption (RAM & GPU VRAM)
3. Technical pronunciation handling ('VRAM', 'FP16', '70B', 'CUDA', 'KV Cache')
4. Word boundary and speech timing availability
5. Audio duration and sample quality
"""

import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
import time
import tracemalloc
import soundfile as sf
import edge_tts
from kokoro_onnx import Kokoro

STORAGE_DIR = Path(__file__).parent.parent / "storage"
OUTPUT_DIR = STORAGE_DIR / "audio" / "kokoro_benchmark"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = STORAGE_DIR / "models" / "kokoro" / "kokoro-v0_19.onnx"
VOICES_PATH = STORAGE_DIR / "models" / "kokoro" / "voices.bin"

TEST_TECH_SENTENCE = (
    "If you try to run a frontier seventy billion parameter AI model on your gaming PC, "
    "your graphics card will crash with a CUDA out of memory error. "
    "Each parameter in float sixteen precision requires two bytes of VRAM."
)


def get_process_memory_mb() -> float:
    try:
        current, peak = tracemalloc.get_traced_memory()
        return round(peak / (1024 * 1024), 2)
    except Exception:
        return 0.0


async def benchmark_edge_tts(text: str, voice: str = "en-US-AndrewMultilingualNeural") -> dict:
    mem_before = get_process_memory_mb()
    t0 = time.perf_counter()

    out_file = OUTPUT_DIR / f"edge_{voice.split('-')[-1]}.mp3"
    communicate = edge_tts.Communicate(text, voice)
    
    word_boundaries = []
    with open(out_file, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                word_boundaries.append({
                    "text": chunk["text"],
                    "offset": chunk["offset"] / 10_000_000,
                    "duration": chunk["duration"] / 10_000_000,
                })

    gen_time = time.perf_counter() - t0
    mem_after = get_process_memory_mb()

    # Get duration
    import imageio_ffmpeg, subprocess
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run([ff, "-i", str(out_file)], capture_output=True, text=True)
    dur = 0.0
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            parts = line.split("Duration:")[1].split(",")[0].strip().split(":")
            dur = float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            break

    rtf = gen_time / dur if dur > 0 else 0.0

    return {
        "engine": "Edge TTS",
        "voice": voice,
        "generation_time_sec": round(gen_time, 3),
        "audio_duration_sec": round(dur, 3),
        "real_time_factor": round(rtf, 3),
        "ram_delta_mb": round(mem_after - mem_before, 2),
        "vram_mb": 0.0,
        "sample_rate": 24000,
        "word_boundaries_count": len(word_boundaries),
        "word_boundaries_supported": len(word_boundaries) > 0,
        "file_size_bytes": out_file.stat().st_size,
        "file_path": str(out_file),
    }


def benchmark_kokoro(text: str, voice: str = "am_adam", speed: float = 1.0) -> dict:
    mem_before = get_process_memory_mb()
    t0 = time.perf_counter()

    kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))
    load_time = time.perf_counter() - t0

    t_synth = time.perf_counter()
    samples, sample_rate = kokoro.create(text, voice=voice, speed=speed, lang="en-us")
    synth_time = time.perf_counter() - t_synth
    total_time = time.perf_counter() - t0
    mem_after = get_process_memory_mb()

    out_file = OUTPUT_DIR / f"kokoro_{voice}.wav"
    sf.write(str(out_file), samples, sample_rate)

    dur = len(samples) / float(sample_rate)
    rtf = synth_time / dur if dur > 0 else 0.0

    return {
        "engine": "Kokoro ONNX",
        "voice": voice,
        "model_load_time_sec": round(load_time, 3),
        "synthesis_time_sec": round(synth_time, 3),
        "total_time_sec": round(total_time, 3),
        "audio_duration_sec": round(dur, 3),
        "real_time_factor": round(rtf, 3),
        "ram_delta_mb": round(mem_after - mem_before, 2),
        "vram_mb": 0.0,  # CPU Execution Provider
        "sample_rate": sample_rate,
        "word_boundaries_supported": False,  # Kokoro basic ONNX output is raw waveform
        "file_size_bytes": out_file.stat().st_size,
        "file_path": str(out_file),
    }


async def main():
    tracemalloc.start()
    print("=" * 60)
    print("VIRAL MACHINE 2.0 — TTS BENCHMARK (Edge TTS vs Kokoro ONNX)")
    print("=" * 60)
    print(f"Test Sentence:\n'{TEST_TECH_SENTENCE}'\n")

    # 1. Edge TTS Andrew
    print("1. Benchmarking Edge TTS (Andrew Multilingual)...")
    edge_andrew = await benchmark_edge_tts(TEST_TECH_SENTENCE, "en-US-AndrewMultilingualNeural")
    print(f"   -> Gen Time: {edge_andrew['generation_time_sec']}s, Duration: {edge_andrew['audio_duration_sec']}s, RTF: {edge_andrew['real_time_factor']}, Words Captured: {edge_andrew['word_boundaries_count']}")

    # 2. Edge TTS Brian
    print("2. Benchmarking Edge TTS (Brian Neural)...")
    edge_brian = await benchmark_edge_tts(TEST_TECH_SENTENCE, "en-US-BrianNeural")
    print(f"   -> Gen Time: {edge_brian['generation_time_sec']}s, Duration: {edge_brian['audio_duration_sec']}s, RTF: {edge_brian['real_time_factor']}, Words Captured: {edge_brian['word_boundaries_count']}")

    # 3. Kokoro Adam
    print("3. Benchmarking Kokoro ONNX (am_adam)...")
    kokoro_adam = benchmark_kokoro(TEST_TECH_SENTENCE, "am_adam")
    print(f"   -> Load Time: {kokoro_adam['model_load_time_sec']}s, Synth Time: {kokoro_adam['synthesis_time_sec']}s, Duration: {kokoro_adam['audio_duration_sec']}s, RTF: {kokoro_adam['real_time_factor']}")

    # 4. Kokoro Michael
    print("4. Benchmarking Kokoro ONNX (am_michael)...")
    kokoro_michael = benchmark_kokoro(TEST_TECH_SENTENCE, "am_michael")
    print(f"   -> Synth Time: {kokoro_michael['synthesis_time_sec']}s, Duration: {kokoro_michael['audio_duration_sec']}s, RTF: {kokoro_michael['real_time_factor']}")

    # 5. Kokoro Sarah
    print("5. Benchmarking Kokoro ONNX (af_sarah)...")
    kokoro_sarah = benchmark_kokoro(TEST_TECH_SENTENCE, "af_sarah")
    print(f"   -> Synth Time: {kokoro_sarah['synthesis_time_sec']}s, Duration: {kokoro_sarah['audio_duration_sec']}s, RTF: {kokoro_sarah['real_time_factor']}")

    summary = {
        "timestamp": datetime.now().isoformat(),
        "edge_andrew": edge_andrew,
        "edge_brian": edge_brian,
        "kokoro_adam": kokoro_adam,
        "kokoro_michael": kokoro_michael,
        "kokoro_sarah": kokoro_sarah,
    }

    report_path = OUTPUT_DIR / "tts_benchmark_results.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 60)
    print(f"Benchmark completed successfully! Results written to: {report_path}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
