"""
SocialPublisher interface — Decision from #3
Publisher is platform-agnostic; idempotency guard lives outside (DB UNIQUE).
See ADR 0002.
"""
from typing import Protocol, TypedDict, Optional, Any
from dataclasses import dataclass

class PublishResult(TypedDict):
    success: bool
    liveUrl: Optional[str]
    error: Optional[str]
    providerResponse: dict[str, Any]

@dataclass(frozen=True)
class PublishContext:
    variant: Any  # Variant domain object (id, platform, content, tone)
    slot: Any     # Slot domain object (id, scheduledAt)
    idempotency_key: str

class SocialPublisher(Protocol):
    platform: str

    async def publish(self, *, variant: Any, slot: Any, idempotency_key: str) -> PublishResult:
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
