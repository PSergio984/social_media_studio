"""
MockXPublisher — records what it WOULD post, proves adapter seam (Probe 6)
No network call; writes preview to local store (in-memory + DB via caller).
"""
from .base import PublishResult

# In-memory preview store for tests / GET /publish/history fallback when DB not wired
_PREVIEW: list[dict] = []

def get_preview() -> list[dict]:
    return list(_PREVIEW)

class MockXPublisher:
    platform = "mock_x"

    async def publish(self, *, variant, slot, idempotency_key: str) -> PublishResult:
        preview = {
            "platform": self.platform,
            "variantId": getattr(variant, "id", None),
            "slotId": getattr(slot, "id", None),
            "idempotency_key": idempotency_key,
            "content": getattr(variant, "content", ""),
            "tone": getattr(variant, "tone", None),
        }
        _PREVIEW.append(preview)
        live_url = f"mock://mock_x/{preview['variantId']}/{preview['slotId']}"
        return {"success": True, "liveUrl": live_url, "error": None, "providerResponse": {"mock": True, "preview": preview}}
