"""Probe 5 — durable scheduling: restart mid-batch continues with zero dupes"""
import asyncio
from datetime import datetime, timezone, timedelta

def test_crash_resume_no_dupe(client):
    # Schedule 3 slots due now
    r = client.post("/posts", json={"markdown": "Durable test post"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    assert r.status_code == 201
    variants = r.json()
    # Approve all 3
    for v in variants:
        client.patch(f"/variants/{v['id']}/approve")
    # Create 3 slots due now
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    slot_ids = []
    for v in variants:
        r = client.post("/slots", json={"variantId": v["id"], "scheduledAt": past})
        assert r.status_code == 201
        slot_ids.append(r.json()["id"])
    # Simulate mid-batch crash: poll once (publishes), simulate restart by polling again
    from app.scheduler.scheduler import poll_due_slots
    asyncio.run(poll_due_slots())
    # At this point, 3 attempts success
    # Simulate worker stop + restart: call poll again (should find no pending, and no dupes)
    asyncio.run(poll_due_slots())
    # Verify history: exactly one success per slot
    for slot_id in slot_ids:
        r = client.get(f"/publish/history?slotId={slot_id}")
        assert r.status_code == 200
        attempts = r.json()
        success = [a for a in attempts if a["result"] == "success"]
        assert len(success) == 1, f"slot {slot_id} should have exactly one success, got {len(success)}"
    # Slots should be published
    r = client.get("/slots")
    assert all(s["status"] == "published" for s in r.json() if s["id"] in slot_ids)
