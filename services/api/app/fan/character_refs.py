"""Resolve live character references for fan job plan (PR-CR-1)."""

from __future__ import annotations

import re
from typing import Any

from app.fan.catalog import get_scene, load_fan_catalog
from app.gen.clients.common import presign_creative_source
from app.ops.characters import load_character_taxonomy

LENS_FOCAL_MM = {"wide": 28, "medium": 50, "long": 85}


def _normalize_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def _match_character(characters: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    target = _normalize_name(name)
    if not target:
        return None
    for character in characters:
        if character.get("status") != "live":
            continue
        candidates = [
            character.get("display_name"),
            character.get("id"),
            (character.get("id") or "").replace("-", " "),
        ]
        for candidate in candidates:
            if _normalize_name(str(candidate)) == target:
                return character
            if target in _normalize_name(str(candidate)):
                return character
    return None


def _approved_views(character: dict[str, Any]) -> list[dict[str, Any]]:
    views = []
    for view in character.get("views") or []:
        if view.get("status") in {"anchor_approved", "synthetic_approved"} and view.get("source_key"):
            views.append(view)
    return views


def _pick_views(character: dict[str, Any], fields: dict[str, Any]) -> list[dict[str, Any]]:
    approved = _approved_views(character)
    if not approved:
        return []

    by_slot: dict[str, list[dict[str, Any]]] = {}
    for view in approved:
        by_slot.setdefault(view.get("slot_id", ""), []).append(view)

    output_mode = fields.get("output_mode") or "static"
    source_type = fields.get("source_type") or ""

    if output_mode in {"animated", "long_remix"}:
        tier_a_order = [
            "front",
            "three_quarter_left",
            "profile_left",
            "three_quarter_back_right",
        ]
        picked: list[dict[str, Any]] = []
        for slot_id in tier_a_order:
            slot_views = by_slot.get(slot_id) or []
            if slot_views:
                picked.append(slot_views[0])
        for slot_id in ("high_front", "low_front"):
            slot_views = by_slot.get(slot_id) or []
            if slot_views:
                picked.append(slot_views[0])
        return picked[:5]

    if source_type in {"scene", "trailer", "film"} or fields.get("start_tc"):
        picked = []
        for slot_id in ("front", "three_quarter_left"):
            slot_views = by_slot.get(slot_id) or []
            if slot_views:
                picked.append(slot_views[0])
        closeups = by_slot.get("closeup_front") or []
        if closeups:
            long_shot = next((v for v in closeups if v.get("lens_class") == "long"), closeups[0])
            picked.append(long_shot)
        return picked

    picked = []
    for slot_id in ("front", "three_quarter_left"):
        slot_views = by_slot.get(slot_id) or []
        if slot_views:
            picked.append(slot_views[0])
    return picked


def _scene_character_names(fields: dict[str, Any]) -> list[str]:
    scene_id = fields.get("scene_id")
    if not scene_id:
        asset_id = fields.get("catalog_asset_id") or fields.get("asset_id")
        if asset_id:
            scene_id = asset_id
    if not scene_id:
        return []

    catalog = load_fan_catalog()
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        if scene.get("id") == scene_id:
            names = (scene.get("metadata") or {}).get("characters") or []
            if names:
                return list(names)

    scene = get_scene(scene_id)
    if not scene:
        return []
    return list((scene.get("metadata") or {}).get("characters") or [])


def resolve_character_refs_for_job(fields: dict[str, Any]) -> list[dict[str, Any]]:
    catalog = load_fan_catalog()
    raw = (catalog.get("assets") or {}).get("characters") or []
    if isinstance(raw, dict):
        characters = [v for v in raw.values() if isinstance(v, dict)]
    elif isinstance(raw, list):
        characters = raw
    else:
        characters = []
    if not characters:
        return []

    names = _scene_character_names(fields)
    if not names:
        return []

    taxonomy = load_character_taxonomy()
    slot_labels = {s["slot_id"]: s.get("label", s["slot_id"]) for s in taxonomy.get("slots", [])}

    refs: list[dict[str, Any]] = []
    for name in names:
        character = _match_character(characters, name)
        if not character:
            continue
        views = _pick_views(character, fields)
        if not views:
            continue
        ref_views = []
        for view in views:
            source_key = view.get("source_key")
            if not source_key:
                continue
            try:
                url = presign_creative_source(source_key, expires_in=3600)
            except ValueError:
                continue
            ref_views.append(
                {
                    "slot_id": view.get("slot_id"),
                    "slot_label": slot_labels.get(view.get("slot_id"), view.get("slot_id")),
                    "tier": view.get("tier"),
                    "lens_class": view.get("lens_class"),
                    "framing": view.get("framing"),
                    "url": url,
                    "source_key": source_key,
                }
            )
        if ref_views:
            refs.append(
                {
                    "character_id": character.get("id"),
                    "display_name": character.get("display_name") or name,
                    "views": ref_views,
                }
            )
    return refs


def build_character_consistency_block(refs: list[dict[str, Any]]) -> str:
    if not refs:
        return ""
    parts: list[str] = []
    for ref in refs:
        name = ref.get("display_name") or ref.get("character_id") or "character"
        view_bits = []
        for view in ref.get("views") or []:
            label = view.get("slot_label") or view.get("slot_id")
            lens = view.get("lens_class")
            if lens:
                mm = LENS_FOCAL_MM.get(lens, 50)
                view_bits.append(f"{label} ({lens}, ~{mm}mm)")
            else:
                view_bits.append(label)
        if view_bits:
            parts.append(f"{name}: maintain likeness from reference angles — {', '.join(view_bits)}")
    if not parts:
        return ""
    return "Character consistency — " + "; ".join(parts) + "."