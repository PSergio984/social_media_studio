"""Probe 2 — validation blocks rule-breaking variant, names violatedRule"""
from fastapi.testclient import TestClient

def test_discord_length_blocked(client: TestClient):
    # Create post
    r = client.post("/posts", json={"markdown": "# Test\nHello world"})
    assert r.status_code == 201
    post_id = r.json()["id"]
    # Generate variants — should succeed (honest)
    r = client.post(f"/posts/{post_id}/variants/generate")
    assert r.status_code == 201
    variants = r.json()
    # Find mock_x variant (280) and try to edit to over-long
    mock_x = next(v for v in variants if v["platform"] == "mock_x")
    # Edit with 300 chars → should block LENGTH
    long_content = "x" * 300
    r = client.patch(f"/variants/{mock_x['id']}", json={"content": long_content})
    assert r.status_code == 400
    body = r.json()["detail"]
    assert body["violatedRule"] == "LENGTH"
    assert "LENGTH" in body["message"]

def test_mock_x_hashtag_blocked(client: TestClient):
    r = client.post("/posts", json={"markdown": "Hello world"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    assert r.status_code == 201
    mock_x = next(v for v in r.json() if v["platform"] == "mock_x")
    # 3 hashtags > max 2 for mock_x → HASHTAG_COUNT
    bad = "hello #one #two #three"
    r = client.patch(f"/variants/{mock_x['id']}", json={"content": bad})
    assert r.status_code == 400
    assert r.json()["detail"]["violatedRule"] == "HASHTAG_COUNT"

def test_linkedin_tone_blocked(client: TestClient):
    r = client.post("/posts", json={"markdown": "Hello"})
    post_id = r.json()["id"]
    r = client.post(f"/posts/{post_id}/variants/generate")
    assert r.status_code == 201
    linkedin = next(v for v in r.json() if v["platform"] == "mock_linkedin")
    # Tone punchy not allowed for mock_linkedin (professional|thought-leadership)
    r = client.patch(f"/variants/{linkedin['id']}", json={"tone": "punchy"})
    assert r.status_code == 400
    assert r.json()["detail"]["violatedRule"] == "TONE"
