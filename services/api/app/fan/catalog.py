import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.mezzanine_pointer import (
    apply_mezzanine_pointer,
    download_fan_catalog_from_s3,
    invalidate_mezzanine_pointer_cache,
)

_OVERLAY_PATH = Path("/tmp/fan-catalog.json")


def _data_dir() -> Path:
    base = Path(settings.fan_data_dir)
    if base.is_absolute():
        return base
    return Path(__file__).resolve().parent.parent.parent / base


@lru_cache
def _load_json(name: str) -> dict[str, Any]:
    path = _data_dir() / name
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def list_templates() -> dict[str, Any]:
    return _load_json("fan-templates.json")


def list_scenes(*, max_spoiler_tier: int = 2) -> dict[str, Any]:
    data = _load_json("fan-scenes.json")
    scenes = [
        scene
        for scene in data.get("scenes", [])
        if int(scene.get("spoiler_tier", 0)) <= max_spoiler_tier
    ]
    return {"scenes": scenes}


def get_template(template_id: str) -> dict[str, Any] | None:
    for template in list_templates().get("templates", []):
        if template["id"] == template_id:
            return template
    return None


def invalidate_fan_catalog_cache() -> None:
    _load_json.cache_clear()
    invalidate_mezzanine_pointer_cache()


def _resolve_catalog_raw() -> dict[str, Any]:
    if _OVERLAY_PATH.exists():
        with _OVERLAY_PATH.open(encoding="utf-8") as handle:
            return json.load(handle)
    remote = download_fan_catalog_from_s3()
    if remote:
        return remote
    return _load_json("fan-catalog.json")


def load_fan_catalog() -> dict[str, Any]:
    catalog = deepcopy(_resolve_catalog_raw())
    return apply_mezzanine_pointer(catalog)


def get_scene(scene_id: str) -> dict[str, Any] | None:
    for scene in _load_json("fan-scenes.json").get("scenes", []):
        if scene["id"] == scene_id:
            return scene
    from app.fan.catalog_api import get_asset

    asset = get_asset(scene_id, include_spoilers=True)
    if asset and asset.get("source_type") == "scene":
        return asset
    return None


def resolve_source(template_id: str, source_id: str | None) -> dict[str, Any] | None:
    template = get_template(template_id)
    if not template:
        return None
    sources = template.get("sources", [])
    if not sources:
        return None
    if source_id:
        for source in sources:
            if source["id"] == source_id:
                return source
        return None
    return sources[0]


def catalog_source_for_job(item: dict[str, Any]) -> dict[str, Any]:
    source_key = item.get("source_key")
    if source_key:
        return {"source_key": source_key, "id": item.get("catalog_asset_id")}

    if item.get("source_type") == "film":
        catalog = load_fan_catalog()
        assets = catalog.get("assets", {})
        for collection in ("onesheets", "stills"):
            for asset in assets.get(collection, []):
                if asset.get("source_key"):
                    return {"source_key": asset["source_key"], "id": asset.get("id")}
        film = assets.get("film") or {}
        mezzanine = film.get("mezzanine") or {}
        if mezzanine.get("thumb_key"):
            return {"source_key": mezzanine["thumb_key"], "id": item.get("catalog_asset_id")}
        if mezzanine.get("preview_url"):
            return {"preview_url": mezzanine["preview_url"], "id": item.get("catalog_asset_id")}
        return {}

    if item.get("scene_id"):
        scene = get_scene(item["scene_id"])
        if scene:
            source: dict[str, Any] = {"id": scene["id"]}
            if scene.get("thumb_key"):
                source["source_key"] = scene["thumb_key"]
            if scene.get("preview_url"):
                source["preview_url"] = scene["preview_url"]
            if scene.get("title"):
                source["default_quote"] = scene["title"]
            return source

    return resolve_source(item["template_id"], item.get("source_id")) or {}


def allowed_source_keys() -> set[str]:
    keys: set[str] = set()
    for template in list_templates().get("templates", []):
        for source in template.get("sources", []):
            if source.get("source_key"):
                keys.add(source["source_key"])
    try:
        catalog = load_fan_catalog()
        assets = catalog.get("assets", {})
        for collection in ("stills", "onesheets", "trailers"):
            for asset in assets.get(collection, []):
                if asset.get("source_key"):
                    keys.add(asset["source_key"])
        for scene in assets.get("scenes", []):
            if scene.get("thumb_key"):
                keys.add(scene["thumb_key"])
    except FileNotFoundError:
        pass
    return keys