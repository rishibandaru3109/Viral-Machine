import asyncio
import json
import os
import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_e2e_api_flow():
    print("=== STARTING END-TO-END PIPELINE & API TEST ===")
    
    # 1. Test Provider Status
    print("\n1. Testing GET /api/providers/status...")
    res = client.get("/api/providers/status")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
    status_data = res.json()
    assert status_data["zero_cost_enforced"] is True
    print(f"   [OK] Zero-cost policy enforced: {status_data['zero_cost_enforced']}")
    print(f"   [OK] Active routes: {status_data['active_routes']}")
    assert len(status_data["providers"]) >= 5
    
    # 2. Test Available Voices
    print("\n2. Testing GET /api/video/voices...")
    res = client.get("/api/video/voices")
    assert res.status_code == 200
    voices_data = res.json()
    assert "voices" in voices_data
    voices = voices_data["voices"]
    assert len(voices) >= 7
    print(f"   [OK] Loaded {len(voices)} neural voices.")
    sample_voice = voices[0]["id"]
    print(f"   [OK] Sample voice: {sample_voice}")
    
    # 3. Test Voiceover Preview
    print("\n3. Testing POST /api/video/voiceover/preview...")
    res = client.post("/api/video/voiceover/preview", json={
        "voice_id": sample_voice,
        "text": "Viral Machine 0.2.0 is now live and fully operational."
    })
    assert res.status_code == 200
    preview_data = res.json()
    assert "audio_url" in preview_data
    print(f"   [OK] Voiceover preview generated: {preview_data['audio_url']}")
    
    # 4. Test Full Video Production Pipeline via API
    print("\n4. Testing POST /api/video/generate (Full Production Pipeline)...")
    test_request = {
        "script": {
            "niche": "facts",
            "title": "Quantum Reality Glitch",
            "hook": "Reality is not what you see.",
            "scenes": [
                {
                    "scene_number": 1,
                    "narration": "Reality is not what you see.",
                    "visual_description": "Hypnotic digital matrix code floating in dark void",
                    "duration_seconds": 3
                },
                {
                    "scene_number": 2,
                    "narration": "At the quantum scale, particles exist in multiple places simultaneously.",
                    "visual_description": "Glowing subatomic quantum particle wave interference pattern",
                    "duration_seconds": 4
                }
            ],
            "cta": "Double tap if you believe the universe is a simulation."
        },
        "voice_id": sample_voice,
        "style": "storytelling",
        "include_music": True,
        "music_volume": 0.12,
        "resolution_preset": "full_hd"
    }
    
    res = client.post("/api/video/generate", json=test_request)
    assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
    gen_result = res.json()
    assert gen_result["status"] == "completed"
    video_record = gen_result["video"]
    assert "video_id" in video_record
    assert "video_url" in video_record
    assert video_record["width"] == 1080
    assert video_record["height"] == 1920
    video_id = video_record["video_id"]
    print(f"   [OK] Video successfully produced! Video ID: {video_id}")
    print(f"   [OK] Resolution: {video_record['width']}x{video_record['height']}")
    print(f"   [OK] Duration: {video_record['duration_seconds']}s")
    print(f"   [OK] Video URL: {video_record['video_url']}")
    print(f"   [OK] File size: {video_record['file_size_bytes']} bytes")
    print(f"   [OK] Visual provider used: {video_record['metadata'].get('visual_provider')}")
    print(f"   [OK] Voice provider used: {video_record['metadata'].get('voice_provider')}")
    
    # Verify file physically exists on disk
    file_path = Path(video_record["file_path"])
    assert file_path.exists(), f"Generated MP4 file does not exist at {file_path}"
    assert file_path.stat().st_size > 50000, f"File size too small: {file_path.stat().st_size} bytes"
    print(f"   [OK] Verified physical MP4 on disk: {file_path.resolve()} ({file_path.stat().st_size:,} bytes)")
    
    # 5. Test Gallery Listing
    print("\n5. Testing GET /api/video/gallery...")
    res = client.get("/api/video/gallery")
    assert res.status_code == 200
    gallery_data = res.json()
    assert "videos" in gallery_data
    gallery = gallery_data["videos"]
    found = any(v["video_id"] == video_id or v.get("id") == video_id for v in gallery)
    assert found, f"Newly generated video {video_id} not found in gallery!"
    print(f"   [OK] Video found in gallery ({len(gallery)} total videos).")
    
    # 6. Test Video Deletion
    print(f"\n6. Testing DELETE /api/video/{video_id}...")
    res = client.delete(f"/api/video/{video_id}")
    assert res.status_code == 200
    del_data = res.json()
    assert del_data["deleted"] is True
    print(f"   [OK] Deleted video from registry and disk.")
    
    # 7. Test Dashboard Stats
    print("\n7. Testing GET /api/dashboard...")
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    analytics = res.json()
    print(f"   [OK] Videos created in dashboard: {analytics.get('videos_created')}")
    print(f"   [OK] Connected providers: {analytics.get('connected_providers')}")
    
    print("\n=== ALL END-TO-END PIPELINE & API TESTS PASSED! ===")

if __name__ == "__main__":
    test_e2e_api_flow()
