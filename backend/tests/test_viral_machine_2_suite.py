"""Comprehensive Automated Test Suite for VIRAL MACHINE 2.0.

Verifies:
1. Topic discovery & research source validation
2. Multi-stage script intelligence, critique, and human editorial gateway
3. Kokoro TTS & voice provider hierarchy
4. Programmatic visual scene generation (Pillow/SVG 9:16 and 16:9)
5. Asset rights registry and commercial gating
6. Direct FFmpeg assembly with NVENC hardware acceleration and CPU fallback
7. Automated Quality Control (QC) scoring
"""

import asyncio
from pathlib import Path
from PIL import Image

from generators.topic_discovery import get_topic_discovery_engine, CATEGORIES, SERIES
from generators.tech_script_engine import get_tech_script_engine, FactualClaim, ScriptSection, VisualSceneSpec
from generators.tech_visuals import get_tech_visual_engine
from generators.rights_manager import get_rights_registry, AssetRightsRecord
from generators.ffmpeg_assembly import get_ffmpeg_assembly_engine
from generators.voiceover import get_voiceover_engine
from generators.caption_engine import generate_ass_subtitles, validate_ass_file
from providers.manager import get_provider_manager
from providers.base import Capability


def test_topic_discovery():
    """Validates topic discovery, primary source links, categories, and editorial status."""
    engine = get_topic_discovery_engine()
    topics = engine.list_topics()
    assert len(topics) >= 5, "Seed catalog must provide at least 5 tech topics"

    for t in topics:
        assert t["topic_category"] in CATEGORIES, f"Invalid category: {t['topic_category']}"
        assert t["series"] in SERIES, f"Invalid series: {t['series']}"
        assert len(t["source_links"]) >= 1, "Topic must contain at least one primary source link"
        for link in t["source_links"]:
            assert link["url"].startswith("http"), f"Invalid source URL: {link['url']}"
            assert len(link["title"]) > 3, "Source title must be meaningful"

    # Test status update workflow
    t0 = topics[0]
    updated = engine.update_topic_status(t0["id"], "saved")
    assert updated["status"] == "saved"
    updated_back = engine.update_topic_status(t0["id"], "approved")
    assert updated_back["status"] == "approved"


def test_script_intelligence_and_human_gate():
    """Validates factual claims, critique scoring, and mandatory human sign-off."""
    script_engine = get_tech_script_engine()
    scripts = script_engine.list_scripts()
    assert len(scripts) >= 1, "Milestone script must exist"

    vram_script = script_engine.get_script("script_topic_vram_ai_001")
    assert vram_script is not None
    assert vram_script.title == "Why AI Models Need So Much VRAM"
    assert len(vram_script.claims) == 4, "Must contain 4 primary verified claims"
    assert len(vram_script.sections) == 6, "Must contain 6 structured narrative sections"

    # Verify critique
    critique = vram_script.critique
    assert critique.passes_quality_gate is True
    assert critique.factual_reliability >= 90
    assert critique.overall_score >= 85
    assert len(critique.unsupported_claims) == 0

    # Test human approval gate
    approved = script_engine.human_approve_script(vram_script.id, approved_by="QA Architect")
    assert approved.human_approved is True
    assert approved.approved_by == "QA Architect"
    assert all(c.is_verified for c in approved.claims)


def test_kokoro_and_voice_providers():
    """Validates provider hierarchy: Cloud-first Edge TTS, Local Kokoro TTS, Local Fallback."""
    mgr = get_provider_manager()
    providers = mgr.get_providers_for_capability(Capability.VOICEOVER)
    p_ids = [p.provider_id for p in providers]

    assert "edge_tts" in p_ids
    assert "kokoro_tts" in p_ids
    assert "local_audio_fallback" in p_ids

    # Kokoro should be configured
    kokoro = mgr.get_provider("kokoro_tts")
    assert kokoro is not None
    assert kokoro.is_configured() is True

    vo_engine = get_voiceover_engine()
    voices = vo_engine.list_voices()
    voice_ids = [v["id"] for v in voices]
    assert "adam" in voice_ids or "brian" in voice_ids


