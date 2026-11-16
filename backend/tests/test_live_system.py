import time
import httpx

def run_live_tests():
    print("=== STARTING FULL LIVE SYSTEM VERIFICATION ===")
    
    with httpx.Client(timeout=60.0) as client:
        # 1. Test Backend Health
        print("\n1. Verifying Live Backend: GET http://127.0.0.1:8000/api/health...")
        res = client.get("http://127.0.0.1:8000/api/health")
        assert res.status_code == 200
        health = res.json()
        assert health["production_queue"] == "active"
        assert health["quality_control"] == "active"
        print("   [OK] Backend health:", health)

        # 2. Test Frontend Server
        print("\n2. Verifying Live Frontend: GET http://127.0.0.1:3000...")
        res = client.get("http://127.0.0.1:3000")
        assert res.status_code == 200
        assert "VIRAL MACHINE" in res.text or "text/html" in res.headers.get("content-type", "")
        print(f"   [OK] Frontend responsive ({len(res.text)} bytes HTML).")

        # 3. Test Dashboard Stats
        print("\n3. Verifying Live Dashboard: GET http://127.0.0.1:8000/api/dashboard...")
        res = client.get("http://127.0.0.1:8000/api/dashboard")
        assert res.status_code == 200
        dash = res.json()
        print(f"   [OK] Videos created: {dash['videos_created']}, Queued: {dash['videos_queued']}")

        # 4. Test Provider Manager Status
        print("\n4. Verifying Provider Status: GET http://127.0.0.1:8000/api/providers/status...")
        res = client.get("http://127.0.0.1:8000/api/providers/status")
        assert res.status_code == 200
        prov = res.json()
        assert prov["zero_cost_enforced"] is True
        print(f"   [OK] Active routes: {prov['active_routes']}")
        print(f"   [OK] Strict ₹0 policy confirmed: {prov['total_cost_inr']} INR")

        # 5. Test Batch Script Generator
        print("\n5. Testing Batch Generation: POST http://127.0.0.1:8000/api/content/batch-generate...")
        res = client.post("http://127.0.0.1:8000/api/content/batch-generate", json={
            "niche": "horror",
            "count": 1,
            "auto_enqueue": True
        })
        assert res.status_code == 200
        batch_res = res.json()
        assert batch_res["status"] == "success"
        assert len(batch_res["queued_jobs"]) == 1
        queued_job = batch_res["queued_jobs"][0]
        job_id = queued_job["id"]
        print(f"   [OK] Auto-enqueued batch job {job_id} ('{queued_job['title']}').")

        # 6. Monitor Background Queue Worker Execution
        print(f"\n6. Monitoring background rendering of job {job_id}...")
        max_wait_seconds = 60
        start_wait = time.time()
        final_status = "pending"

        while time.time() - start_wait < max_wait_seconds:
            res = client.get(f"http://127.0.0.1:8000/api/queue/{job_id}")
            if res.status_code == 200:
                job_data = res.json()
                status = job_data.get("status")
                stage = job_data.get("stage")
                progress = job_data.get("progress")
                msg = job_data.get("message")
                print(f"   -> [{round(time.time() - start_wait, 1)}s] Status: {status.upper()} | Stage: {stage} ({progress}%) | {msg}")
                if status in ["completed", "failed"]:
                    final_status = status
                    break
            time.sleep(2.5)

        assert final_status == "completed", f"Job did not complete successfully (ended in {final_status})"
        print(f"   [OK] Background worker completed job {job_id} successfully!")

        # 7. Check Video in Gallery Vault
        print("\n7. Verifying Gallery Vault: GET http://127.0.0.1:8000/api/video/gallery...")
        res = client.get("http://127.0.0.1:8000/api/video/gallery")
        assert res.status_code == 200
        gallery = res.json()
        assert gallery["total"] >= 1
        latest_video = gallery["videos"][0]
        print(f"   [OK] Latest video in gallery: {latest_video['title']} ({latest_video['filename']})")
        print(f"   [OK] Video duration: {latest_video.get('duration')}s, File size: {latest_video.get('file_size'):,} bytes")

        # 8. Check Operational Analytics
        print("\n8. Verifying Operational Analytics: GET http://127.0.0.1:8000/api/analytics/production...")
        res = client.get("http://127.0.0.1:8000/api/analytics/production")
        assert res.status_code == 200
        analytics = res.json()
        print(f"   [OK] Total videos created: {analytics['production']['total_videos_created']}")
        print(f"   [OK] Average generation time: {analytics['production']['average_generation_time_seconds']}s")
        print(f"   [OK] Storage consumption: {analytics['storage']['total_bytes']:,} bytes")
        print(f"   [OK] Total cost: ₹{analytics['providers']['total_cost_inr']}")

        print("\n=== ALL FULL LIVE SYSTEM VERIFICATION TESTS PASSED! ===")

if __name__ == "__main__":
    run_live_tests()
