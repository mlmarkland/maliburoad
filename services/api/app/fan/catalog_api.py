"""PR-11c catalog endpoints: manifest, presets, assets, job resolution."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Literal

from app.config import settings
from app.fan.browse import browse_summary_counts, build_placeholder_acts, enrich_catalog_browse
from app.fan.facets import enrichment_mode, enrichment_pass, facet_counts
from app.fan.catalog import get_template, load_fan_catalog
from app.fan.timecode import (
    MAX_FAN_SLICE_SEC,
    clamp_fan_slice,
    format_tc,
    parse_tc,
    validate_fan_slice,
)
from app.gen.clients.grok_imagine import GROK_EDIT_MAX_SEC

AssetType = Literal["still", "onesheet", "scene", "trailer"]
SOURCE_TYPES = {"still", "onesheet", "scene", "trailer", "film"}
FILM_FULL_ID = "__film_full__"
MAX_FILM_SLICE_SEC = 600
COLLECTIONS = {
    "still": "stills",
    "onesheet": "onesheets",
    "scene": "scenes",
    "trailer": "trailers",
}


def decoder_unlocked(*, cookie_header: str | None = None, decoder_header: str | None = None) -> bool:
    if decoder_header == "1":
        return True
    if not cookie_header:
        return False
    return any(p.strip() in {"maliburoad_decoder=1", "maliburoad_decoder=true"} for p in cookie_header.split(";"))


def _public_asset(asset: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(asset)
    out.pop("source_key", None)
    out.pop("mezzanine_playlist", None)
    meta = out.get("metadata")
    if isinstance(meta, dict):
        meta = deepcopy(meta)
        meta.pop("content_hash", None)
        out["metadata"] = meta
    return out


def _sort_scenes(scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def key(scene: dict[str, Any]) -> tuple:
        ops = scene.get("ops") or {}
        hero = 0 if ops.get("hero_scene") and not ops.get("needs_review") else 1
        hero_rank = ops.get("hero_rank") if hero == 0 else 9999
        order = ops.get("sort_order")
        return (hero, hero_rank, order is None, order or 9999, scene.get("id", ""))

    return sorted(scenes, key=key)


def get_asset(asset_id: str, *, include_spoilers: bool = True) -> dict[str, Any] | None:
    assets = load_fan_catalog().get("assets", {})
    for collection in ("stills", "onesheets", "trailers", "scenes"):
        for asset in assets.get(collection, []):
            if asset.get("id") == asset_id:
                if not include_spoilers and asset.get("is_spoiler"):
                    return None
                return deepcopy(asset)
    return None


def get_preset(preset_id: str) -> dict[str, Any] | None:
    for preset in load_fan_catalog().get("presets", []):
        if preset.get("id") == preset_id:
            return deepcopy(preset)
    return None


def _catalog_with_browse() -> dict[str, Any]:
    return enrich_catalog_browse(deepcopy(load_fan_catalog()))


QUICK_SCENE_LIMIT = 7


def _quick_scene_list(scenes: list[dict[str, Any]], *, decoder_unlocked: bool) -> list[dict[str, Any]]:
    visible = [s for s in scenes if decoder_unlocked or not s.get("is_spoiler", False)]
    sorted_scenes = _sort_scenes(visible)

    def pinned_key(scene: dict[str, Any]) -> tuple[int, int, str]:
        ops = scene.get("ops") or {}
        pinned = 0 if ops.get("pinned_as_preset_scene") else 1
        order = ops.get("sort_order")
        order_key = order if order is not None else 9999
        created = (scene.get("metadata") or {}).get("created_at") or ""
        return (pinned, order_key, created)

    ranked = sorted(sorted_scenes, key=pinned_key)
    return ranked[:QUICK_SCENE_LIMIT]


def list_catalog(*, lite: bool = False) -> dict[str, Any]:
    catalog = _catalog_with_browse()
    assets = catalog.get("assets", {})
    all_scenes = assets.get("scenes", [])
    public = {
        "stills": [_public_asset(a) for a in assets.get("stills", [])],
        "onesheets": [_public_asset(a) for a in assets.get("onesheets", [])],
        "trailers": [_public_asset(a) for a in assets.get("trailers", [])],
        "scenes": [] if lite else [_public_asset(a) for a in _sort_scenes(all_scenes)],
        "scene_count": len(all_scenes),
    }
    film = assets.get("film") or {}
    if film.get("mezzanine"):
        mezz = film["mezzanine"]
        mezz_public: dict[str, Any] = {
            "id": mezz.get("id"),
            "duration_sec": mezz.get("duration_sec"),
            "fps": mezz.get("fps"),
            "resolution": mezz.get("resolution"),
        }
        if mezz.get("active_profile"):
            mezz_public["active_profile"] = mezz["active_profile"]
        public["film"] = {
            "mezzanine": mezz_public,
            "acts": film.get("acts", []),
            "acts_mode": film.get("acts_mode", "placeholder_thirds"),
            "full": {"is_spoiler": True, "available_after_decoder": True},
        }
    mode = enrichment_mode(catalog)
    return {
        "version": catalog.get("version"),
        "updatedAt": catalog.get("updatedAt"),
        "assets": public,
        "presets": catalog.get("presets", []),
        "browse_enrichment": {
            "pass": enrichment_pass(catalog),
            "mode": mode,
        },
    }


def list_presets() -> dict[str, Any]:
    presets = [p for p in load_fan_catalog().get("presets", []) if p.get("featured", True)]
    presets.sort(key=lambda p: (p.get("sort") is None, p.get("sort", 9999), p.get("id", "")))
    return {"presets": presets}


_browse_summary_cache: dict[tuple[bool, str], dict[str, Any]] = {}


def browse_summary(*, decoder_unlocked: bool = False) -> dict[str, Any]:
    catalog = _catalog_with_browse()
    cache_key = (decoder_unlocked, str(catalog.get("version") or catalog.get("updatedAt") or ""))
    cached = _browse_summary_cache.get(cache_key)
    if cached is not None:
        return deepcopy(cached)
    film = (catalog.get("assets") or {}).get("film") or {}
    duration = float((film.get("mezzanine") or {}).get("duration_sec") or 5914.0)
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts, _ = build_placeholder_acts(
        duration_sec=duration,
        acts_mode=acts_mode,
        director_acts=film.get("acts") if acts_mode == "director_cuts" else None,
    )
    scenes = catalog.get("assets", {}).get("scenes") or []
    if not decoder_unlocked:
        scenes = [s for s in scenes if not s.get("is_spoiler")]
    counts = browse_summary_counts(scenes, acts=acts)
    mode = enrichment_mode(catalog)
    result = {
        "acts_mode": acts_mode,
        "counts": counts,
        "total": len(scenes),
        "enrichment_pass": enrichment_pass(catalog),
        "facets_mode": mode,
    }
    if len(_browse_summary_cache) > 4:
        _browse_summary_cache.clear()
    _browse_summary_cache[cache_key] = deepcopy(result)
    return result


def browse_facets(*, decoder_unlocked: bool = False) -> dict[str, Any]:
    catalog = _catalog_with_browse()
    scenes = catalog.get("assets", {}).get("scenes") or []
    if not decoder_unlocked:
        scenes = [s for s in scenes if not s.get("is_spoiler")]
    mode = enrichment_mode(catalog)
    facets = facet_counts(scenes, mode=mode)
    return {
        "enrichment_pass": enrichment_pass(catalog),
        "facets_mode": mode,
        "stub_note": (
            "Mood and location chips use act/segment placeholders until hero scenes are reviewed in Ops."
            if mode == "stub"
            else None
        ),
        **facets,
    }


def list_assets(
    *,
    asset_type: AssetType | None = None,
    decoder_unlocked: bool = False,
    quick: bool = False,
) -> dict[str, Any]:
    assets = _catalog_with_browse().get("assets", {})

    def scenes(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        visible = [s for s in items if decoder_unlocked or not s.get("is_spoiler", False)]
        if quick:
            picked = _quick_scene_list(visible, decoder_unlocked=decoder_unlocked)
            return [_public_asset(s) for s in picked]
        return [_public_asset(s) for s in _sort_scenes(visible)]

    if asset_type:
        items = assets.get(COLLECTIONS[asset_type], [])
        if asset_type == "scene":
            items = scenes(items)
        else:
            items = [_public_asset(a) for a in items]
        return {"type": asset_type, "assets": items}

    return {
        "assets": {
            "stills": [_public_asset(a) for a in assets.get("stills", [])],
            "onesheets": [_public_asset(a) for a in assets.get("onesheets", [])],
            "trailers": [_public_asset(a) for a in assets.get("trailers", [])],
            "scenes": scenes(assets.get("scenes", [])),
        }
    }


def presigned_thumb_url(thumb_key: str, *, expires_in: int = 3600) -> str:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.creative_source_bucket, "Key": thumb_key},
        ExpiresIn=expires_in,
    )


def resolve_film_full_asset(*, decoder_unlocked: bool) -> dict[str, Any]:
    if not decoder_unlocked:
        raise PermissionError("Decoder unlock required for full film")
    catalog = load_fan_catalog()
    film = (catalog.get("assets") or {}).get("film") or {}
    mezzanine = film.get("mezzanine") or {}
    if not mezzanine:
        raise ValueError("Full film mezzanine not available")
    duration = float(mezzanine.get("duration_sec") or 5880)
    return {
        "id": FILM_FULL_ID,
        "source_type": "film",
        "title": "Full feature",
        "is_spoiler": True,
        "virtual": True,
        "duration_sec": duration,
        "start_tc": "00:00:00",
        "end_tc": format_tc(duration),
        "allowedTemplates": ["scene_clip"],
    }


def film_duration_sec() -> float | None:
    catalog = load_fan_catalog()
    film = (catalog.get("assets") or {}).get("film") or {}
    mezzanine = film.get("mezzanine") or {}
    duration = mezzanine.get("duration_sec")
    return float(duration) if duration is not None else None


def asset_timeline(asset_id: str, *, decoder_unlocked: bool = False) -> dict[str, Any]:
    if asset_id == FILM_FULL_ID:
        asset = resolve_film_full_asset(decoder_unlocked=decoder_unlocked)
    else:
        asset = get_asset(asset_id, include_spoilers=decoder_unlocked)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    if asset.get("is_spoiler") and not decoder_unlocked:
        raise PermissionError("Decoder unlock required for this asset")

    source_type = asset.get("source_type", "scene")
    if source_type not in {"scene", "trailer", "film"}:
        raise ValueError(f"Timeline not available for source_type: {source_type}")

    film_dur = film_duration_sec()
    max_slice = MAX_FILM_SLICE_SEC if source_type == "film" else MAX_FAN_SLICE_SEC

    if source_type == "film":
        bounds_start = "00:00:00"
        bounds_end = format_tc(film_dur or max_slice)
        default_end = min(max_slice, film_dur or max_slice)
        default = validate_fan_slice(
            bounds_start,
            format_tc(default_end),
            film_duration_sec=film_dur,
            max_slice_sec=max_slice,
        )
    else:
        bounds_start = asset.get("start_tc")
        bounds_end = asset.get("end_tc")
        if not bounds_start or not bounds_end:
            raise ValueError(f"Asset {asset_id} has no timecode range")
        default = validate_fan_slice(
            bounds_start,
            bounds_end,
            film_duration_sec=film_dur,
            max_slice_sec=max_slice,
        )
    return {
        "asset_id": asset_id,
        "source_type": source_type,
        "title": asset.get("title") or asset.get("metadata", {}).get("suggested_title"),
        "film_duration_sec": film_dur,
        "max_slice_sec": max_slice,
        "grok_short_video_max_sec": GROK_EDIT_MAX_SEC,
        "default": default,
        "bounds": {
            "start_tc": format_tc(parse_tc(bounds_start)),
            "end_tc": format_tc(parse_tc(bounds_end)),
            "min_duration_sec": 1.0,
            "max_duration_sec": max_slice,
        },
    }


def batch_thumb_urls(asset_ids: list[str]) -> dict[str, Any]:
    thumbs: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for raw_id in asset_ids:
        try:
            thumbs.append(asset_thumb_url(raw_id))
        except ValueError as exc:
            errors.append({"asset_id": raw_id, "error": str(exc)})
    return {"thumbs": thumbs, "errors": errors}


_ASSET_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")


def validate_asset_id(asset_id: str) -> str:
    asset_id = (asset_id or "").strip()
    if not asset_id or not _ASSET_ID_RE.fullmatch(asset_id):
        raise ValueError(f"Invalid asset_id: {asset_id}")
    return asset_id


def asset_thumb_url(asset_id: str) -> dict[str, Any]:
    asset_id = validate_asset_id(asset_id)
    asset = get_asset(asset_id, include_spoilers=True)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    thumb_key = asset.get("thumb_key")
    if not thumb_key:
        raise ValueError(f"Asset {asset_id} has no thumb_key")
    return {
        "asset_id": asset_id,
        "url": presigned_thumb_url(thumb_key),
        "expires_in": 3600,
    }


def asset_loop_preview_url(asset_id: str) -> dict[str, Any]:
    asset_id = validate_asset_id(asset_id)
    asset = get_asset(asset_id, include_spoilers=True)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    loop_key = asset.get("loop_preview_key")
    if not loop_key:
        raise ValueError(f"Asset {asset_id} has no loop_preview_key")
    return {
        "asset_id": asset_id,
        "url": presigned_thumb_url(loop_key),
        "expires_in": 3600,
        "start_tc": asset.get("start_tc"),
        "end_tc": asset.get("end_tc"),
        "duration_sec": asset.get("duration_sec"),
    }


def batch_loop_preview_urls(asset_ids: list[str]) -> dict[str, Any]:
    loops: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for raw_id in asset_ids:
        try:
            loops.append(asset_loop_preview_url(raw_id))
        except ValueError as exc:
            errors.append({"asset_id": raw_id, "error": str(exc)})
    return {"loops": loops, "errors": errors}


def _resolve_asset(source_type: str, asset_id: str, *, decoder_unlocked: bool) -> dict[str, Any]:
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Invalid source_type: {source_type}")
    if asset_id == FILM_FULL_ID or source_type == "film":
        if asset_id != FILM_FULL_ID:
            raise ValueError(f"Unknown film asset_id: {asset_id}")
        return resolve_film_full_asset(decoder_unlocked=decoder_unlocked)
    asset = get_asset(asset_id, include_spoilers=decoder_unlocked)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    if asset.get("source_type", source_type) != source_type:
        raise ValueError(f"asset_id {asset_id} is not a {source_type}")
    if asset.get("is_spoiler") and not decoder_unlocked:
        raise PermissionError("Decoder unlock required for this asset")
    return asset


def _should_clamp_grok_short_video(fields: dict[str, Any]) -> bool:
    """Grok /videos/edits ingest cap — Short Video (animated) only."""
    if fields.get("output_mode") != "animated":
        return False
    return fields.get("source_type") in {"scene", "trailer"}


def _align_gen_target_to_trim(fields: dict[str, Any]) -> None:
    from app.gen.clients.grok_imagine import normalize_grok_target_for_edit_only

    duration = fields.get("duration_sec")
    if duration is None:
        return
    trim_dur = int(float(duration))
    target = fields.get("gen_target_sec")
    if target is not None and int(target) > trim_dur:
        fields["gen_target_sec"] = trim_dur
    normalize_grok_target_for_edit_only(fields)


def _finalize_slice_fields(
    fields: dict[str, Any],
    slice_info: dict[str, str | float],
    *,
    film_dur: float | None,
) -> dict[str, Any]:
    if _should_clamp_grok_short_video(fields):
        slice_info = clamp_fan_slice(
            str(slice_info["start_tc"]),
            str(slice_info["end_tc"]),
            max_duration_sec=GROK_EDIT_MAX_SEC,
            film_duration_sec=film_dur,
        )
    fields.update(slice_info)
    if _should_clamp_grok_short_video(fields):
        _align_gen_target_to_trim(fields)
    return fields


def _apply_slice_fields(
    fields: dict[str, Any],
    asset: dict[str, Any],
    *,
    start_tc: str | None = None,
    end_tc: str | None = None,
) -> dict[str, Any]:
    source_type = fields.get("source_type")
    if source_type not in {"scene", "trailer", "film"}:
        if start_tc or end_tc:
            raise ValueError("start_tc/end_tc only apply to scene, trailer, or film sources")
        return fields

    film_dur = film_duration_sec()
    max_slice = MAX_FILM_SLICE_SEC if source_type == "film" else MAX_FAN_SLICE_SEC

    if start_tc and end_tc:
        slice_info = validate_fan_slice(
            start_tc,
            end_tc,
            film_duration_sec=film_dur,
            max_slice_sec=max_slice,
        )
        if source_type != "film":
            asset_start = parse_tc(asset["start_tc"])
            asset_end = parse_tc(asset["end_tc"])
            custom_start = parse_tc(slice_info["start_tc"])
            custom_end = parse_tc(slice_info["end_tc"])
            if custom_start < asset_start - 0.05 or custom_end > asset_end + 0.05:
                raise ValueError("Slice must stay within scene bounds")
        return _finalize_slice_fields(fields, slice_info, film_dur=film_dur)

    if source_type == "film":
        default_end = min(max_slice, film_dur or max_slice)
        slice_info = validate_fan_slice(
            "00:00:00",
            format_tc(default_end),
            film_duration_sec=film_dur,
            max_slice_sec=max_slice,
        )
        return _finalize_slice_fields(fields, slice_info, film_dur=film_dur)

    if asset.get("start_tc") and asset.get("end_tc"):
        slice_info = validate_fan_slice(
            asset["start_tc"],
            asset["end_tc"],
            film_duration_sec=film_dur,
            max_slice_sec=max_slice,
        )
        return _finalize_slice_fields(fields, slice_info, film_dur=film_dur)
    return fields


def resolve_preset_job(
    preset_id: str,
    *,
    user_text: str | None = None,
    output_mode: str | None = None,
    audio_mode: str | None = None,
    gen_adapter: str | None = None,
    start_tc: str | None = None,
    end_tc: str | None = None,
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    preset = get_preset(preset_id)
    if not preset:
        raise ValueError(f"Unknown preset_id: {preset_id}")

    source_type = preset["source_type"]
    asset = _resolve_asset(source_type, preset["asset_id"], decoder_unlocked=decoder_unlocked)
    fields: dict[str, Any] = {
        "preset_id": preset_id,
        "template_id": preset["template_id"],
        "style_id": preset["style_id"],
        "aspect": preset.get("aspect", "1:1"),
        "source_type": source_type,
        "catalog_asset_id": asset["id"],
        "output_mode": output_mode or "static",
        "audio_mode": audio_mode or "retain_if_supported",
        "gen_adapter": gen_adapter,
        "user_text": user_text,
    }
    if source_type in {"scene", "trailer"}:
        fields["scene_id"] = asset["id"]
        fields = _apply_slice_fields(fields, asset, start_tc=start_tc, end_tc=end_tc)
    elif source_type == "film":
        fields["scene_id"] = asset["id"]
        fields = _apply_slice_fields(fields, asset, start_tc=start_tc, end_tc=end_tc)
    else:
        fields["source_key"] = asset.get("source_key", "")
        fields["source_id"] = asset["id"]
    return fields


def resolve_custom_job(
    *,
    source_type: str,
    asset_id: str,
    template_id: str,
    style_id: str,
    aspect: str,
    user_text: str | None = None,
    output_mode: str | None = None,
    audio_mode: str | None = None,
    gen_adapter: str | None = None,
    gen_target_sec: int | None = None,
    gen_extend_sec: int | None = None,
    start_tc: str | None = None,
    end_tc: str | None = None,
    decoder_unlocked: bool = False,
    workflow: str = "custom",
) -> dict[str, Any]:
    asset = _resolve_asset(source_type, asset_id, decoder_unlocked=decoder_unlocked)
    if source_type == "film" and (output_mode or "static") != "long_remix":
        raise ValueError("Full film remix requires output_mode long_remix")
    allowed = set(asset.get("allowedTemplates", []))
    if allowed and template_id not in allowed:
        raise ValueError(f"template_id {template_id} not allowed for asset {asset_id}")

    template = get_template(template_id)
    if not template:
        raise ValueError(f"Unknown template: {template_id}")
    styles = {s["id"] for s in template.get("styles", [])}
    if style_id not in styles:
        raise ValueError(f"Invalid style_id for template {template_id}")
    aspects = set(template.get("aspects", []))
    if aspects and aspect not in aspects:
        raise ValueError(f"Invalid aspect. Allowed: {', '.join(sorted(aspects))}")

    fields: dict[str, Any] = {
        "workflow": workflow,
        "template_id": template_id,
        "style_id": style_id,
        "aspect": aspect,
        "source_type": source_type,
        "catalog_asset_id": asset_id,
        "output_mode": output_mode or "static",
        "audio_mode": audio_mode or "retain_if_supported",
        "gen_adapter": gen_adapter,
        "gen_target_sec": gen_target_sec,
        "gen_extend_sec": gen_extend_sec,
        "user_text": user_text,
    }
    if source_type in {"scene", "trailer", "film"}:
        fields["scene_id"] = asset_id
        fields = _apply_slice_fields(fields, asset, start_tc=start_tc, end_tc=end_tc)
    else:
        fields["source_key"] = asset.get("source_key", "")
        fields["source_id"] = asset_id

    from app.fan.grok_job_plan import apply_grok_duration_plan

    apply_grok_duration_plan(fields)
    return fields


def list_hero_seo_pages() -> dict[str, Any]:
    """SEO-published hero scenes for hub build verification (PR-3)."""
    catalog = enrich_catalog_browse(load_fan_catalog())
    pages = []
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        ops = scene.get("ops") or {}
        if not ops.get("seo_published"):
            continue
        if ops.get("needs_review") or scene.get("is_spoiler"):
            continue
        slug = ops.get("seo_slug")
        if not slug:
            continue
        meta = scene.get("metadata") or {}
        pages.append(
            {
                "scene_id": scene.get("id"),
                "seo_slug": slug,
                "title": scene.get("title"),
                "marketing_blurb": meta.get("marketing_blurb"),
                "path": f"/scene/{slug}.html",
                "thumb_key": scene.get("thumb_key"),
            }
        )
    pages.sort(key=lambda row: (row.get("seo_slug") or "", row.get("scene_id") or ""))
    return {"pages": pages, "count": len(pages)}