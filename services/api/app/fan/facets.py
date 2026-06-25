"""Browse facet resolution — live metadata vs act/segment stubs (PR-11e-browse-c)."""

from __future__ import annotations

from typing import Any

SEGMENT_MOOD_STUBS: dict[int, list[str]] = {
    1: ["meditative", "establishing", "dreamy"],
    2: ["noir", "tense", "mysterious"],
    3: ["psychedelic", "violent", "climax"],
}

ERA_LOCATION_STUBS: dict[int, list[str]] = {
    1: ["Malibu", "Pacific Coast Highway", "1960s coastline"],
    2: ["The Albatross Hotel", "Lost Hills", "1972 noir streets"],
    3: ["The Lasko House", "Present-day Malibu", "Desert highway"],
}

CHARACTER_STUBS = ["The Director"]

# Legacy bootstrap names — never surface after cast-bible; still filter in suggest.
LEGACY_CHARACTER_STUBS = frozenset({"Alex", "Morgan"})

HERO_TARGET_MIN = 30
HERO_TARGET_MAX = 50
HERO_TARGET_DEFAULT = 40


def catalog_browse_enrichment(catalog: dict[str, Any]) -> dict[str, Any]:
    return catalog.get("browse_enrichment") or {}


def enrichment_mode(catalog: dict[str, Any]) -> str:
    block = catalog_browse_enrichment(catalog)
    if block.get("mode") in {"stub", "live"}:
        return block["mode"]
    pass_level = int(block.get("pass") or 0)
    return "live" if pass_level >= 1 else "stub"


def enrichment_pass(catalog: dict[str, Any]) -> int:
    block = catalog_browse_enrichment(catalog)
    if block.get("pass") is not None:
        return int(block["pass"])
    heroes = [s for s in (catalog.get("assets") or {}).get("scenes") or [] if (s.get("ops") or {}).get("hero_scene")]
    reviewed = sum(1 for s in heroes if not (s.get("ops") or {}).get("needs_review"))
    if reviewed >= max(1, len(heroes) // 2):
        return 1
    return 0


def scene_effective_moods(scene: dict[str, Any], *, mode: str) -> list[str]:
    meta = scene.get("metadata") or {}
    live = [t.strip().lower() for t in (meta.get("mood_tags") or []) if t and str(t).strip()]
    if live and (mode == "live" or meta.get("enrichment_source") == "ops_manual"):
        return live
    if live and (scene.get("ops") or {}).get("hero_scene"):
        return live
    browse = scene.get("browse") or {}
    segment = int(browse.get("segment") or 1)
    return list(SEGMENT_MOOD_STUBS.get(segment, SEGMENT_MOOD_STUBS[2]))


def scene_effective_locations(scene: dict[str, Any], *, mode: str) -> list[str]:
    meta = scene.get("metadata") or {}
    live = [t.strip() for t in (meta.get("locations") or []) if t and str(t).strip()]
    if live and (mode == "live" or meta.get("enrichment_source") == "ops_manual"):
        return live
    if live and (scene.get("ops") or {}).get("hero_scene"):
        return live
    browse = scene.get("browse") or {}
    act = int(browse.get("act") or 1)
    return list(ERA_LOCATION_STUBS.get(act, ERA_LOCATION_STUBS[1]))


def scene_effective_characters(scene: dict[str, Any], *, mode: str) -> list[str]:
    meta = scene.get("metadata") or {}
    live = [t.strip() for t in (meta.get("characters") or []) if t and str(t).strip()]
    if live:
        return live
    if mode == "stub":
        idx = sum(ord(c) for c in (scene.get("id") or "")) % len(CHARACTER_STUBS)
        return [CHARACTER_STUBS[idx]]
    return []


def stub_hero_title(scene: dict[str, Any]) -> str:
    browse = scene.get("browse") or {}
    era = browse.get("era_label") or "Malibu Road"
    segment = browse.get("segment_label") or "Scene"
    start = scene.get("start_tc") or ""
    return f"{era} · {segment} — {start}".strip(" —")


def stub_decode_blurb(scene: dict[str, Any]) -> str:
    browse = scene.get("browse") or {}
    era = browse.get("era_label") or "the film"
    segment = browse.get("segment_label") or "this stretch"
    moods = scene_effective_moods(scene, mode="stub")
    mood = moods[0] if moods else "noir"
    return f"A {mood} moment in {era}'s {segment.lower()} — fan browse placeholder until director hero cut."


def stub_hero_metadata(scene: dict[str, Any]) -> dict[str, Any]:
    return {
        "mood_tags": scene_effective_moods(scene, mode="stub"),
        "locations": scene_effective_locations(scene, mode="stub"),
        "characters": scene_effective_characters(scene, mode="stub"),
        "decode_blurb": stub_decode_blurb(scene),
        "enrichment_source": "hero_stub",
        "enrichment_pass": 0,
    }


def facet_counts(
    scenes: list[dict[str, Any]],
    *,
    mode: str,
) -> dict[str, list[dict[str, Any]]]:
    mood_counts: dict[str, int] = {}
    location_counts: dict[str, int] = {}
    character_counts: dict[str, int] = {}

    for scene in scenes:
        for mood in scene_effective_moods(scene, mode=mode):
            key = mood.lower()
            mood_counts[key] = mood_counts.get(key, 0) + 1
        for loc in scene_effective_locations(scene, mode=mode):
            location_counts[loc] = location_counts.get(loc, 0) + 1
        for char in scene_effective_characters(scene, mode=mode):
            character_counts[char] = character_counts.get(char, 0) + 1

    def rows(mapping: dict[str, int], *, prefix: str) -> list[dict[str, Any]]:
        return [
            {"id": f"{prefix}:{key}", "label": key, "count": count}
            for key, count in sorted(mapping.items(), key=lambda item: (-item[1], item[0]))
            if count > 0
        ]

    return {
        "moods": rows(mood_counts, prefix="mood"),
        "locations": rows(location_counts, prefix="location"),
        "characters": rows(character_counts, prefix="character"),
    }


def scene_matches_facet_filters(
    scene: dict[str, Any],
    *,
    mode: str,
    mood: str | None = None,
    location: str | None = None,
    character: str | None = None,
) -> bool:
    if mood:
        moods = {m.lower() for m in scene_effective_moods(scene, mode=mode)}
        if mood.lower() not in moods:
            return False
    if location:
        locs = {loc.lower() for loc in scene_effective_locations(scene, mode=mode)}
        if location.lower() not in locs:
            return False
    if character:
        chars = {c.lower() for c in scene_effective_characters(scene, mode=mode)}
        if character.lower() not in chars:
            return False
    return True