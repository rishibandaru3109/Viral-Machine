import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from generators.qc import get_qc_engine

def test_qc():
    print("=== STARTING QUALITY CONTROL (QC) ENGINE TEST ===")
    qc = get_qc_engine()
    storage_dir = backend_dir / "storage"
    video_path = storage_dir / "videos" / "test_complete_viral_video.mp4"

    assert video_path.exists(), f"Sample video {video_path} does not exist"

    sample_script = {
        "title": "Quantum Paradox Mystery",
        "hook": "Reality is not what you see.",
        "scenes": [
            {"scene_number": 1, "narration": "What if quantum computers reveal another dimension?"},
            {"scene_number": 2, "narration": "Scientists at MIT observed particles teleporting."}
        ],
        "cta": "Follow for more reality-bending science."
    }

    report = qc.inspect_video(
        video_path=video_path,
        script_data=sample_script,
        expected_width=1080,
        expected_height=1920
    )

    print("QC Report Status:", report["status"])
    print("QC Score:", report["score"])
    print("QC Summary:", report["summary"])
    print("QC Checks:", report["checks"])
    print("QC Metrics:", report["metrics"])

    assert report["passed"] is True, f"QC inspection failed: {report['errors']}"
    assert report["score"] == 100
    assert report["checks"]["video_stream"] is True
    assert report["checks"]["audio_stream"] is True
    assert report["checks"]["file_integrity"] is True
    print("✓ High-fidelity video passed all quality gates!")

    # Test negative case: empty file or broken script
    broken_script = {"title": "X", "hook": "bad", "scenes": []}
    broken_report = qc.inspect_video(
        video_path=video_path,
        script_data=broken_script
    )
    assert broken_report["passed"] is False
    assert len(broken_report["errors"]) > 0
    print(f"✓ Broken script caught correctly: {broken_report['errors']}")

    print("=== ALL QUALITY CONTROL ENGINE TESTS PASSED! ===")

if __name__ == "__main__":
    test_qc()
