"""Bootstrap missing char-ref seeds from web actor-image search (when no Principal drop).

Used for secondary cast process-of-elimination: web stills become weak seeds → film expand.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def bootstrap_missing_seeds(
    *,
    slugs: list[str],
    preview_dir: Path,
    max_per_char: int = 2,
) -> dict[str, Any]:
    """For each slug with no local seed, search Bing for actor photos and save face-ish JPEGs."""
    from app.agent_curation.actor_image_search import download_image_bytes, search_bing_image_urls
    from app.agent_curation.identity_expand import (
        display_from_slug,
        is_posterish,
        load_cast_slugs,
        load_seed_paths,
        to_jpeg_bytes,
    )

    preview_dir.mkdir(parents=True, exist_ok=True)
    cast = {c["slug"]: c for c in load_cast_slugs()}
    existing = load_seed_paths(preview_dir)
    saved: dict[str, list[str]] = {}
    skipped: list[str] = []

    for slug in slugs:
        if existing.get(slug):
            skipped.append(slug)
            continue
        meta = cast.get(slug) or {}
        actor = (meta.get("actor_name") or "").strip()
        display = (meta.get("display_name") or display_from_slug(slug)).strip()
        queries = []
        if actor:
            queries.append(f'"{actor}" actor')
            queries.append(f"{actor} Malibu Road")
            queries.append(actor)
        queries.append(f"{display} Malibu Road")
        urls: list[str] = []
        for q in queries:
            if len(urls) >= max_per_char * 3:
                break
            for u in search_bing_image_urls(q, limit=8):
                if u not in urls:
                    urls.append(u)
        wrote = []
        for u in urls:
            if len(wrote) >= max_per_char:
                break
            raw = download_image_bytes(u)
            if not raw:
                continue
            try:
                jpeg = to_jpeg_bytes(raw=raw)
            except Exception:
                continue
            if is_posterish(jpeg) and len(jpeg) < 40000:
                continue
            n = len(wrote) + 1
            dest = preview_dir / f"{display_from_slug(slug)}-WebSeed{n:02d}.jpg"
            dest.write_bytes(jpeg)
            wrote.append(dest.name)
            logger.info("web seed %s → %s from %s", slug, dest.name, u[:80])
        if wrote:
            saved[slug] = wrote
        else:
            saved[slug] = []
    return {"saved": saved, "skipped_have_seed": skipped}
