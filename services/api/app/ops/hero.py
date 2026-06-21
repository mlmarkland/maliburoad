"""PR-11f-hero — auto-bootstrap hero scenes + ops queue (director edits later)."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from app.fan.browse import enrich_catalog_browse
from app.fan.facets import (
    HERO_TARGET_DEFAULT,
    HERO_TARGET_MAX,
    HERO_TARGET_MIN,
    catalog_browse_enrichment,
    enrichment_mode,
    enrichment_pass,
    stub_decode_blurb,
    stub_hero_metadata,
    stub_hero_title,
)
from app.ops.catalog import load_mutable_catalog, publish_catalog

CELL_KEYS = [f"A{a}.{s}" for a in range(1, 4) for s in range(1, 4)]


def _slugify(title: str, asset_id: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:48]
    return base or asset_id


def _hero_scenes(catalog: dict[str, Any]) -> list[dict[str, Any]]:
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


def _scene_score(scene: dict[str, Any]) -> float:
    ops = scene.get("ops") or {}
    duration = float(scene.get("duration_sec") or 0)
    score = 0.0
    if ops.get("pinned_as_preset_scene"):
        score += 50
    if not scene.get("is_spoiler"):
        score += 20
    if 5 <= duration <= 45:
        score += 15
    elif duration < 5:
        score += 5
    if ops.get("needs_review"):
        score += 3
    return score


def _pick_heroes(scenes: list[dict[str, Any]], *, target: int = HERO_TARGET_DEFAULT) -> list[dict[str, Any]]:
    target = max(HERO_TARGET_MIN, min(HERO_TARGET_MAX, target))
    eligible = [s for s in scenes if not s.get("is_spoiler")]
    per_cell = max(3, target // len(CELL_KEYS))
    picked: list[dict[str, Any]] = []
    picked_ids: set[str] = set()

    by_cell: dict[str, list[dict[str, Any]]] = {key: [] for key in CELL_KEYS}
    for scene in eligible:
        key = (scene.get("browse") or {}).get("act_segment")
        if key in by_cell:
            by_cell[key].append(scene)

    for key in CELL_KEYS:
        ranked = sorted(by_cell[key], key=_scene_score, reverse=True)
        for scene in ranked[:per_cell]:
            if scene["id"] not in picked_ids:
                picked.append(scene)
                picked_ids.add(scene["id"])
            if len(picked) >= target:
                return picked[:target]

    if len(picked) < target:
        extras = sorted(
            [s for s in eligible if s["id"] not in picked_ids],
            key=_scene_score,
            reverse=True,
        )
        for scene in extras:
            picked.append(scene)
            picked_ids.add(scene["id"])
            if len(picked) >= target:
                break
    return picked[:target]


def _apply_hero_stub(scene: dict[str, Any], *, rank: int) -> None:
    ops = scene.setdefault("ops", {})
    meta = scene.setdefault("metadata", {})
    stub_meta = stub_hero_metadata(scene)
    ops["hero_scene"] = True
    ops["hero_rank"] = rank
    ops["needs_review"] = True
    if not (scene.get("title") or "").strip() or scene["title"].lower().startswith("scene "):
        scene["title"] = stub_hero_title(scene)
    for key, value in stub_meta.items():
        if key == "decode_blurb":
            if not meta.get("decode_blurb"):
                meta["decode_blurb"] = value
        elif not meta.get(key):
            meta[key] = value


def bootstrap_hero_scenes(*, force: bool = False, target: int = HERO_TARGET_DEFAULT) -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    existing = _hero_scenes(catalog)
    if existing and not force:
        return hero_summary(catalog)

    scenes = (catalog.get("assets") or {}).get("scenes") or []
    if force:
        for scene in scenes:
            ops = scene.get("ops") or {}
            if ops.get("hero_scene"):
                ops.pop("hero_scene", None)
                ops.pop("hero_rank", None)

    picks = _pick_heroes(scenes, target=target)
    for rank, scene in enumerate(picks, start=1):
        _apply_hero_stub(scene, rank=rank)

    reviewed = 0
    block = catalog.setdefault("browse_enrichment", {})
    block.update({
        "pass": 0,
        "mode": "stub",
        "hero_target": len(picks),
        "hero_bootstrapped_at": catalog.get("updatedAt"),
        "hero_reviewed": reviewed,
        "note": "Auto hero stub — refine titles/tags in Ops › Hero scenes",
    })
    published = publish_catalog(catalog)
    return hero_summary(published)


def hero_summary(catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    catalog = catalog or enrich_catalog_browse(load_mutable_catalog())
    heroes = _hero_scenes(catalog)
    reviewed = sum(1 for s in heroes if not (s.get("ops") or {}).get("needs_review"))
    block = catalog_browse_enrichment(catalog)
    return {
        "hero_count": len(heroes),
        "hero_reviewed": reviewed,
        "hero_target": block.get("hero_target") or HERO_TARGET_DEFAULT,
        "enrichment_pass": enrichment_pass(catalog),
        "facets_mode": enrichment_mode(catalog),
        "browse_enrichment": deepcopy(block),
        "heroes": [
            {
                "id": s.get("id"),
                "title": s.get("title"),
                "start_tc": s.get("start_tc"),
                "end_tc": s.get("end_tc"),
                "duration_sec": s.get("duration_sec"),
                "browse": deepcopy(s.get("browse") or {}),
                "ops": {
                    "hero_rank": (s.get("ops") or {}).get("hero_rank"),
                    "needs_review": (s.get("ops") or {}).get("needs_review"),
                    "pinned_as_preset_scene": (s.get("ops") or {}).get("pinned_as_preset_scene"),
                    "sort_order": (s.get("ops") or {}).get("sort_order"),
                    "seo_slug": (s.get("ops") or {}).get("seo_slug"),
                    "seo_published": (s.get("ops") or {}).get("seo_published"),
                },
                "metadata": {
                    "decode_blurb": (s.get("metadata") or {}).get("decode_blurb"),
                    "marketing_blurb": (s.get("metadata") or {}).get("marketing_blurb"),
                    "mood_tags": (s.get("metadata") or {}).get("mood_tags") or [],
                    "locations": (s.get("metadata") or {}).get("locations") or [],
                    "characters": (s.get("metadata") or {}).get("characters") or [],
                    "enrichment_source": (s.get("metadata") or {}).get("enrichment_source"),
                },
            }
            for s in heroes
        ],
    }


def patch_hero_scene(asset_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    from app.ops.catalog import _find_asset, publish_catalog

    catalog = enrich_catalog_browse(load_mutable_catalog())
    collection, index, asset = _find_asset(catalog, asset_id)
    if not asset or collection != "scenes":
        raise ValueError(f"Unknown hero scene: {asset_id}")
    if not (asset.get("ops") or {}).get("hero_scene"):
        raise ValueError(f"Asset is not in hero queue: {asset_id}")

    if patch.get("title"):
        asset["title"] = patch["title"].strip()
        ops = asset.setdefault("ops", {})
        if not ops.get("seo_published"):
            ops["seo_slug"] = _slugify(asset["title"], asset_id)

    if patch.get("ops"):
        asset.setdefault("ops", {})
        for key in (
            "needs_review",
            "hero_rank",
            "pinned_as_preset_scene",
            "sort_order",
            "seo_slug",
            "seo_published",
        ):
            if key in patch["ops"] and patch["ops"][key] is not None:
                asset["ops"][key] = patch["ops"][key]
        if patch["ops"].get("seo_published") is True:
            if asset.get("is_spoiler"):
                raise ValueError("Cannot publish spoiler scenes to SEO")
            if (asset.get("ops") or {}).get("needs_review"):
                raise ValueError("Cannot publish hero scenes that still need review")

    if patch.get("metadata"):
        asset.setdefault("metadata", {})
        meta_patch = patch["metadata"]
        for key in ("decode_blurb", "marketing_blurb", "scene_type"):
            if key in meta_patch:
                asset["metadata"][key] = meta_patch[key]
        for key in ("mood_tags", "locations", "characters"):
            if key in meta_patch and meta_patch[key] is not None:
                asset["metadata"][key] = meta_patch[key]
        if any(
            meta_patch.get(k)
            for k in ("decode_blurb", "mood_tags", "locations", "characters")
        ):
            asset["metadata"]["enrichment_source"] = "ops_manual"
            asset["metadata"]["enrichment_pass"] = max(
                int(asset["metadata"].get("enrichment_pass") or 0), 1
            )

    if patch.get("mark_reviewed"):
        asset.setdefault("ops", {})
        asset["ops"]["needs_review"] = False
        if asset["ops"].get("hero_rank") is not None:
            asset["ops"]["sort_order"] = asset["ops"]["hero_rank"]
        asset["ops"].setdefault("pinned_as_preset_scene", True)
        if not asset["ops"].get("seo_slug"):
            asset["ops"]["seo_slug"] = _slugify(asset.get("title") or "", asset_id)

    catalog["assets"][collection][index] = asset
    heroes = _hero_scenes(catalog)
    reviewed = sum(1 for s in heroes if not (s.get("ops") or {}).get("needs_review"))
    block = catalog.setdefault("browse_enrichment", {})
    block["hero_reviewed"] = reviewed
    if reviewed >= max(1, len(heroes) // 2):
        block["pass"] = 1
        block["mode"] = "live"
    published = publish_catalog(catalog)
    _, _, updated = _find_asset(published, asset_id)
    return {"asset": deepcopy(updated), "summary": hero_summary(published), "updatedAt": published["updatedAt"]}


def next_hero_for_review(catalog: dict[str, Any] | None = None) -> dict[str, Any] | None:
    catalog = catalog or enrich_catalog_browse(load_mutable_catalog())
    pending = [s for s in _hero_scenes(catalog) if (s.get("ops") or {}).get("needs_review")]
    return deepcopy(pending[0]) if pending else None