from .base import SocialPublisher, PublishResult, PublishContext
from .discord import DiscordPublisher
from .mock_x import MockXPublisher
from .mock_linkedin import MockLinkedInPublisher

PUBLISHER_MAP = {
    "discord": DiscordPublisher,
    "mock_x": MockXPublisher,
    "mock_linkedin": MockLinkedInPublisher,
}

def get_publisher(platform: str, **kwargs) -> SocialPublisher:
    cls = PUBLISHER_MAP.get(platform)
    if not cls:
        raise ValueError(f"Unknown publisher platform '{platform}' — check PLATFORM_PUBLISHER config")
    return cls(**kwargs)

__all__ = ["SocialPublisher", "PublishResult", "PublishContext", "PUBLISHER_MAP", "get_publisher"]
