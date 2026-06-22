"""Canonical hero scene selection — shared by ops API and swarm Lambda."""

from __future__ import annotations

from typing import Any

SEGMENT_MOOD_HINTS: dict[str, set[str]] = {
    "cult-indie": {"meditative", "establishing", "dreamy", "noir"},
    "psychedelic": {"psychedelic", "violent", "climax", "tense"},
    "neo-noir": {"noir", "tense", "mysterious", "dreamy"},
}

DEFAULT_SWARM_SEGMENT = "cult-indie"


def hero_scenes(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """Ops queue order — matches app.ops.hero._hero_scenes."""
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    heroes.sort(
        key=lambda s: (
            (s.get("ops") or {}).get("hero_rank") is None,
            (s.get("ops") or {}).get("hero_rank") or 9999,
            s.get("start_tc") or "",
            s.get("id") or "",
        )
    )
    return heroes


def mood_overlap_score(scene: dict[str, Any], segment: str) -> int:
    hints = SEGMENT_MOOD_HINTS.get(segment, SEGMENT_MOOD_HINTS[DEFAULT_SWARM_SEGMENT])
    moods = {
        str(tag).strip().lower()
        for tag in ((scene.get("metadata") or {}).get("mood_tags") or [])
        if tag
    }
    return len(moods & hints)


def pick_swarm_hero(catalog: dict[str, Any], segment: str) -> dict[str, Any] | None:
    """Mood-matched hero for swarm HITL bundles (non-spoiler)."""
    heroes = [h for h in hero_scenes(catalog) if not h.get("is_spoiler")]
    if not heroes:
        return None
    ranked = sorted(
        heroes,
        key=lambda scene: (
            -mood_overlap_score(scene, segment),
            (scene.get("ops") or {}).get("needs_review", True),
            (scene.get("ops") or {}).get("hero_rank") or 9999,
        ),
    )
    return ranked[0]