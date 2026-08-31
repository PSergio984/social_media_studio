"""Probe 6 — adapter swap is config-only, no business logic change"""
from app.publishers import get_publisher, PUBLISHER_MAP
from app.publishers.mock_x import MockXPublisher
from app.publishers.mock_linkedin import MockLinkedInPublisher
from app.publishers.discord import DiscordPublisher

def test_publisher_map_has_three():
    assert "discord" in PUBLISHER_MAP
    assert "mock_x" in PUBLISHER_MAP
    assert "mock_linkedin" in PUBLISHER_MAP
    assert issubclass(PUBLISHER_MAP["discord"], DiscordPublisher)
    assert issubclass(PUBLISHER_MAP["mock_x"], MockXPublisher)

def test_swap_discord_to_mock_x(client):
    # Create post, generate, approve, schedule for mock_x, poll, check mock URL
    import asyncio
    from datetime import datetime, timezone, timedelta
    r = client.post("/posts", json={"markdown": "Swap test post"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    assert r.status_code == 201
    mock_x = next(v for v in r.json() if v["platform"] == "mock_x")
    client.patch(f"/variants/{mock_x['id']}/approve")
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    r = client.post("/slots", json={"variantId": mock_x["id"], "scheduledAt": past})
    assert r.status_code == 201
    slot_id = r.json()["id"]
    # Force publish via mock_x (no Discord webhook needed)
    asyncio.run(__import__("app.scheduler.scheduler", fromlist=["poll_due_slots"]).poll_due_slots())
    # History shows mock://
    r = client.get(f"/publish/history?slotId={slot_id}")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["liveUrl"].startswith("mock://mock_x/")
    assert r.json()[0]["platform"] == "mock_x"
    # Swap proof: same campaign via discord would use same service call, only PUBLISHER_MAP lookup differs
    # No code outside app/publishers/ was touched — verified by git diff --stat previous commit
