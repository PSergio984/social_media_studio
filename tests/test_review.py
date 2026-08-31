"""Probe 3 — only approved variants can be scheduled, 4xx STATUS"""
from datetime import datetime, timezone, timedelta

def test_unapproved_schedule_refused(client):
    r = client.post("/posts", json={"markdown": "Hello"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    draft_id = r.json()[0]["id"]  # draft
    # Try to schedule draft → 400 STATUS
    scheduled = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    r = client.post("/slots", json={"variantId": draft_id, "scheduledAt": scheduled})
    assert r.status_code == 400
    assert r.json()["detail"]["violatedRule"] == "STATUS"
    # Approve then schedule → 201
    r = client.patch(f"/variants/{draft_id}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    r = client.post("/slots", json={"variantId": draft_id, "scheduledAt": scheduled})
    assert r.status_code == 201
    assert r.json()["status"] == "pending"

def test_rejected_cannot_be_scheduled(client):
    r = client.post("/posts", json={"markdown": "Hello"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    draft_id = r.json()[0]["id"]
    r = client.patch(f"/variants/{draft_id}/reject")
    assert r.status_code == 200
    scheduled = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    r = client.post("/slots", json={"variantId": draft_id, "scheduledAt": scheduled})
    assert r.status_code == 400
    assert r.json()["detail"]["violatedRule"] == "STATUS"
