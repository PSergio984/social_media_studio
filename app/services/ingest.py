# mypy: ignore-errors
"""
Post ingestion — Decision from #9
POST /posts accepts sourceUrl or markdown (exactly one), fetches + sanitizes,
computes sourceOfTruthHash, stores Post. Generation reads only posts.markdown.
"""
import hashlib
import re
import httpx
from typing import Optional

SCRIPT_RE = re.compile(r"<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script\s*>", re.IGNORECASE)
MAX_FETCH_BYTES = 5 * 1024 * 1024

def sanitize_markdown(md: str) -> str:
    """Strip <script> tags, trim. Keeps Markdown as-is otherwise."""
    return SCRIPT_RE.sub("", md).strip()

def hash_markdown(md: str) -> str:
    return hashlib.sha256(md.encode("utf-8")).hexdigest()

async def fetch_url(url: str) -> str:
    if not (url.startswith("http://") or url.startswith("https://")):
        raise ValueError("Only http/https URLs allowed")
    async with httpx.AsyncClient(timeout=10, follow_redirects=True, max_redirects=2) as client:
        resp = await client.get(url)
        if resp.status_code != 200:
            raise RuntimeError(f"Fetch failed: {resp.status_code} {resp.text[:500]}")
        content = resp.text
        if len(content.encode("utf-8")) > MAX_FETCH_BYTES:
            raise ValueError("Fetched post exceeds 5MB")
        return content

async def ingest_post(*, sourceUrl: Optional[str] = None, markdown: Optional[str] = None) -> dict:
    """
    Returns: {markdown, sourceUrl, sourceOfTruthHash}
    Raises ValueError with violatedRule INGEST|FETCH_FAILED for 400 handling.
    Exactly one of sourceUrl|markdown required; providing both is 400 INGEST.
    Generation must call this or its DB equivalent and then read ONLY posts.markdown.
    """
    has_markdown = bool(markdown and markdown.strip())
    has_url = bool(sourceUrl and sourceUrl.strip())
    if has_markdown and has_url:
        raise ValueError("INGEST: Provide sourceUrl or markdown, not both")
    if has_markdown:
        md = sanitize_markdown(markdown)  # type: ignore[arg-type]
        if not md:
            raise ValueError("INGEST: markdown empty after sanitization")
        return {"markdown": md, "sourceUrl": sourceUrl, "sourceOfTruthHash": hash_markdown(md)}

    if sourceUrl and sourceUrl.strip():
        fetched = await fetch_url(sourceUrl.strip())
        md = sanitize_markdown(fetched)
        if not md:
            raise ValueError("FETCH_FAILED: fetched content empty after sanitization")
        return {"markdown": md, "sourceUrl": sourceUrl.strip(), "sourceOfTruthHash": hash_markdown(md)}

    raise ValueError("INGEST: Provide sourceUrl or markdown (exactly one required)")
