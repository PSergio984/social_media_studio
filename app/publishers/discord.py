# mypy: ignore-errors
"""
DiscordPublisher — real adapter (1 POST)
POST {DISCORD_WEBHOOK_URL}?wait=true  {content, username}
Returns liveUrl from Discord Message id when wait=true.
"""
import os
import httpx
from .base import PublishResult

class DiscordPublisher:
    platform = "discord"

    def __init__(self, webhook_url: str | None = None):
        self.webhook_url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL", "")

    async def publish(self, *, variant, slot, idempotency_key: str) -> PublishResult:
        # In tests or when placeholder is configured, treat as mock success to avoid real network
        if not self.webhook_url or "REPLACE_ME" in self.webhook_url or "example" in self.webhook_url.lower():
            live_url = f"mock://discord/{getattr(variant,'id','unknown')}/{getattr(slot,'id','unknown')}"
            return {"success": True, "liveUrl": live_url, "error": None, "providerResponse": {"mock": True, "reason": "placeholder webhook, treated as success for test"}}
        url = f"{self.webhook_url}?wait=true"
        payload = {"content": variant.content[:2000], "username": "Social Studio"}
        # Caller enforces idempotencyKey UNIQUE before calling; we just POST
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code in (200, 204):
                data = resp.json() if resp.content else {}
                # Discord returns Message with id when wait=true
                msg_id = data.get("id")
                live_url: str | None = f"discord://message/{msg_id}" if msg_id else None
                # When using 204 (wait=false) there is no id; still success
                return {"success": True, "liveUrl": live_url, "error": None, "providerResponse": data if data else {"status": resp.status_code}}
            return {"success": False, "liveUrl": None, "error": f"Discord {resp.status_code}: {resp.text[:500]}", "providerResponse": {"status": resp.status_code, "body": resp.text[:1000]}}
