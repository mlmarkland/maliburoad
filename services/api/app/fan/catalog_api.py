"""PR-11c catalog endpoints: manifest, presets, assets, job resolution."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from app.config import settings
from app.fan.catalog import get_template, load_fan_catalog

AssetType = Literal["still", "onesheet", "scene", "trailer"]
SOURCE_TYPES = {"still", "onesheet", "scene", "trailer"}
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
        order = ops.get("sort_order")
        created = (scene.get("metadata") or {}).get("created_at", "")
        return (order is None, order or 9999, created, scene.get("id", ""))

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


def list_catalog() -> dict[str, Any]:
    catalog = load_fan_catalog()
    assets = catalog.get("assets", {})
    public = {
        "stills": [_public_asset(a) for a in assets.get("stills", [])],
        "onesheets": [_public_asset(a) for a in assets.get("onesheets", [])],
        "trailers": [_public_asset(a) for a in assets.get("trailers", [])],
        "scenes": [_public_asset(a) for a in _sort_scenes(assets.get("scenes", []))],
    }
    film = assets.get("film") or {}
    if film.get("mezzanine"):
        public["film"] = {
            "mezzanine": {
                "id": film["mezzanine"].get("id"),
                "duration_sec": film["mezzanine"].get("duration_sec"),
                "fps": film["mezzanine"].get("fps"),
                "resolution": film["mezzanine"].get("resolution"),
            },
            "full": {"is_spoiler": True, "available_after_decoder": True},
        }
    return {
        "version": catalog.get("version"),
        "updatedAt": catalog.get("updatedAt"),
        "assets": public,
        "presets": catalog.get("presets", []),
    }


def list_presets() -> dict[str, Any]:
    presets = [p for p in load_fan_catalog().get("presets", []) if p.get("featured", True)]
    presets.sort(key=lambda p: (p.get("sort") is None, p.get("sort", 9999), p.get("id", "")))
    return {"presets": presets}


def list_assets(*, asset_type: AssetType | None = None, decoder_unlocked: bool = False) -> dict[str, Any]:
    assets = load_fan_catalog().get("assets", {})

    def scenes(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        visible = [s for s in items if decoder_unlocked or not s.get("is_spoiler", False)]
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


def asset_thumb_url(asset_id: str) -> dict[str, Any]:
    asset = get_asset(asset_id, include_spoilers=True)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    thumb_key = asset.get("thumb_key")
    if not thumb_key:
        raise ValueError(f"Asset {asset_id} has no thumb_key")
    return {
        "asset_id": asset_id,
        "thumb_key": thumb_key,
        "url": presigned_thumb_url(thumb_key),
        "expires_in": 3600,
    }


def _resolve_asset(source_type: str, asset_id: str, *, decoder_unlocked: bool) -> dict[str, Any]:
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Invalid source_type: {source_type}")
    asset = get_asset(asset_id, include_spoilers=decoder_unlocked)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    if asset.get("source_type", source_type) != source_type:
        raise ValueError(f"asset_id {asset_id} is not a {source_type}")
    if asset.get("is_spoiler") and not decoder_unlocked:
        raise PermissionError("Decoder unlock required for this asset")
    return asset


def resolve_preset_job(
    preset_id: str,
    *,
    user_text: str | None = None,
    output_mode: str | None = None,
    audio_mode: str | None = None,
    gen_adapter: str | None = None,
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
    if source_type == "scene":
        fields["scene_id"] = asset["id"]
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
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    asset = _resolve_asset(source_type, asset_id, decoder_unlocked=decoder_unlocked)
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
        "workflow": "custom",
        "template_id": template_id,
        "style_id": style_id,
        "aspect": aspect,
        "source_type": source_type,
        "catalog_asset_id": asset_id,
        "output_mode": output_mode or "static",
        "audio_mode": audio_mode or "retain_if_supported",
        "gen_adapter": gen_adapter,
        "user_text": user_text,
    }
    if source_type == "scene":
        fields["scene_id"] = asset_id
    else:
        fields["source_key"] = asset.get("source_key", "")
        fields["source_id"] = asset_id
    return fields