"""
Variant generator — hand-written templates per platform (deterministic, zero-cost)
Reads ONLY posts.markdown (source of truth), returns content per platform that satisfies Constraint Profile.
Enforcement is via validate_variant() — generator aims to pass, but validator is the gate.
"""
import re
from typing import Dict

# Simple hashtag extraction: top words >=5 chars, unique, up to limit
WORD_RE = re.compile(r"[A-Za-z]{5,}")

def _extract_hashtags(markdown: str, limit: int) -> str:
    words = WORD_RE.findall(markdown)
    seen = []
    for w in words:
        lw = w.lower()
        if lw not in seen and len(lw) >= 5:
            seen.append(lw)
        if len(seen) >= limit:
            break
    return " ".join(f"#{w}" for w in seen[:limit])

def _clean(markdown: str) -> str:
    # Strip markdown headers and collapse whitespace
    text = re.sub(r"^#+\s*", "", markdown, flags=re.MULTILINE)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def generate_discord(markdown: str) -> Dict[str, str]:
    clean = _clean(markdown)
    # Discord 2000 chars, 5 hashtags, casual/neutral
    hashtags = _extract_hashtags(clean, 5)
    # Take first 1600 chars to leave room for hashtags
    excerpt = clean[:1600].rsplit(" ", 1)[0] if len(clean) > 1600 else clean
    content = f"{excerpt}\n\n{hashtags}".strip()
    # Ensure within 2000
    if len(content) > 2000:
        content = content[:1997] + "..."
    return {"content": content, "tone": "casual"}

def generate_mock_x(markdown: str) -> Dict[str, str]:
    clean = _clean(markdown)
    hashtags = _extract_hashtags(clean, 2)
    # X-style punchy: first sentence + hashtags, max 280
    first = clean.split(".")[0].strip()
    if not first:
        first = clean[:120]
    base = first[:200]
    content = f"{base} {hashtags}".strip()
    if len(content) > 280:
        content = content[:277] + "..."
    # Ensure after truncation still has hashtags within limit — if cut mid-hashtag, strip
    return {"content": content, "tone": "punchy"}

def generate_mock_linkedin(markdown: str) -> Dict[str, str]:
    clean = _clean(markdown)
    hashtags = _extract_hashtags(clean, 5)
    # LinkedIn 3000 chars, professional
    excerpt = clean[:2600].rsplit(" ", 1)[0] if len(clean) > 2600 else clean
    # Add professional framing
    content = f"{excerpt}\n\nInsights: {hashtags}".strip()
    if len(content) > 3000:
        content = content[:2997] + "..."
    return {"content": content, "tone": "professional"}

GENERATORS = {
    "discord": generate_discord,
    "mock_x": generate_mock_x,
    "mock_linkedin": generate_mock_linkedin,
}

def generate_all(markdown: str) -> Dict[str, Dict[str, str]]:
    """Returns {platform: {content, tone}} for each configured platform."""
    return {platform: gen(markdown) for platform, gen in GENERATORS.items()}