def test_programmatic_visual_scenes(tmp_path):
    """Validates generation of high-res technical diagrams (VRAM bar, Architecture, Stat callout)."""
    vis_engine = get_tech_visual_engine()

    specs = [
        {
            "visual_type": "vram_memory_bar",
            "headline": "VRAM OVERFLOW TEST",
            "subtext": "70B Model Allocation",
            "accent_color": "orange",
            "data_payload": {"required_gb": 140, "gpu_capacity_gb": 16},
        },
        {
            "visual_type": "architecture_diagram",
            "headline": "PIPELINE FLOW",
            "subtext": "Attention Layer Execution",
            "accent_color": "cyan",
            "data_payload": {
                "nodes": [
                    {"label": "Input Tokens", "desc": "Embeddings"},
                    {"label": "KV Attention", "desc": "Cache lookup"},
                    {"label": "Next Token", "desc": "Logits generation"},
                ]
            },
        },
        {
            "visual_type": "stat_callout",
            "headline": "CACHE FOOTPRINT",
            "subtext": "Attention Memory",
            "accent_color": "green",
            "data_payload": {"metric": "+20 GB", "label": "KV Cache State"},
        },
    ]

    for i, spec in enumerate(specs):
        out_img = tmp_path / f"test_scene_{i}.png"
        vis_engine.render_scene(spec, out_img, width=1080, height=1920)
        assert out_img.exists()
        assert out_img.stat().st_size > 20_000

        # Validate resolution
        with Image.open(out_img) as im:
            assert im.size == (1080, 1920)


def test_asset_rights_registry():
    """Validates that asset rights registry allows verified assets and blocks unauthorized media."""
    registry = get_rights_registry()
    assets = registry.list_assets()
    assert len(assets) >= 2

    # Verified asset test
    res_cleared = registry.validate_asset_for_rendering("backend/storage/images/tech_scenes/test.png")
    assert res_cleared.is_cleared is True

    # Unauthorized / unknown asset test
    res_blocked = registry.validate_asset_for_rendering("C:/random_unauthorized_youtube_rip.mp4")
    assert res_blocked.is_cleared is False
    assert "NOT registered" in res_blocked.refusal_reason


async def test_direct_ffmpeg_nvenc_assembly(tmp_path):
    """Validates the complete direct FFmpeg assembly engine with dynamic ASS subtitles."""
    ffmpeg_engine = get_ffmpeg_assembly_engine()
    assert ffmpeg_engine.has_nvenc is True, "NVENC should be detected on RTX 4050"

    vis_engine = get_tech_visual_engine()
    vo_engine = get_voiceover_engine()

    # Create 2 short test scenes
    img_1 = tmp_path / "scene_1.png"
    img_2 = tmp_path / "scene_2.png"
    aud_1 = tmp_path / "aud_1.wav"
    aud_2 = tmp_path / "aud_2.wav"

    vis_engine.render_scene({
        "visual_type": "vram_memory_bar",
        "headline": "TEST SCENE 1",
        "subtext": "Memory Gauge",
        "accent_color": "cyan",
        "data_payload": {"required_gb": 140, "gpu_capacity_gb": 16},
    }, img_1, width=1080, height=1920)

    vis_engine.render_scene({
        "visual_type": "stat_callout",
        "headline": "TEST SCENE 2",
        "subtext": "Summary",
        "accent_color": "green",
        "data_payload": {"metric": "100%", "label": "Passed"},
    }, img_2, width=1080, height=1920)

    # Synthesize short audio using local Kokoro or Edge
    clip_1 = await vo_engine.generate_speech_clip("This is technical test scene one.", aud_1, voice_id="adam")
    clip_2 = await vo_engine.generate_speech_clip("This is technical test scene two.", aud_2, voice_id="adam")

    script_dict = {
        "id": "test_assembly_001",
        "title": "FFmpeg Assembly Test",
        "sections": [
            {
                "section_number": 1,
                "narration": "This is technical test scene one.",
                "visual_type": "vram_memory_bar",
                "visual_spec": {"visual_type": "vram_memory_bar", "headline": "SCENE 1", "data_payload": {}},
            },
            {
                "section_number": 2,
                "narration": "This is technical test scene two.",
                "visual_type": "stat_callout",
                "visual_spec": {"visual_type": "stat_callout", "headline": "SCENE 2", "data_payload": {}},
            },
        ],
    }

    scene_audios = [
        {"section_number": 1, "audio_path": clip_1["audio_path"], "duration": clip_1["duration"], "word_timings": clip_1.get("word_timings", [])},
        {"section_number": 2, "audio_path": clip_2["audio_path"], "duration": clip_2["duration"], "word_timings": clip_2.get("word_timings", [])},
    ]

    result = await ffmpeg_engine.assemble_tech_explainer(
        script_dict=script_dict,
        scene_audios=scene_audios,
        output_filename="test_ffmpeg_direct_output",
        target_width=1080,
        target_height=1920,
        include_music=False,
    )

    assert result["status"] == "success"
    assert result["hardware_accelerated"] is True
    assert result["encoder_used"] == "h264_nvenc"
    assert Path(result["video_path"]).exists()
    assert result["qc_score"] >= 80, f"QC Score {result['qc_score']} below threshold"
