"""
Constraint profiles and validator — Decision from #2
Locked thresholds: Discord 2000/5 casual|neutral, MockX 280/2 punchy|casual, MockLinkedIn 3000/5 professional|thought-leadership.
Validator returns violatedRule = LENGTH | HASHTAG_COUNT | TONE or None if valid.
"""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class ConstraintProfile:
    platform: str
    max_length: int
    max_hashtags: int
    allowed_tones: tuple[str, ...]

PROFILES: dict[str, ConstraintProfile] = {
    "discord": ConstraintProfile(platform="discord", max_length=2000, max_hashtags=5, allowed_tones=("casual", "neutral")),
    "mock_x": ConstraintProfile(platform="mock_x", max_length=280, max_hashtags=2, allowed_tones=("punchy", "casual")),
    "mock_linkedin": ConstraintProfile(platform="mock_linkedin", max_length=3000, max_hashtags=5, allowed_tones=("professional", "thought-leadership")),
}

HASHTAG_RE = re.compile(r"#\w+")

def validate_variant(*, content: str, tone: str, platform: str) -> dict:
    """
    Returns: { "valid": bool, "violatedRule": str|None, "message": str|None }
    ViolatedRule is one of: LENGTH, HASHTAG_COUNT, TONE
    """
    profile = PROFILES.get(platform)
    if not profile:
        return {"valid": False, "violatedRule": "PLATFORM", "message": f"Unknown platform '{platform}'"}

    if len(content) > profile.max_length:
        return {
            "valid": False,
            "violatedRule": "LENGTH",
            "message": f"LENGTH violated: {len(content)} > {profile.max_length} for {platform}",
        }

    hashtag_count = len(HASHTAG_RE.findall(content))
    if hashtag_count > profile.max_hashtags:
        return {
            "valid": False,
            "violatedRule": "HASHTAG_COUNT",
            "message": f"HASHTAG_COUNT violated: {hashtag_count} > {profile.max_hashtags} for {platform}",
        }

    if tone not in profile.allowed_tones:
        return {
            "valid": False,
            "violatedRule": "TONE",
            "message": f"TONE violated: tone '{tone}' not in {profile.allowed_tones} for {platform}",
        }

    return {"valid": True, "violatedRule": None, "message": None}
