"""Web actor-image discovery for character-ref Tier A seeds.

Primary: Bing Images (HTML murl extraction). Google Images is captcha-walled from automation.
Fallback: DuckDuckGo HTML link scrape (rarely returns direct images).

Used by the permanent character-ref agent — not a one-off.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
import urllib.request
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
_SKIP_HOST = ("imdb.com", "amazon.com", "ssl-images-amazon.com", "m.media-amazon.com")
# Prefer portrait-ish stills / press photos
_PREF_HOST = ("alamy.com", "gettyimages", "shutterstock", "pinimg.com", "wp.com", "cloudfront")


def _http_get(url: str, *, timeout: float = 25.0) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def search_bing_image_urls(query: str, *, limit: int = 12) -> list[str]:
    """Return media URLs (murl) from Bing image search HTML."""
    q = urllib.parse.quote(query)
    url = f"https://www.bing.com/images/search?q={q}&qft=+filterui:photo-photo&FORM=HDRSC2"
    try:
        html = _http_get(url).decode("utf-8", "replace")
    except Exception as exc:
        logger.warning("Bing image search failed for %r: %s", query, exc)
        return []
    patterns = [
        r"murl&quot;:&quot;(https?://[^&]+?)&quot;",
        r'"murl":"(https?://[^"]+)"',
        r"murl\\\":\\\"(https?://[^\\\"]+)",
        r"mediaurl=(https?://[^&\"']+)",
    ]
    found: list[str] = []
    seen: set[str] = set()
    for pat in patterns:
        for raw in re.findall(pat, html):
            u = urllib.parse.unquote(raw).replace("\\u0026", "&").strip()
            if not u.startswith("http"):
                continue
            if any(h in u.lower() for h in _SKIP_HOST):
                continue
            if u in seen:
                continue
            seen.add(u)
            found.append(u)
    # Prefer preferred hosts first
    found.sort(key=lambda u: (0 if any(h in u.lower() for h in _PREF_HOST) else 1, u))
    return found[:limit]


def download_image_bytes(url: str, *, max_bytes: int = 8_000_000) -> bytes | None:
    """Download image URL and return JPEG bytes (convert via Pillow when needed)."""
    try:
        with httpx.Client(timeout=40.0, follow_redirects=True, headers={"User-Agent": _UA}) as client:
            r = client.get(url)
            if r.status_code >= 400:
                return None
            raw = r.content
            if len(raw) > max_bytes or len(raw) < 800:
                return None
            ctype = (r.headers.get("content-type") or "").lower()
            if "jpeg" in ctype or "jpg" in ctype or url.lower().endswith((".jpg", ".jpeg")):
                return raw
            # Convert webp/png → jpeg
            try:
                from PIL import Image
                import io

                img = Image.open(io.BytesIO(raw)).convert("RGB")
                # Prefer portrait crops later; store full for now
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=90)
                return buf.getvalue()
            except Exception:
                # if already jpeg-ish
                if raw[:3] == b"\xff\xd8\xff":
                    return raw
                return None
    except Exception as exc:
        logger.debug("download_image_bytes failed %s: %s", url[:80], exc)
        return None


def fetch_actor_reference_jpegs(
    actor_name: str,
    *,
    character_name: str | None = None,
    film_hint: str = "Malibu Road",
    max_images: int = 4,
) -> list[dict[str, Any]]:
    """
    Search the open web (Bing Images) for usable actor reference photos.
    Returns [{url, jpeg_bytes, query, source: 'bing_images'}].
    """
    actor = (actor_name or "").strip()
    if not actor:
        return []
    queries = [
        f"{actor} actor {film_hint}",
        f"{actor} actor headshot",
        f"{actor} {film_hint} film",
        f'"{actor}" portrait',
    ]
    if character_name:
        queries.insert(1, f"{actor} as {character_name} {film_hint}")

    out: list[dict[str, Any]] = []
    tried_urls: set[str] = set()
    for q in queries:
        if len(out) >= max_images:
            break
        for url in search_bing_image_urls(q, limit=10):
            if url in tried_urls:
                continue
            tried_urls.add(url)
            jpeg = download_image_bytes(url)
            if not jpeg:
                continue
            # Require a detectable face when Rekognition available
            try:
                from app.agent_curation.rekognition_faces import detect_faces_bytes

                faces = detect_faces_bytes(jpeg)
                if not faces:
                    continue
            except Exception:
                pass
            out.append(
                {
                    "url": url,
                    "jpeg_bytes": jpeg,
                    "query": q,
                    "source": "bing_images",
                    "actor_name": actor,
                    "character_name": character_name,
                }
            )
            if len(out) >= max_images:
                break
    return out
