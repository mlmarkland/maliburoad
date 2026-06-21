"""Guided Remix presets — intent-first Studio persona (PR-guided-remix-presets)."""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.catalog import load_fan_catalog
from app.fan.catalog_api import get_asset
from app.fan.timecode import format_tc, parse_tc, validate_fan_slice
from app.gen.clients.grok_imagine import (
    GROK_EDIT_MAX_SEC,
    GROK_EXTENDER_MAX_ADD_SEC,
    GROK_SHORT_MAX_OUTPUT_SEC,
    normalize_grok_target_for_edit_only,
)

_PRESETS_FILE = "guided-remix-presets.json"

# Scope drives ingest length and Grok chain — style preset must not override these.
GUIDED_SHORT_TRIM_SEC = 6.0
GUIDED_LONGER_TRIM_SEC = 8.0
GUIDED_SHORT_TARGET_SEC = 8
# Scope label "~30–60s": xAI extend input ≤15s/hop — paced chain ≈25s total from ~8s edit.
GUIDED_LONGER_EXTEND_SEC = GROK_EXTENDER_MAX_ADD_SEC


def _data_dir() -> Path:
    base = Path(settings.fan_data_dir)
    if base.is_absolute():
        return base
    return Path(__file__).resolve().parent.parent.parent / base


@lru_cache
def _load_presets_doc() -> dict[str, Any]:
    path = _data_dir() / _PRESETS_FILE
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _public_preset(preset: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": preset["id"],
        "bucket_id": preset.get("bucket_id"),
        "label": preset["label"],
        "description": preset.get("description", ""),
        "default_scope": preset.get("default_scope", "short"),
        "decoder_only": bool(preset.get("decoder_only")),
    }


def list_guided_remix_presets(*, decoder_unlocked: bool = False) -> dict[str, Any]:
    doc = _load_presets_doc()
    scopes = [
        {
            "id": scope["id"],
            "label": scope.get("label", ""),
            "description": scope.get("description", ""),
            "enabled": bool(scope.get("enabled", True)),
        }
        for scope in doc.get("scopes", [])
    ]
    presets = []
    for preset in doc.get("presets", []):
        if preset.get("decoder_only") and not decoder_unlocked:
            continue
        presets.append(_public_preset(preset))

    layers = [
        {
            "id": layer["id"],
            "label": layer.get("label", ""),
            "order": int(layer.get("order", 0)),
        }
        for layer in doc.get("layers", [])
    ]
    layers.sort(key=lambda row: row.get("order", 0))

    buckets = []
    for bucket in doc.get("buckets", []):
        bucket_presets = [p for p in presets if p.get("bucket_id") == bucket["id"]]
        if not bucket_presets:
            continue
        buckets.append(
            {
                "id": bucket["id"],
                "layer_id": bucket.get("layer_id"),
                "grid_row": int(bucket.get("grid_row", 1)),
                "grid_col": int(bucket.get("grid_col", 1)),
                "label": bucket.get("label", ""),
                "short_label": bucket.get("short_label", ""),
                "description": bucket.get("description", ""),
                "preset_count": len(bucket_presets),
            }
        )
    buckets.sort(key=lambda row: (row.get("grid_row", 0), row.get("grid_col", 0)))

    return {
        "version": doc.get("version", "1"),
        "layers": layers,
        "buckets": buckets,
        "scopes": scopes,
        "presets": presets,
    }


def get_guided_remix_bucket(bucket_id: str) -> dict[str, Any] | None:
    for bucket in _load_presets_doc().get("buckets", []):
        if bucket.get("id") == bucket_id:
            return bucket
    return None


def get_guided_remix_preset(preset_id: str, *, decoder_unlocked: bool = False) -> dict[str, Any] | None:
    for preset in _load_presets_doc().get("presets", []):
        if preset.get("id") == preset_id:
            if preset.get("decoder_only") and not decoder_unlocked:
                return None
            return preset
    return None


def resolve_guided_scope(scope_id: str) -> dict[str, Any] | None:
    for scope in _load_presets_doc().get("scopes", []):
        if scope.get("id") == scope_id:
            return scope
    return None


