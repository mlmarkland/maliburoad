"""Active mezzanine pointer — green S3 authority for Studio + extract."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from typing import Any

from app.config import settings

MEZZANINE_POINTER_S3_KEY = "config/LATEST-MEZZANINE.json"
CATALOG_S3_KEY = "fan/catalog.json"


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def _download_json_from_s3(key: str) -> dict[str, Any] | None:
    if not settings.creative_source_bucket:
        return None
    try:
        response = _s3_client().get_object(
            Bucket=settings.creative_source_bucket,
            Key=key,
        )
        return json.loads(response["Body"].read().decode("utf-8"))
    except Exception:
        return None


@lru_cache
def load_active_mezzanine_pointer() -> dict[str, Any] | None:
    remote = _download_json_from_s3(MEZZANINE_POINTER_S3_KEY)
    if remote and remote.get("master_playlist_key"):
        return remote
    return None


def invalidate_mezzanine_pointer_cache() -> None:
    load_active_mezzanine_pointer.cache_clear()


def active_playlist_key(pointer: dict[str, Any] | None = None) -> str | None:
    ref = pointer or load_active_mezzanine_pointer()
    if not ref:
        return None
    return ref.get("master_playlist_key") or (
        f"{ref['active_prefix']}master.m3u8" if ref.get("active_prefix") else None
    )


def active_source_key(pointer: dict[str, Any] | None = None) -> str | None:
    ref = pointer or load_active_mezzanine_pointer()
    if not ref:
        return None
    return ref.get("source_key")


def apply_mezzanine_pointer(catalog: dict[str, Any]) -> dict[str, Any]:
    """Overlay active pointer onto catalog film + scene playlist paths."""
    pointer = load_active_mezzanine_pointer()
    playlist = active_playlist_key(pointer)
    if not playlist:
        return catalog

    out = deepcopy(catalog)
    assets = out.setdefault("assets", {})
    film = assets.setdefault("film", {})
    mezzanine = dict(film.get("mezzanine") or {})
    mezzanine["playlist_key"] = playlist
    if pointer:
        if pointer.get("active_profile"):
            mezzanine["active_profile"] = pointer["active_profile"]
        if pointer.get("active_prefix"):
            mezzanine["active_prefix"] = pointer["active_prefix"]
        source = active_source_key(pointer)
        if source:
            mezzanine["source_key"] = source
    film["mezzanine"] = mezzanine

    for scene in assets.get("scenes") or []:
        if scene.get("slice_mode") == "mezzanine" or scene.get("mezzanine_playlist"):
            scene["mezzanine_playlist"] = playlist

    return out


def download_fan_catalog_from_s3() -> dict[str, Any] | None:
    return _download_json_from_s3(CATALOG_S3_KEY)