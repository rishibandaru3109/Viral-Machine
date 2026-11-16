import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_queue_and_analytics():
    print("=== STARTING QUEUE, AUTOMATION & ANALYTICS TEST ===")

    # 1. Test Health endpoint with new modules
    print("\n1. Testing GET /api/health...")
    res = client.get("/api/health")
    assert res.status_code == 200
    h_data = res.json()
    assert h_data["production_queue"] == "active"
    assert h_data["quality_control"] == "active"
    print("   [OK] Health report confirms queue and QC active.")

    # 2. Test Batch Content Generation
    print("\n2. Testing POST /api/content/batch-generate...")
    res = client.post("/api/content/batch-generate", json={
        "niche": "paradoxes",
        "count": 2,
        "auto_enqueue": False
    })
    assert res.status_code == 200
    batch_data = res.json()
    assert batch_data["count"] == 2
    assert len(batch_data["scripts"]) == 2
    sample_script = batch_data["scripts"][0]
    print(f"   [OK] Batch generated 2 scripts for '{batch_data['niche']}'.")
    print(f"   [OK] Sample Title: {sample_script['title']}")
    print(f"   [OK] Sample Hook: {sample_script['hook']}")
    print(f"   [OK] Sample Scenes Count: {len(sample_script['scenes'])}")

    # 3. Test Queue Enqueue Endpoint
    print("\n3. Testing POST /api/queue/enqueue...")
    res = client.post("/api/queue/enqueue", json={
        "script": sample_script,
        "voice_id": "jenny",
        "style": "documentary",
        "include_music": True,
        "resolution_preset": "fast_preview"
    })
    assert res.status_code == 200
    q_data = res.json()
    job = q_data["job"]
    job_id = job["id"]
    print(f"   [OK] Successfully enqueued job {job_id} ('{job['title']}'). Status: {job['status']}")

    # 4. Test Queue Summary
    print("\n4. Testing GET /api/queue/summary...")
    res = client.get("/api/queue/summary")
    assert res.status_code == 200
    q_summary = res.json()
    assert "queue_counts" in q_summary
    print(f"   [OK] Queue Summary: {q_summary['queue_counts']}")

    # 5. Test Queue List
    print("\n5. Testing GET /api/queue/list...")
    res = client.get("/api/queue/list")
    assert res.status_code == 200
    q_list = res.json()
    assert any(j["id"] == job_id for j in q_list["jobs"])
    print(f"   [OK] Found job {job_id} in queue listing ({q_list['total']} total jobs).")

    # 6. Test Queue Job Retrieval
    print(f"\n6. Testing GET /api/queue/{job_id}...")
    res = client.get(f"/api/queue/{job_id}")
    assert res.status_code == 200
    assert res.json()["id"] == job_id
    print("   [OK] Retrieved specific job record successfully.")

    # 7. Test Cancel Job
    print(f"\n7. Testing POST /api/queue/{job_id}/cancel...")
    # If the job is pending, cancel it
    res = client.post(f"/api/queue/{job_id}/cancel")
    if res.status_code == 200:
        print(f"   [OK] Job {job_id} cancelled.")
    else:
        # Job might already be running or completed by worker
        print(f"   [INFO] Cancel response: {res.status_code} ({res.text})")

    # 8. Test Retry Job
    print(f"\n8. Testing POST /api/queue/{job_id}/retry...")
    res = client.post(f"/api/queue/{job_id}/retry")
    if res.status_code == 200:
        print(f"   [OK] Job {job_id} reset to pending.")
    else:
        print(f"   [INFO] Retry response: {res.status_code} ({res.text})")

    # 9. Test Production Operational Analytics
    print("\n9. Testing GET /api/analytics/production...")
    res = client.get("/api/analytics/production")
    assert res.status_code == 200
    analytics = res.json()
    assert "production" in analytics
    assert "queue" in analytics
    assert "providers" in analytics
    assert "storage" in analytics
    assert analytics["providers"]["strict_zero_cost_enforced"] is True
    assert analytics["providers"]["total_cost_inr"] == 0.0
    print(f"   [OK] Production metrics: {analytics['production']}")
    print(f"   [OK] Zero-spend verified: ₹{analytics['providers']['total_cost_inr']}")
    print(f"   [OK] Total storage bytes: {analytics['storage']['total_bytes']:,} bytes")

    # 10. Test Dashboard Sync
    print("\n10. Testing GET /api/dashboard...")
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    dash = res.json()
    print(f"   [OK] Dashboard videos created: {dash['videos_created']}")
    print(f"   [OK] Dashboard videos queued: {dash['videos_queued']}")

    print("\n=== ALL QUEUE, AUTOMATION & ANALYTICS TESTS PASSED! ===")

if __name__ == "__main__":
    test_queue_and_analytics()
