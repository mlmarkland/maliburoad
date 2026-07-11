"""PR-AC-1 — caption + SEO agent (autopublish). Prefers Grok 4.5; heuristic fallback."""
from __future__ import annotations

import re
from typing import Any

from app.fan.facets import scene_effective_locations, scene_effective_moods

_TC_TITLE = re.compile(r"\d{2}:\d{2}:\d{2}")
_ERA = re.compile(r"^(1960|1972|Present Day)", re.I)
_GROK_BATCH = 12  # max Grok calls per run (cost control)


def _slugify(title: str, asset_id: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:48]
    return base or asset_id


def _is_stub_title(title: str) -> bool:
    t = (title or "").strip()
    if not t or t.lower().startswith("scene "):
        return True
    if _TC_TITLE.search(t):
        return True
    if re.search(r"·\s*(Prelude|Noir|Climax)\s*—", t, re.I):
        return True
    return False


def _marketing_title(scene: dict[str, Any]) -> str:
    """Agent-authored public title — no timecode."""
    browse = scene.get("browse") or {}
    meta = scene.get("metadata") or {}
    act = int(browse.get("act") or 1)
    segment = int(browse.get("segment") or 1)
    era_map = {1: "1960", 2: "1972", 3: "Present Day"}
    seg_map = {1: "Prelude", 2: "Noir", 3: "Climax"}
    era = era_map.get(act, "Malibu")
    seg = seg_map.get(segment, "Moment")
    moods = scene_effective_moods(scene, mode="live")
    locs = scene_effective_locations(scene, mode="live")
    mood = (moods[0] if moods else "heat").title()
    loc = locs[0] if locs else "the coast"
    # Prefer character if non-legacy
    chars = [c for c in (meta.get("characters") or []) if c and c not in {"Alex", "Morgan"}]
    if chars:
        return f"{era} {seg}: {chars[0]} — {mood}"
    return f"{era} {seg}: {mood} at {loc}"


def _blurb(scene: dict[str, Any], title: str) -> str:
    meta = scene.get("metadata") or {}
    existing = (meta.get("marketing_blurb") or "").strip()
    # Replace drafts that are just title dumps or placeholders
    if existing and "fan browse placeholder" not in existing.lower():
        if not _TC_TITLE.search(existing) and len(existing) >= 40:
            return existing
    moods = scene_effective_moods(scene, mode="live")
    locs = scene_effective_locations(scene, mode="live")
    mood_s = ", ".join(moods[:2]) if moods else "neo-noir heat"
    loc_s = locs[0] if locs else "Malibu"
    return (
        f"{title} — {mood_s} on {loc_s}. "
        f"A Malibu Road beat free on Tubi; remix it in Fan Studio."
    )[:220]


def _grok_title_blurb(scene: dict[str, Any]) -> tuple[str | None, str | None]:
    try:
        from app.agent_curation.xai_client import grok_json
    except Exception:
        return None, None
    moods = scene_effective_moods(scene, mode="live")
    locs = scene_effective_locations(scene, mode="live")
    data = grok_json(
        "You are the Malibu Road film marketing agent. Output JSON with keys "
        "title (short cinematic public title, NO timecodes, max 60 chars) and "
        "blurb (1-2 sentences, spoiler-safe, max 200 chars). Neo-noir psychedelic tone.",
        f"scene_id={scene.get('id')} current_title={scene.get('title')!r} "
        f"moods={moods} locations={locs} duration={scene.get('duration_sec')}",
    )
    if not isinstance(data, dict):
        return None, None
    title = (data.get("title") or "").strip() or None
    blurb = (data.get("blurb") or "").strip() or None
    if title and _TC_TITLE.search(title):
        title = None
    return title, blurb


