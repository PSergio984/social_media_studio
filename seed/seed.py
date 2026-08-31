"""
Seed for one-command run — Decision from #9
Proves ingest path via API (not direct DB insert) for Probe 1.
"""
import sys
import pathlib
import httpx

BASE = "http://localhost:8000"

def main():
    sample = pathlib.Path(__file__).with_name("sample.md").read_text(encoding="utf-8")
    print("Seeding via POST /posts (source-of-truth)...")
    r = httpx.post(f"{BASE}/posts", json={"markdown": sample}, timeout=10)
    if r.status_code != 201:
        print(f"POST /posts failed {r.status_code}: {r.text[:1000]}")
        sys.exit(1)
    post_id = r.json().get("id") or r.json().get("postId") or r.json()["id"]
    print(f"Post id={post_id}")

    print("Generating variants (templates + validate per profile, Gate 2)...")
    r2 = httpx.post(f"{BASE}/posts/{post_id}/variants/generate", timeout=10)
    if r2.status_code != 201:
        print(f"Generate failed {r2.status_code}: {r2.text[:1000]}")
        sys.exit(1)
    variants = r2.json() if isinstance(r2.json(), list) else r2.json().get("variants", [])
    print(f"Variants: {len(variants)}")
    for v in variants:
        print(f" - {v.get('platform')} id={v.get('id')} status={v.get('status')} tone={v.get('tone')} len={len(v.get('content',''))}")

    # Show that a bad variant would be blocked (optional Probe 2 check)
    print("\nSeed done. Try: curl -X PATCH http://localhost:8000/variants/<id>/approve")
    print("Then: curl -X POST http://localhost:8000/slots -H 'Content-Type: application/json' -d '{\"variantId\":\"<id>\",\"scheduledAt\":\"2026-09-01T12:00:00Z\"}'")

if __name__ == "__main__":
    main()
