"""Character name typeahead and scene suggestion for ops HITL editors."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from app.fan.facets import CHARACTER_STUBS
from app.ops.catalog import load_mutable_catalog
from app.ops.character_utils import slugify_character_name
from app.ops.characters import load_cast_bible

NEIGHBOR_RADIUS = 2

_STUB_SET = frozenset(CHARACTER_STUBS)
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

    for row in catalog.get("assets", {}).get("characters", []) or []:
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