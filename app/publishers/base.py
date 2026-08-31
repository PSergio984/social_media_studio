"""
SocialPublisher interface — Decision from #3
Publisher is platform-agnostic; idempotency guard lives outside (DB UNIQUE).
See ADR 0002.
"""
from typing import Protocol, TypedDict, Optional, Any, Union

try:
    from app.core.idempotency import IdempotencyKey
except Exception:  # fallback for type checking without import cycle
    IdempotencyKey = str  # type: ignore

class PublishResult(TypedDict):
    success: bool
    liveUrl: Optional[str]
    error: Optional[str]
    providerResponse: dict[str, Any]

class BaseMockPublisher:
    """Extracted shared shape for mock publishers — fixes Duplicated Code smell."""
    platform: str = "mock"
    _PREVIEW: list[dict] = []  # overridden per subclass via class attribute

    @classmethod
    def get_preview(cls) -> list[dict]:
        return list(cls._PREVIEW)

    async def publish(self, *, variant: Any, slot: Any, idempotency_key: Union[str, "IdempotencyKey"]) -> PublishResult:
        key_str = str(idempotency_key)
        preview = {
            "platform": self.platform,
            "variantId": getattr(variant, "id", None),
            "slotId": getattr(slot, "id", None),
            "idempotency_key": key_str,
            "content": getattr(variant, "content", ""),
            "tone": getattr(variant, "tone", None),
        }
        self._PREVIEW.append(preview)
        live_url = f"mock://{self.platform}/{preview['variantId']}/{preview['slotId']}"
        return {"success": True, "liveUrl": live_url, "error": None, "providerResponse": {"mock": True, "preview": preview}}

class SocialPublisher(Protocol):
    platform: str

    async def publish(self, *, variant: Any, slot: Any, idempotency_key: Union[str, "IdempotencyKey"]) -> PublishResult:
        """
        Publish one Variant for one Slot.
        Idempotency is enforced by caller via DB UNIQUE on idempotency_key;
        adapter should not deduplicate internally — just POST and return result.
        """
        ...

# Registry driven by config, not business logic
# Example:
# PUBLISHER_MAP = {
#     "discord": "app.publishers.discord:DiscordPublisher",
#     "mock_x": "app.publishers.mock_x:MockXPublisher",
#     "mock_linkedin": "app.publishers.mock_linkedin:MockLinkedInPublisher",
# }
# get_publisher(platform: str) -> SocialPublisher
