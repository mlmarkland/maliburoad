"""Ops catalog curation — pins, metadata, scene timecodes (PR-11f)."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from app.config import settings
from app.fan.browse import ERA_LABELS, browse_summary_counts, enrich_catalog_browse
from app.fan.catalog import _data_dir, invalidate_fan_catalog_cache, load_fan_catalog
from app.fan.catalog_api import film_duration_sec as _film_duration_from_catalog
from app.fan.timecode import format_tc, parse_tc, validate_fan_slice

AssetType = Literal["still", "onesheet", "scene", "trailer"]
COLLECTIONS: dict[str, str] = {
    "still": "stills",
    "onesheet": "onesheets",
    "scene": "scenes",
    "trailer": "trailers",
}
CATALOG_S3_KEY = "fan/catalog.json"
_OVERLAY_PATH = Path("/tmp/fan-catalog.json")


def _repo_hub_catalog_path() -> Path | None:
    repo_root = _data_dir().parent.parent.parent
    hub_path = repo_root / "hub" / "data" / "fan-catalog.json"
    return hub_path if hub_path.parent.exists() else None


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def _download_catalog_from_s3() -> dict[str, Any] | None:
    if not settings.creative_source_bucket:
        return None
    client = _s3_client()
    response = client.get_object(Bucket=settings.creative_source_bucket, Key=CATALOG_S3_KEY)
    return json.loads(response["Body"].read().decode("utf-8"))


def _write_overlay(catalog: dict[str, Any]) -> None:
    _OVERLAY_PATH.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def load_mutable_catalog() -> dict[str, Any]:
    if _OVERLAY_PATH.exists():
        return json.loads(_OVERLAY_PATH.read_text(encoding="utf-8"))
    try:
        remote = _download_catalog_from_s3()
        if remote:
            return deepcopy(remote)
    except Exception:
        pass
    return deepcopy(load_fan_catalog())


def publish_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    catalog = deepcopy(catalog)
    catalog["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = json.dumps(catalog, indent=2) + "\n"

    _write_overlay(catalog)

    local_path = _data_dir() / "fan-catalog.json"
    try:
        local_path.write_text(payload, encoding="utf-8")
    except OSError:
        pass

    hub_path = _repo_hub_catalog_path()
    if hub_path:
        try:
            hub_path.write_text(payload, encoding="utf-8")
        except OSError:
            pass

    if settings.creative_source_bucket:
        client = _s3_client()
        client.put_object(
            Bucket=settings.creative_source_bucket,
            Key=CATALOG_S3_KEY,
            Body=payload.encode("utf-8"),
            ContentType="application/json",
        )

    invalidate_fan_catalog_cache()
    return catalog


def _find_asset(catalog: dict[str, Any], asset_id: str) -> tuple[str | None, int | None, dict[str, Any] | None]:
    assets = catalog.get("assets", {})
    for collection in COLLECTIONS.values():
        for index, asset in enumerate(assets.get(collection, [])):
            if asset.get("id") == asset_id:
                return collection, index, asset
    return None, None, None


def ops_catalog_summary() -> dict[str, Any]:
    catalog = load_mutable_catalog()
    assets = catalog.get("assets", {})
    film = assets.get("film") or {}
    mezzanine = film.get("mezzanine") or {}
    scenes = assets.get("scenes", [])
    needs_review = sum(1 for s in scenes if (s.get("ops") or {}).get("needs_review"))
    return {
        "version": catalog.get("version"),
        "updatedAt": catalog.get("updatedAt"),
        "counts": {
            "stills": len(assets.get("stills", [])),
            "onesheets": len(assets.get("onesheets", [])),
            "scenes": len(scenes),
            "trailers": len(assets.get("trailers", [])),
        },
        "scenes_needs_review": needs_review,
        "film": {
            "duration_sec": mezzanine.get("duration_sec"),
            "fps": mezzanine.get("fps"),
            "resolution": mezzanine.get("resolution"),
        },
        "presets_count": len(catalog.get("presets", [])),
    }


def _asset_summary(asset: dict[str, Any], collection: str) -> dict[str, Any]:
    ops = asset.get("ops") or {}
    meta = asset.get("metadata") or {}
    row: dict[str, Any] = {
        "id": asset.get("id"),
        "title": asset.get("title") or meta.get("suggested_title"),
        "source_type": asset.get("source_type", collection.rstrip("s")),
        "is_spoiler": asset.get("is_spoiler", False),
        "thumb_key": asset.get("thumb_key"),
        "ops": ops,
    }
    if collection == "scenes":
        row.update(
            {
                "start_tc": asset.get("start_tc"),
                "end_tc": asset.get("end_tc"),
                "duration_sec": asset.get("duration_sec"),
            }
        )
    return row


def list_ops_assets(
    *,
    asset_type: AssetType | None = None,
    limit: int = 50,
    offset: int = 0,
    q: str | None = None,
    needs_review: bool | None = None,
) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    assets = catalog.get("assets", {})

    if asset_type:
        collection = COLLECTIONS[asset_type]
        items = list(assets.get(collection, []))
    else:
        items = []
        for collection in COLLECTIONS.values():
            for asset in assets.get(collection, []):
                items.append((collection, asset))

    if asset_type:
        filtered = items
    else:
        filtered = [asset for _, asset in items]

    if needs_review is not None:
        filtered = [
            a
            for a in filtered
            if bool((a.get("ops") or {}).get("needs_review")) == needs_review
        ]

    if q:
        needle = q.strip().lower()
        filtered = [
            a
            for a in filtered
            if needle in (a.get("id") or "").lower()
            or needle in (a.get("title") or "").lower()
            or needle in ((a.get("metadata") or {}).get("suggested_title") or "").lower()
        ]

    if asset_type:
        filtered.sort(key=lambda a: (
            (a.get("ops") or {}).get("sort_order") is None,
            (a.get("ops") or {}).get("sort_order") or 9999,
            a.get("start_tc") or "",
            a.get("id") or "",
        ))
    else:
        filtered.sort(key=lambda a: a.get("id") or "")

    total = len(filtered)
    page = filtered[offset : offset + limit]
    collection_name = COLLECTIONS[asset_type] if asset_type else None
    return {
        "type": asset_type,
        "total": total,
        "offset": offset,
        "limit": limit,
        "assets": [
            _asset_summary(a, collection_name or COLLECTIONS.get(a.get("source_type", "still"), "stills"))
            for a in page
        ],
    }


def get_ops_asset(asset_id: str) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    collection, _, asset = _find_asset(catalog, asset_id)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    return {
        "collection": collection,
        "asset": deepcopy(asset),
    }


def patch_ops_asset(asset_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    collection, index, asset = _find_asset(catalog, asset_id)
    if not asset or collection is None or index is None:
        raise ValueError(f"Unknown asset_id: {asset_id}")

    if "title" in patch and patch["title"] is not None:
        asset["title"] = patch["title"].strip()

    if "is_spoiler" in patch and patch["is_spoiler"] is not None:
        asset["is_spoiler"] = bool(patch["is_spoiler"])

    if patch.get("ops"):
        asset.setdefault("ops", {})
        for key, value in patch["ops"].items():
            if value is not None:
                asset["ops"][key] = value
        if patch["ops"].get("hero_scene") is False:
            asset["ops"].pop("hero_rank", None)

    if patch.get("metadata"):
        asset.setdefault("metadata", {})
        meta_patch = patch["metadata"]
        for key in ("marketing_blurb", "decode_blurb", "director", "suggested_title", "scene_type"):
            if key in meta_patch:
                asset["metadata"][key] = meta_patch[key]
        for key in ("characters", "cast", "mood_tags", "locations"):
            if key in meta_patch and meta_patch[key] is not None:
                asset["metadata"][key] = meta_patch[key]
        if any(meta_patch.get(k) for k in ("mood_tags", "locations", "decode_blurb")):
            asset["metadata"]["enrichment_source"] = "ops_manual"
            asset["metadata"]["enrichment_pass"] = max(
                int(asset["metadata"].get("enrichment_pass") or 0), 1
            )

    if collection == "scenes":
        start_tc = patch.get("start_tc", asset.get("start_tc"))
        end_tc = patch.get("end_tc", asset.get("end_tc"))
        if patch.get("start_tc") or patch.get("end_tc"):
            film_dur = _film_duration_from_catalog()
            slice_info = validate_fan_slice(
                start_tc,
                end_tc,
                film_duration_sec=film_dur,
                max_slice_sec=600.0,
            )
            asset["start_tc"] = slice_info["start_tc"]
            asset["end_tc"] = slice_info["end_tc"]
            asset["duration_sec"] = slice_info["duration_sec"]
            asset.setdefault("metadata", {})
            asset["metadata"]["start_tc"] = slice_info["start_tc"]
            asset["metadata"]["end_tc"] = slice_info["end_tc"]
            asset["metadata"]["duration_sec"] = slice_info["duration_sec"]

    catalog["assets"][collection][index] = asset
    published = publish_catalog(catalog)
    _, _, updated = _find_asset(published, asset_id)
    return {"asset": deepcopy(updated), "updatedAt": published["updatedAt"]}


def ops_film_structure() -> dict[str, Any]:
    catalog = load_mutable_catalog()
    film = (catalog.get("assets") or {}).get("film") or {}
    mezzanine = film.get("mezzanine") or {}
    duration_sec = float(mezzanine.get("duration_sec") or _film_duration_from_catalog() or 5914.0)
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts = film.get("acts") or []
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    counts = browse_summary_counts(scenes, acts=acts) if acts else {}
    return {
        "duration_sec": duration_sec,
        "duration_tc": format_tc(duration_sec),
        "acts_mode": acts_mode,
        "acts": deepcopy(acts),
        "browse_counts": counts,
    }


def _validate_director_act_ends(
    act_ends: list[str],
    *,
    duration_sec: float,
) -> list[dict[str, Any]]:
    if len(act_ends) != 3:
        raise ValueError("act_ends must contain exactly 3 timecodes")
    ends = [parse_tc(tc) for tc in act_ends]
    if ends[0] <= 0:
        raise ValueError("Act I end must be after 00:00:00")
    if ends[1] <= ends[0]:
        raise ValueError("Act II end must be after Act I end")
    if ends[2] <= ends[1]:
        raise ValueError("Act III end must be after Act II end")
    if ends[2] > duration_sec + 0.05:
        raise ValueError("Act III end exceeds film duration")

    starts = [0.0, ends[0], ends[1]]
    acts = []
    for i in range(3):
        act_id = i + 1
        start_tc = format_tc(starts[i])
        end_tc = format_tc(ends[i])
        acts.append({
            "id": act_id,
            "key": f"A{act_id}",
            "era_label": ERA_LABELS[act_id],
            "start_tc": start_tc,
            "end_tc": end_tc,
        })
    return acts


def patch_ops_film_acts(*, act_ends: list[str]) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    assets = catalog.setdefault("assets", {})
    film = assets.setdefault("film", {})
    mezzanine = film.get("mezzanine") or {}
    duration_sec = float(mezzanine.get("duration_sec") or _film_duration_from_catalog() or 5914.0)
    acts = _validate_director_act_ends(act_ends, duration_sec=duration_sec)
    film["acts_mode"] = "director_cuts"
    film["acts"] = acts
    catalog = enrich_catalog_browse(catalog)
    published = publish_catalog(catalog)
    film_out = (published.get("assets") or {}).get("film") or {}
    scenes = (published.get("assets") or {}).get("scenes") or []
    return {
        "acts_mode": film_out.get("acts_mode"),
        "acts": deepcopy(film_out.get("acts") or []),
        "browse_counts": browse_summary_counts(scenes, acts=film_out.get("acts") or []),
        "updatedAt": published["updatedAt"],
    }