"""PR-11f-full — principal enrichment queue (886 scenes, use-case driven)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.fan.browse import enrich_catalog_browse
from app.fan.facets import (
    enrichment_mode,
    enrichment_pass,
    stub_decode_blurb,
    stub_hero_metadata,
    stub_hero_title,
)
from app.ops.catalog import load_mutable_catalog, publish_catalog

CELL_KEYS = [f"A{a}.{s}" for a in range(1, 4) for s in range(1, 4)]
BATCH_STUB_MAX = 50


def _scenes(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    return (catalog.get("assets") or {}).get("scenes") or []


def enrichment_summary() -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    scenes = _scenes(catalog)
    heroes = sum(1 for s in scenes if (s.get("ops") or {}).get("hero_scene"))
    needs_review = sum(1 for s in scenes if (s.get("ops") or {}).get("needs_review"))
    enriched_manual = sum(
        1
        for s in scenes
        if (s.get("metadata") or {}).get("enrichment_source") == "ops_manual"
    )
    cell_counts = {key: 0 for key in CELL_KEYS}
    cell_review = {key: 0 for key in CELL_KEYS}
    for scene in scenes:
        key = (scene.get("browse") or {}).get("act_segment")
        if key in cell_counts:
            cell_counts[key] += 1
            if (scene.get("ops") or {}).get("needs_review"):
                cell_review[key] += 1
    block = catalog.get("browse_enrichment") or {}
    return {
        "total_scenes": len(scenes),
        "hero_count": heroes,
        "needs_review": needs_review,
        "enriched_manual": enriched_manual,
        "enrichment_pass": enrichment_pass(catalog),
        "facets_mode": enrichment_mode(catalog),
        "cell_counts": cell_counts,
        "cell_needs_review": cell_review,
        "browse_enrichment": deepcopy(block),
        "use_cases": [
            "review_cell — filter act×segment, mark reviewed & next",
            "stub_cell — apply mood/location/decode stubs to unscenes in cell (batch ≤50)",
            "hero_lane — 30–50 hero scenes in Hero tab (auto-bootstrapped)",
            "search_title — enrich title/decode for browse recognition",
        ],
    }


def _scene_row(scene: dict[str, Any]) -> dict[str, Any]:
    meta = scene.get("metadata") or {}
    ops = scene.get("ops") or {}
    return {
        "id": scene.get("id"),
        "title": scene.get("title"),
        "start_tc": scene.get("start_tc"),
        "end_tc": scene.get("end_tc"),
        "duration_sec": scene.get("duration_sec"),
        "browse": deepcopy(scene.get("browse") or {}),
        "ops": {
            "needs_review": ops.get("needs_review"),
            "hero_scene": ops.get("hero_scene"),
            "hero_rank": ops.get("hero_rank"),
            "pinned_as_preset_scene": ops.get("pinned_as_preset_scene"),
        },
        "metadata": {
            "decode_blurb": meta.get("decode_blurb"),
            "mood_tags": meta.get("mood_tags") or [],
            "locations": meta.get("locations") or [],
            "characters": meta.get("characters") or [],
            "scene_type": meta.get("scene_type"),
            "enrichment_source": meta.get("enrichment_source"),
            "enrichment_pass": meta.get("enrichment_pass"),
        },
    }


def enrichment_queue(
    *,
    act: int | None = None,
    segment: int | None = None,
    needs_review: bool | None = None,
    hero_only: bool = False,
    q: str | None = None,
    limit: int = 40,
    offset: int = 0,
) -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    scenes = _scenes(catalog)
    filtered = scenes
    if act is not None:
        filtered = [s for s in filtered if (s.get("browse") or {}).get("act") == act]
    if segment is not None:
        filtered = [s for s in filtered if (s.get("browse") or {}).get("segment") == segment]
    if needs_review is not None:
        filtered = [
            s
            for s in filtered
            if bool((s.get("ops") or {}).get("needs_review")) == needs_review
        ]
    if hero_only:
        filtered = [s for s in filtered if (s.get("ops") or {}).get("hero_scene")]
    if q:
        needle = q.strip().lower()
        filtered = [
            s
            for s in filtered
            if needle in (s.get("id") or "").lower()
            or needle in (s.get("title") or "").lower()
            or needle in ((s.get("metadata") or {}).get("decode_blurb") or "").lower()
        ]
    filtered.sort(
        key=lambda s: (
            not (s.get("ops") or {}).get("hero_scene"),
            (s.get("ops") or {}).get("needs_review") is False,
            (s.get("ops") or {}).get("hero_rank") or 9999,
            s.get("start_tc") or "",
            s.get("id") or "",
        )
    )
    total = len(filtered)
    page = filtered[offset : offset + limit]
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "scenes": [_scene_row(s) for s in page],
    }


def apply_stub_enrichment(
    *,
    act: int | None = None,
    segment: int | None = None,
    scene_ids: list[str] | None = None,
    max_count: int = BATCH_STUB_MAX,
) -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    scenes = _scenes(catalog)
    targets: list[dict[str, Any]] = []
    if scene_ids:
        id_set = set(scene_ids)
        targets = [s for s in scenes if s.get("id") in id_set]
    elif act is not None and segment is not None:
        key = f"A{act}.{segment}"
        targets = [
            s
            for s in scenes
            if (s.get("browse") or {}).get("act_segment") == key
            and (s.get("metadata") or {}).get("enrichment_source") != "ops_manual"
        ]
    else:
        raise ValueError("Provide scene_ids or act+segment")

    applied = 0
    for scene in targets[:max_count]:
        meta = scene.setdefault("metadata", {})
        if meta.get("enrichment_source") == "ops_manual":
            continue
        stub = stub_hero_metadata(scene)
        if not meta.get("decode_blurb"):
            meta["decode_blurb"] = stub["decode_blurb"]
        if not meta.get("mood_tags"):
            meta["mood_tags"] = stub["mood_tags"]
        if not meta.get("locations"):
            meta["locations"] = stub["locations"]
        if not meta.get("characters"):
            meta["characters"] = stub["characters"]
        meta["enrichment_source"] = meta.get("enrichment_source") or "enrichment_stub"
        if not (scene.get("title") or "").strip() or str(scene.get("title", "")).lower().startswith("scene "):
            scene["title"] = stub_hero_title(scene)
        scene.setdefault("ops", {})
        scene["ops"]["needs_review"] = True
        applied += 1

    published = publish_catalog(catalog)
    return {
        "applied": applied,
        "summary": enrichment_summary(),
        "updatedAt": published["updatedAt"],
    }