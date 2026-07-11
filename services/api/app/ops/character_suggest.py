"""Character name typeahead and scene suggestion for ops HITL editors."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from app.fan.facets import CHARACTER_STUBS, LEGACY_CHARACTER_STUBS
from app.ops.catalog import load_mutable_catalog
from app.ops.character_utils import slugify_character_name
from app.fan.timecode import parse_tc
from app.ops.characters import load_cast_bible

NEIGHBOR_RADIUS = 2
NEIGHBOR_CONFIDENCE = 0.55

_STUB_SET = frozenset(CHARACTER_STUBS) | LEGACY_CHARACTER_STUBS
_suggest_cache: dict[str, tuple[str, list[dict[str, Any]]]] = {}


def _normalize_query(q: str) -> str:
    return (q or "").strip().lower()


def _word_boundary_match(haystack: str, needle: str) -> bool:
    if not needle:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
    return bool(re.search(pattern, haystack))


def _score_field(text: str, query: str, *, starts: int, word: int, substring: int) -> int:
    if not query or not text:
        return 0
    if text.startswith(query):
        return starts
    if _word_boundary_match(text, query):
        return word
    if query in text:
        return substring
    return 0


def _score_candidate(
    display_name: str,
    actor_name: str | None,
    query: str,
    source: str,
    freq: int = 0,
) -> tuple[int, str]:
    display = (display_name or "").lower()
    actor = (actor_name or "").lower()
    display_score = _score_field(display, query, starts=100, word=60, substring=30)
    actor_score = _score_field(actor, query, starts=40, word=25, substring=15)
    if display_score >= actor_score:
        field_score = display_score
        match_field = "display_name"
    else:
        field_score = actor_score
        match_field = "actor_name"
    source_boost = {"cast_bible": 20, "catalog_character": 15, "scene_usage": min(freq, 10)}.get(
        source, 0
    )
    return field_score + source_boost, match_field


def _scene_usage_counts(catalog: dict[str, Any]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for scene in catalog.get("assets", {}).get("scenes", []) or []:
        meta = scene.get("metadata") or {}
        for name in meta.get("characters") or []:
            if not name or name in _STUB_SET:
                continue
            counts[str(name)] += 1
    return counts


def _collect_candidates(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    candidates: list[dict[str, Any]] = []

    def add(name: str, *, source: str, actor_name: str | None = None, freq: int = 0, character_id: str | None = None):
        key = (name or "").strip()
        if not key:
            return
        norm = key.lower()
        if norm in seen:
            return
        seen.add(norm)
        candidates.append(
            {
                "name": key,
                "character_id": character_id or slugify_character_name(key),
                "actor_name": actor_name,
                "source": source,
                "freq": freq,
            }
        )

    try:
        bible = load_cast_bible()
        for row in bible.get("cast") or []:
            add(
                row.get("display_name") or "",
                source="cast_bible",
                actor_name=row.get("actor_name"),
                character_id=slugify_character_name(row.get("display_name") or ""),
            )
    except FileNotFoundError:
        pass

    raw_chars = catalog.get("assets", {}).get("characters") or []
    if isinstance(raw_chars, dict):
        char_rows = [v for v in raw_chars.values() if isinstance(v, dict)]
    elif isinstance(raw_chars, list):
        char_rows = [v for v in raw_chars if isinstance(v, dict)]
    else:
        char_rows = []
    for row in char_rows:
        add(
            row.get("display_name") or row.get("id") or "",
            source="catalog_character",
            actor_name=row.get("actor_name"),
            character_id=row.get("id") or slugify_character_name(row.get("display_name") or ""),
        )

    usage = _scene_usage_counts(catalog)
    for name, freq in usage.items():
        add(name, source="scene_usage", freq=freq)

    return candidates


def suggest_character_names(q: str = "", limit: int = 8) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    cache_key = str(catalog.get("updatedAt") or "")
    query = _normalize_query(q)
    limit = max(1, min(int(limit or 8), 20))

    cache_lookup = f"{cache_key}:{query}:{limit}"
    if cache_lookup in _suggest_cache:
        cached_at, cached = _suggest_cache[cache_lookup]
        if cached_at == cache_key:
            return {"q": q, "suggestions": cached}

    candidates = _collect_candidates(catalog)
    scored: list[dict[str, Any]] = []
    for row in candidates:
        score, match_field = _score_candidate(
            row["name"],
            row.get("actor_name"),
            query,
            row["source"],
            row.get("freq") or 0,
        )
        if query and score <= 0:
            continue
        scored.append(
            {
                "name": row["name"],
                "character_id": row["character_id"],
                "actor_name": row.get("actor_name"),
                "source": row["source"],
                "match_field": match_field,
                "score": score,
            }
        )

    if not query:
        for row in scored:
            row["score"] = row["score"] + {"cast_bible": 20, "catalog_character": 15}.get(row["source"], 0)

    scored.sort(key=lambda r: (-r["score"], r["name"].lower()))
    suggestions = scored[:limit]
    _suggest_cache[cache_lookup] = (cache_key, suggestions)
    return {"q": q, "suggestions": suggestions}


def _load_bible_cast() -> list[dict[str, Any]]:
    try:
        bible = load_cast_bible()
    except FileNotFoundError:
        return []
    return [row for row in bible.get("cast") or [] if row.get("display_name")]


def _find_scene(catalog: dict[str, Any], scene_id: str) -> dict[str, Any] | None:
    for scene in catalog.get("assets", {}).get("scenes", []) or []:
        if scene.get("id") == scene_id:
            return scene
    return None


def _scene_characters(meta: dict[str, Any]) -> list[str]:
    return [str(name).strip() for name in (meta.get("characters") or []) if str(name).strip()]


def _character_flags(meta: dict[str, Any]) -> dict[str, Any]:
    chars = _scene_characters(meta)
    stubs = [name for name in chars if name in _STUB_SET]
    non_stub = [name for name in chars if name not in _STUB_SET]
    enrichment_source = meta.get("enrichment_source")
    return {
        "character_stubs": stubs,
        "is_stub_only": bool(chars) and not non_stub,
        "has_manual_characters": bool(non_stub),
        "blocked_auto_apply": enrichment_source == "ops_manual",
    }


def _scene_search_text(scene: dict[str, Any]) -> str:
    meta = scene.get("metadata") or {}
    parts = [
        scene.get("title") or "",
        meta.get("decode_blurb") or "",
        meta.get("marketing_blurb") or "",
        meta.get("suggested_title") or "",
    ]
    return " ".join(parts).lower()


def _last_name_index(cast: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    index: dict[str, list[dict[str, Any]]] = {}
    for row in cast:
        display = (row.get("display_name") or "").strip()
        if not display or " " not in display:
            continue
        last = display.rsplit(" ", 1)[-1].lower()
        index.setdefault(last, []).append(row)
    return index


def _bible_mention_suggestions(scene: dict[str, Any], cast: list[dict[str, Any]]) -> list[dict[str, Any]]:
    text = _scene_search_text(scene)
    if not text:
        return []
    last_name_index = _last_name_index(cast)
    found: dict[str, dict[str, Any]] = {}

    for row in cast:
        display = (row.get("display_name") or "").strip()
        if not display:
            continue
        if _word_boundary_match(text, display.lower()):
            found[display.lower()] = {
                "name": display,
                "character_id": slugify_character_name(display),
                "source": "bible_mention",
                "confidence": 0.90,
                "match": "full_name",
            }
            continue
        if " " not in display:
            continue
        last = display.rsplit(" ", 1)[-1].lower()
        matches = last_name_index.get(last) or []
        if len(matches) == 1 and _word_boundary_match(text, last):
            found[display.lower()] = {
                "name": display,
                "character_id": slugify_character_name(display),
                "source": "bible_mention",
                "confidence": 0.75,
                "match": "last_name",
            }

    return sorted(found.values(), key=lambda row: (-row["confidence"], row["name"].lower()))


def _cell_scenes_sorted(catalog: dict[str, Any], act_segment: str) -> list[dict[str, Any]]:
    scenes = [
        scene
        for scene in catalog.get("assets", {}).get("scenes", []) or []
        if (scene.get("browse") or {}).get("act_segment") == act_segment
    ]
    return sorted(scenes, key=lambda s: parse_tc(s.get("start_tc") or "00:00:00"))


def _neighbor_suggestions(
    catalog: dict[str, Any],
    scene: dict[str, Any],
    *,
    exclude: set[str],
) -> list[dict[str, Any]]:
    act_segment = (scene.get("browse") or {}).get("act_segment")
    if not act_segment:
        return []
    ordered = _cell_scenes_sorted(catalog, act_segment)
    idx = next((i for i, row in enumerate(ordered) if row.get("id") == scene.get("id")), None)
    if idx is None:
        return []
    start = max(0, idx - NEIGHBOR_RADIUS)
    end = min(len(ordered), idx + NEIGHBOR_RADIUS + 1)
    neighbors = ordered[start:idx] + ordered[idx + 1 : end]
    found: dict[str, dict[str, Any]] = {}
    for neighbor in neighbors:
        for name in _scene_characters(neighbor.get("metadata") or {}):
            if name in _STUB_SET:
                continue
            key = name.lower()
            if key in exclude:
                continue
            found[key] = {
                "name": name,
                "character_id": slugify_character_name(name),
                "source": "neighbor",
                "confidence": NEIGHBOR_CONFIDENCE,
                "match": "temporal_neighbor",
                "neighbor_scene_id": neighbor.get("id"),
            }
    return sorted(found.values(), key=lambda row: row["name"].lower())


def suggest_scene_characters(scene_id: str) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    scene = _find_scene(catalog, scene_id)
    if not scene:
        raise ValueError(f"Scene not found: {scene_id}")

    meta = scene.get("metadata") or {}
    flags = _character_flags(meta)
    cast = _load_bible_cast()
    suggestions = _bible_mention_suggestions(scene, cast)
    existing = {row["name"].lower() for row in suggestions}
    existing.update(name.lower() for name in _scene_characters(meta) if name not in _STUB_SET)
    suggestions.extend(_neighbor_suggestions(catalog, scene, exclude=existing))
    suggestions = [row for row in suggestions if row["name"] not in _STUB_SET]

    return {
        "scene_id": scene_id,
        "suggestions": suggestions,
        **flags,
    }