def apply_caption_seo(
    catalog: dict[str, Any],
    *,
    confidence_threshold: float = 0.55,
    seo_threshold: float = 0.5,
    autopublish: bool = True,
    use_grok: bool = True,
) -> dict[str, Any]:
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    stats = {
        "heroes_seen": 0,
        "titles_rewritten": 0,
        "blurbs_set": 0,
        "slugs_set": 0,
        "seo_published": 0,
        "needs_review_cleared": 0,
        "grok_calls": 0,
        "grok_hits": 0,
    }
    writes = 0
    used_slugs: set[str] = set()
    grok_budget = _GROK_BATCH if use_grok else 0

    for scene in scenes:
        ops = scene.setdefault("ops", {})
        if not ops.get("hero_scene"):
            continue
        stats["heroes_seen"] += 1
        meta = scene.setdefault("metadata", {})
        conf = 0.72  # heuristic agent confidence for structured rewrites
        if conf < confidence_threshold:
            continue

        old_title = scene.get("title") or ""
        need_rewrite = _is_stub_title(old_title) or ops.get("agent_recaption")
        grok_title, grok_blurb = None, None
        if need_rewrite and grok_budget > 0:
            stats["grok_calls"] += 1
            grok_budget -= 1
            grok_title, grok_blurb = _grok_title_blurb(scene)
            if grok_title or grok_blurb:
                stats["grok_hits"] += 1
                conf = 0.9

        if need_rewrite:
            if grok_title:
                scene["title"] = grok_title
            elif _is_stub_title(old_title):
                scene["title"] = _marketing_title(scene)
            else:
                scene["title"] = old_title
            if scene.get("title") != old_title:
                stats["titles_rewritten"] += 1
                writes += 1
            ops.pop("agent_recaption", None)

        title = scene.get("title") or old_title
        # Disambiguate duplicate agent titles with short id suffix
        sid = str(scene.get("id") or "")
        short = sid.replace("scene-", "")[-4:] if sid else ""
        if short and title and not title.endswith(f"({short})"):
            # only when another hero already owns this bare title
            bare_dup = any(
                (s is not scene)
                and (s.get("ops") or {}).get("hero_scene")
                and (s.get("title") or "") == title
                for s in scenes
            )
            if bare_dup:
                title = f"{title} ({short})"
                scene["title"] = title
                writes += 1

        blurb = grok_blurb if grok_blurb else _blurb(scene, title)
        if meta.get("marketing_blurb") != blurb:
            meta["marketing_blurb"] = blurb
            meta["enrichment_source"] = (
                "agent_curation_ac1_grok" if grok_blurb else "agent_curation_ac1"
            )
            stats["blurbs_set"] += 1
            writes += 1

        base_slug = _slugify(title, scene.get("id") or "scene")
        tail = str(scene.get("id") or "x").replace("scene-", "")
        # Always include id tail when base collides; avoid infinite loop on truncate
        slug = base_slug
        if slug in used_slugs:
            slug = f"{base_slug[:40].rstrip('-')}-{tail}"[:64]
        n = 2
        while slug in used_slugs:
            slug = f"{base_slug[:36].rstrip('-')}-{tail}-{n}"[:64]
            n += 1
            if n > 100:
                slug = f"scene-{tail}-{n}"
                break
        used_slugs.add(slug)
        if ops.get("seo_slug") != slug:
            ops["seo_slug"] = slug
            stats["slugs_set"] += 1
            writes += 1

        if autopublish and conf >= seo_threshold and not scene.get("is_spoiler"):
            if not ops.get("seo_published"):
                ops["seo_published"] = True
                stats["seo_published"] += 1
                writes += 1
            if ops.get("needs_review") is not False:
                ops["needs_review"] = False
                stats["needs_review_cleared"] += 1
                writes += 1

    # Refresh enrichment counters
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    reviewed = sum(1 for s in heroes if (s.get("ops") or {}).get("needs_review") is False)
    be = catalog.setdefault("browse_enrichment", {})
    be["hero_reviewed"] = reviewed
    be["mode"] = "live"
    be["pass"] = max(int(be.get("pass") or 0), 1)
    be["agent_curation_ac1_at"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    be["note"] = "Agent curation AC-1 caption/SEO autopublish"

    return {"stats": stats, "field_writes": writes, "agent": "caption_seo"}
