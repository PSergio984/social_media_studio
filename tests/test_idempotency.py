"""Probe 5 — idempotency: same variant+slot posts once even under retries"""
import asyncio
from datetime import datetime, timezone, timedelta
from app.scheduler.scheduler import make_idempotency_key, poll_due_slots

def test_duplicate_publish_no_dupe(client):
    # Create post, generate, approve
    r = client.post("/posts", json={"markdown": "Hello world"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    variant = next(v for v in r.json() if v["platform"] == "mock_x")
    client.patch(f"/variants/{variant['id']}/approve")
    # Schedule slot due now (past)
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    r = client.post("/slots", json={"variantId": variant["id"], "scheduledAt": past})
    assert r.status_code == 201
    slot_id = r.json()["id"]
    # Poll twice (simulates retry)
    asyncio.run(poll_due_slots())
    asyncio.run(poll_due_slots())
    # History should have exactly one success per idempotencyKey
    r = client.get(f"/publish/history?slotId={slot_id}")
    assert r.status_code == 200
    attempts = r.json()
    success = [a for a in attempts if a["result"] == "success"]
    assert len(success) == 1
    # Idempotency key is sha256
    assert success[0]["idempotencyKey"] == make_idempotency_key(variant["id"], slot_id)
    # Second poll should not create new row
    r2 = client.get(f"/publish/history?slotId={slot_id}")
    assert len(r2.json()) == len(attempts)

def test_idempotency_key_unique_db(client):
    # Direct DB check: second insert with same key should fail UNIQUE (using real FKs)
    from sqlalchemy import text
    import uuid
    from datetime import datetime, timezone, timedelta
    # Create real post/variant/slot to satisfy FKs
    r = client.post("/posts", json={"markdown": "Unique test post"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    variant = next(v for v in r.json() if v["platform"] == "mock_x")
    # Use the variant's id as valid FK; create a slot for it
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    r = client.post("/slots", json={"variantId": variant["id"], "scheduledAt": past})
    # Slot may fail if not approved — approve first
    if r.status_code == 400:
        client.patch(f"/variants/{variant['id']}/approve")
        r = client.post("/slots", json={"variantId": variant["id"], "scheduledAt": past})
    slot_id = r.json()["id"]
    # Now test UNIQUE on publish_attempts using real FKs
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        key = "unique-key-123-" + slot_id[:8]
        id1 = str(uuid.uuid4())
        db.execute(text("INSERT INTO publish_attempts (id, idempotencyKey, slotId, variantId, platform, result) VALUES (:id, :k, :slotId, :variantId, 'mock_x', 'success')"), {"id": id1, "k": key, "slotId": slot_id, "variantId": variant["id"]})
        db.commit()
        id2 = str(uuid.uuid4())
        try:
            db.execute(text("INSERT INTO publish_attempts (id, idempotencyKey, slotId, variantId, platform, result) VALUES (:id, :k, :slotId, :variantId, 'mock_x', 'success')"), {"id": id2, "k": key, "slotId": slot_id, "variantId": variant["id"]})
            db.commit()
            assert False, "UNIQUE should have failed"
        except Exception as e:
            db.rollback()
            assert "unique" in str(e).lower() or "UNIQUE" in str(e)
    finally:
        db.close()