def build_guided_job_plan(
    preset_id: str,
    scope_id: str | None = None,
    *,
    decoder_unlocked: bool = False,
    user_text: str | None = None,
) -> dict[str, Any]:
    preset = get_guided_remix_preset(preset_id, decoder_unlocked=decoder_unlocked)
    if not preset:
        raise ValueError(f"Unknown or locked guided remix preset: {preset_id}")

    scope_key = (scope_id or preset.get("default_scope") or "short").strip()
    scope = resolve_guided_scope(scope_key)
    if not scope:
        raise ValueError(f"Unknown guided remix scope: {scope_key}")
    if not scope.get("enabled", True):
        raise ValueError(f"Guided remix scope not available yet: {scope_key}")

    if scope_key == "short":
        output_mode = "animated"
        trim_sec = GUIDED_SHORT_TRIM_SEC
        target_sec = min(GUIDED_SHORT_TARGET_SEC, GROK_SHORT_MAX_OUTPUT_SEC)
        extend_sec = None
    elif scope_key == "longer":
        output_mode = "long_remix"
        trim_sec = GUIDED_LONGER_TRIM_SEC
        target_sec = None
        extend_sec = min(GUIDED_LONGER_EXTEND_SEC, GROK_EXTENDER_MAX_ADD_SEC)
    else:
        output_mode = preset.get("default_output_mode", "animated")
        trim_sec = float(preset.get("default_trim_sec", GUIDED_SHORT_TRIM_SEC))
        target_sec = min(int(preset.get("default_gen_target_sec", GUIDED_SHORT_TARGET_SEC)), GROK_SHORT_MAX_OUTPUT_SEC)
        extend_sec = None

    plan: dict[str, Any] = {
        "workflow": "guided",
        "guided_preset_id": preset_id,
        "guided_scope": scope_key,
        "style_id": preset.get("style_id", "psychedelic"),
        "output_mode": output_mode,
        "gen_adapter": "grok_imagine",
        "source_type": "scene",
        "user_text": (user_text or "").strip() or None,
        "prompt_fragment": preset.get("prompt_fragment", ""),
        "default_trim_sec": trim_sec,
    }
    if output_mode == "long_remix":
        plan["gen_extend_sec"] = extend_sec
    else:
        plan["gen_target_sec"] = target_sec
    return plan


def _guided_scene_candidates(*, decoder_unlocked: bool) -> list[dict[str, Any]]:
    scenes = load_fan_catalog().get("assets", {}).get("scenes", [])
    visible = [s for s in scenes if decoder_unlocked or not s.get("is_spoiler", False)]
    heroes = [s for s in visible if (s.get("ops") or {}).get("hero_scene")]
    if heroes:
        return sorted(
            heroes,
            key=lambda scene: (
                (scene.get("ops") or {}).get("hero_rank") or 9999,
                scene.get("id", ""),
            ),
        )
    return sorted(visible, key=lambda scene: scene.get("id", ""))


def _guided_scene_pool(
    scope_id: str,
    *,
    decoder_unlocked: bool,
    min_trim_sec: float = 6,
) -> list[dict[str, Any]]:
    candidates = _guided_scene_candidates(decoder_unlocked=decoder_unlocked)
    if not candidates:
        raise ValueError("No scenes available for guided remix")
    if scope_id == "longer":
        return sorted(
            candidates,
            key=lambda scene: (-(scene.get("duration_sec") or 0), scene.get("id", "")),
        )
    if scope_id == "short":
        min_dur = max(4.0, float(min_trim_sec))
        eligible = [s for s in candidates if (s.get("duration_sec") or 0) >= min_dur]
        if eligible:
            return eligible
        return sorted(
            candidates,
            key=lambda scene: (-(scene.get("duration_sec") or 0), scene.get("id", "")),
        )
    return candidates


def _pick_guided_scene(
    scope_id: str,
    preset_id: str,
    *,
    decoder_unlocked: bool,
    scene_id: str | None = None,
    min_trim_sec: float = 6,
    exclude_ids: list[str] | None = None,
    random_pick: bool = False,
) -> dict[str, Any]:
    if scene_id:
        asset = get_asset(scene_id, include_spoilers=decoder_unlocked)
        if not asset:
            raise ValueError(f"Unknown scene_id: {scene_id}")
        if asset.get("is_spoiler") and not decoder_unlocked:
            raise PermissionError("Decoder unlock required for this scene")
        return asset

    pool = _guided_scene_pool(
        scope_id,
        decoder_unlocked=decoder_unlocked,
        min_trim_sec=min_trim_sec,
    )
    if exclude_ids:
        filtered = [scene for scene in pool if scene.get("id") not in exclude_ids]
        if filtered:
            pool = filtered
    if random_pick:
        return random.choice(pool)
    idx = sum(ord(char) for char in preset_id) % len(pool)
    return pool[idx]


def _guided_trim_slice(
    asset: dict[str, Any],
    *,
    scope_id: str,
    trim_sec: float,
    film_duration_sec: float | None,
) -> dict[str, str | float]:
    start_tc = asset.get("start_tc")
    end_tc = asset.get("end_tc")
    if not start_tc or not end_tc:
        raise ValueError(f"Scene {asset.get('id')} has no timecode range")

    start = parse_tc(start_tc)
    end = parse_tc(end_tc)
    # Grok edit accepts ≤8.7s source clips; longer scope adds time via long_remix extend hops.
    effective_trim = min(float(trim_sec), GROK_EDIT_MAX_SEC)
    slice_end = min(start + max(1.0, effective_trim), end)
    return validate_fan_slice(
        format_tc(start),
        format_tc(slice_end),
        film_duration_sec=film_duration_sec,
    )


