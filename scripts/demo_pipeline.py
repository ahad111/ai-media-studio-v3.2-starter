#!/usr/bin/env python
"""Demo pipeline — runs THE LAST STALLION through all stages.

Usage:
    python scripts/demo_pipeline.py

Requires: API server running at localhost:8000
    python -m uvicorn media_studio.api_v2:app --host 127.0.0.1 --port 8000
"""
import json
import sys
import time

try:
    import httpx
except ImportError:
    print("Need httpx: python -m pip install httpx")
    sys.exit(1)

BASE = "http://127.0.0.1:8000"


def main():
    client = httpx.Client(base_url=BASE, timeout=30)

    # Health check
    r = client.get("/health")
    if r.status_code != 200:
        print("API not running. Start with:")
        print("  python -m uvicorn media_studio.api_v2:app --host 127.0.0.1 --port 8000")
        return
    print(f"API: {r.json()['status']} (mode: {r.json()['mode']})")

    # Login
    r = client.post("/api/v2/auth/login", json={
        "user_id": "owner", "tenant_id": "pilot", "role": "OWNER"
    })
    token = r.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"Auth: logged in as owner")

    # Register channel
    r = client.post("/api/v2/channels/register", json={
        "channel_id": "ch-stallion", "name": "THE LAST STALLION Channel"
    }, headers=headers)
    print(f"Channel: {r.json().get('status', 'exists')}")

    # Create pipeline
    r = client.post("/api/v2/pipeline/create", json={
        "channel_id": "ch-stallion", "topic": "THE LAST STALLION"
    }, headers=headers)
    run_id = r.json()["run_id"]
    print(f"Pipeline: {run_id}")

    # Walk through all 8 stages
    stages = ["TOPIC", "RESEARCH", "SCRIPT", "MEDIA", "ASSEMBLY", "QA", "EXPORT", "UPLOAD"]
    for stage in stages:
        r = client.post(f"/api/v2/pipeline/{run_id}/start",
                        json={"stage": stage}, headers=headers)
        time.sleep(0.1)
        r = client.post(f"/api/v2/pipeline/{run_id}/complete",
                        json={"stage": stage}, headers=headers)
        progress = client.get(f"/api/v2/pipeline/{run_id}/progress", headers=headers).json()
        bar = "=" * (progress["pct"] // 5) + " " * (20 - progress["pct"] // 5)
        print(f"  [{bar}] {progress['pct']:3d}% {stage}")

    # Check notifications
    r = client.get("/api/v2/notifications/summary", headers=headers)
    notifs = r.json()
    print(f"Notifications: {notifs['total']} total, {notifs['unread']} unread")

    # Verify audit chain
    r = client.get("/api/v2/audit/verify", headers=headers)
    audit = r.json()
    print(f"Audit: chain_valid={audit['chain_valid']}, entries={audit['count']}")

    # Generate thumbnails
    r = client.post("/api/v2/thumbnails/generate", json={
        "run_id": run_id, "title": "THE LAST STALLION",
        "description": "Wild stallion cinematic fiction"
    }, headers=headers)
    thumbs = r.json()
    print(f"Thumbnails: {len(thumbs['concepts'])} concepts")

    # Check config
    r = client.get("/api/v2/config", headers=headers)
    cfg = r.json()
    print(f"Config: budget={cfg['budget_mode']}, tts={cfg['tts_provider']}, "
          f"image={cfg['image_provider']}")

    # Policy health
    r = client.get("/api/v2/policy/health", headers=headers)
    policy = r.json()
    print(f"Policy: {policy['total_rules']} rules, stale={policy['has_critical_stale']}")

    print(f"\nPipeline {run_id} complete!")
    print(f"Dashboard: {BASE}/dashboard")
    print(f"API docs: {BASE}/docs")


if __name__ == "__main__":
    main()
