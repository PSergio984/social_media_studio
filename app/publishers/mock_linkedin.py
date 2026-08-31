"""
MockLinkedInPublisher — second mock, same contract as MockX
"""
from .base import PublishResult

_PREVIEW: list[dict] = []

def get_preview() -> list[dict]:
    return list(_PREVIEW)

class MockLinkedInPublisher:
    platform = "mock_linkedin"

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
        live_url = f"mock://mock_linkedin/{preview['variantId']}/{preview['slotId']}"
        return {"success": True, "liveUrl": live_url, "error": None, "providerResponse": {"mock": True, "preview": preview}}
