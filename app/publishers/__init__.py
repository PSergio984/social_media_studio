import json
import os
from .base import SocialPublisher, PublishResult
from .discord import DiscordPublisher
from .mock_x import MockXPublisher
from .mock_linkedin import MockLinkedInPublisher

# Static registry — swap is config-only via PLATFORM_PUBLISHER env (JSON mapping platform -> publisher key)
# Example: PLATFORM_PUBLISHER='{"discord":"mock_x"}' makes discord platform use MockXPublisher with no code change
_BASE_PUBLISHER_MAP = {
    "discord": DiscordPublisher,
    "mock_x": MockXPublisher,
    "mock_linkedin": MockLinkedInPublisher,
}

def _resolve_map() -> dict:
    raw = os.getenv("PLATFORM_PUBLISHER")
    if not raw:
        return _BASE_PUBLISHER_MAP
    try:
        mapping = json.loads(raw)
        if not isinstance(mapping, dict):
            return _BASE_PUBLISHER_MAP
        resolved = {}
        for platform, publisher_key in mapping.items():
            cls = _BASE_PUBLISHER_MAP.get(publisher_key) or _BASE_PUBLISHER_MAP.get(platform)
            if cls:
                resolved[platform] = cls
        # Fill any missing platforms with default
        for k, v in _BASE_PUBLISHER_MAP.items():
            resolved.setdefault(k, v)
        return resolved
    except Exception:
        return _BASE_PUBLISHER_MAP

PUBLISHER_MAP = _BASE_PUBLISHER_MAP  # kept for introspection/tests; use get_publisher for env-aware resolution

def get_publisher(platform: str, **kwargs) -> SocialPublisher:
    # Env-aware resolution — config-only swap
    mapping = _resolve_map()
    cls = mapping.get(platform)
    if not cls:
        raise ValueError(f"Unknown publisher platform '{platform}' — check PLATFORM_PUBLISHER config")
    return cls(**kwargs)

__all__ = ["SocialPublisher", "PublishResult", "PUBLISHER_MAP", "get_publisher"]
