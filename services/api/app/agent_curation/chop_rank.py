"""PR-AC-2 — chop/rank agent: ensure hero set + ranks; promote top non-heroes if thin."""
from __future__ import annotations

from typing import Any

from app.ops.hero import _pick_heroes, _scene_score


def apply_chop_rank(
    catalog: dict[str, Any],
    *,
    max_heroes: int = 40,
    autopublish: bool = True,
) -> dict[str, Any]:
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    stats = {
        "heroes_before": len(heroes),
        "ranks_set": 0,
        "heroes_added": 0,
    }

    # Re-rank existing heroes by score
    ranked = sorted(heroes, key=_scene_score, reverse=True)
    for i, scene in enumerate(ranked, start=1):
        ops = scene.setdefault("ops", {})
        if ops.get("hero_rank") != i:
            ops["hero_rank"] = i
            ops["sort_order"] = i
            stats["ranks_set"] += 1

    # Grow hero set toward max if thin (never exceed max_heroes)
    if len(heroes) < max_heroes and autopublish:
        picks = _pick_heroes(scenes, target=max_heroes)
        existing_ids = {s.get("id") for s in heroes}
        for scene in picks:
            if len(heroes) + stats["heroes_added"] >= max_heroes:
                break
            if scene.get("id") in existing_ids:
                continue
            ops = scene.setdefault("ops", {})
            if ops.get("hero_scene"):
                continue
            ops["hero_scene"] = True
            ops["hero_rank"] = len(heroes) + stats["heroes_added"] + 1
            ops["needs_review"] = False  # D: autopublish
            ops["sort_order"] = ops["hero_rank"]
            stats["heroes_added"] += 1
            existing_ids.add(scene.get("id"))

    # Cap: demote lowest-score heroes beyond max_heroes
    all_heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    if len(all_heroes) > max_heroes:
        keep_ids = {
            s.get("id")
            for s in sorted(all_heroes, key=_scene_score, reverse=True)[:max_heroes]
        }
        for scene in all_heroes:
            if scene.get("id") not in keep_ids:
                ops = scene.setdefault("ops", {})
                ops["hero_scene"] = False
                ops.pop("seo_published", None)
                stats["heroes_demoted"] = stats.get("heroes_demoted", 0) + 1
        all_heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]

    # Re-rank after cap
    for i, scene in enumerate(sorted(all_heroes, key=_scene_score, reverse=True), start=1):
        ops = scene.setdefault("ops", {})
        ops["hero_rank"] = i
        ops["sort_order"] = i

    be = catalog.setdefault("browse_enrichment", {})
    be["hero_target"] = max_heroes
    be["agent_curation_ac2_at"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    stats["heroes_after"] = len(all_heroes)
    return {
        "stats": stats,
        "field_writes": stats["ranks_set"] + stats["heroes_added"] + stats.get("heroes_demoted", 0),
        "agent": "chop_rank",
    }