def _compose_guided_user_text(
    plan: dict[str, Any],
    user_text: str | None,
    *,
    guided_prompt: str | None = None,
) -> str | None:
    base = (guided_prompt or plan.get("prompt_fragment") or "").strip()
    extra = (user_text or "").strip()
    if base and extra:
        combined = f"{base}. {extra}"
        if len(combined) > 380:
            raise ValueError("Combined guided prompt and tweak exceed 380 characters")
        return combined
    return base or extra or None


def resolve_guided_scene_preview(
    preset_id: str,
    *,
    scope_id: str | None = None,
    scene_id: str | None = None,
    exclude_scene_ids: list[str] | None = None,
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    """Pick a guided scene + trim slice for Studio preview before job create."""
    plan = build_guided_job_plan(
        preset_id,
        scope_id,
        decoder_unlocked=decoder_unlocked,
    )
    from app.fan.catalog_api import film_duration_sec, presigned_thumb_url

    trim_sec = float(plan.get("default_trim_sec", 6))
    asset = _pick_guided_scene(
        plan["guided_scope"],
        preset_id,
        decoder_unlocked=decoder_unlocked,
        scene_id=scene_id,
        min_trim_sec=trim_sec,
        exclude_ids=exclude_scene_ids,
        random_pick=not scene_id,
    )
    slice_info = _guided_trim_slice(
        asset,
        scope_id=plan["guided_scope"],
        trim_sec=trim_sec,
        film_duration_sec=film_duration_sec(),
    )
    start = parse_tc(slice_info["start_tc"])
    end = parse_tc(slice_info["end_tc"])
    preview_tc = format_tc(start + (end - start) / 2)
    thumb_key = asset.get("thumb_key")
    title = asset.get("title") or (asset.get("metadata") or {}).get("suggested_title") or asset.get("id")
    return {
        "preset_id": preset_id,
        "guided_scope": plan["guided_scope"],
        "scene_id": asset["id"],
        "title": title,
        "description": asset.get("description", ""),
        "thumb_url": presigned_thumb_url(thumb_key) if thumb_key else None,
        "preview_tc": preview_tc,
        "trim_sec": trim_sec,
        "output_mode": plan.get("output_mode"),
        **slice_info,
    }


def resolve_guided_job(
    preset_id: str,
    *,
    scope_id: str | None = None,
    scene_id: str | None = None,
    aspect: str = "2.39:1",
    user_text: str | None = None,
    guided_prompt: str | None = None,
    audio_mode: str | None = None,
    gen_resolution: str | None = None,
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    plan = build_guided_job_plan(
        preset_id,
        scope_id,
        decoder_unlocked=decoder_unlocked,
        user_text=user_text,
    )
    from app.fan.catalog_api import film_duration_sec

    trim_sec = float(plan.get("default_trim_sec", 6))
    asset = _pick_guided_scene(
        plan["guided_scope"],
        preset_id,
        decoder_unlocked=decoder_unlocked,
        scene_id=scene_id,
        min_trim_sec=trim_sec,
    )
    slice_info = _guided_trim_slice(
        asset,
        scope_id=plan["guided_scope"],
        trim_sec=trim_sec,
        film_duration_sec=film_duration_sec(),
    )

    gen_target_sec = plan.get("gen_target_sec")
    if plan["output_mode"] == "animated" and slice_info.get("duration_sec") is not None:
        trim_dur = int(float(slice_info["duration_sec"]))
        if gen_target_sec is not None and int(gen_target_sec) > trim_dur:
            gen_target_sec = trim_dur

    fields: dict[str, Any] = {
        "workflow": "guided",
        "guided_preset_id": preset_id,
        "guided_scope": plan["guided_scope"],
        "template_id": "scene_clip",
        "style_id": plan["style_id"],
        "aspect": aspect,
        "source_type": "scene",
        "catalog_asset_id": asset["id"],
        "scene_id": asset["id"],
        "output_mode": plan["output_mode"],
        "audio_mode": audio_mode or "retain_if_supported",
        "gen_adapter": plan["gen_adapter"],
        "gen_target_sec": gen_target_sec,
        "gen_extend_sec": plan.get("gen_extend_sec"),
        "gen_resolution": gen_resolution,
        "user_text": _compose_guided_user_text(plan, user_text, guided_prompt=guided_prompt),
        "guided_prompt": (guided_prompt or "").strip() or None,
        **slice_info,
    }
    if plan["output_mode"] == "animated":
        normalize_grok_target_for_edit_only(fields)
    return fields