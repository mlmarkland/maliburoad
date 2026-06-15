"""Patch fan/catalog.json on S3 after cloud mezzanine pipeline (PR-11i).

After refresh, run `node scripts/enrich-fan-catalog-browse.mjs` (PR-11e-browse)
to stamp act/segment browse fields on scenes.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import boto3


def _iso() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(s3, bucket: str, key: str, default: Any) -> Any:
    try:
        obj = s3.get_object(Bucket=bucket, Key=key)
        return json.loads(obj["Body"].read().decode())
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        if code in {"NoSuchKey", "404", "NotFound"}:
            return default
        raise


def handler(event, _context):
    bucket = event["source_s3_bucket"]
    catalog_key = event.get("catalog_s3_key", "fan/catalog.json")
    scenes_key = event.get("scenes_s3_key", "fan/film/scenes.json")
    mezzanine_prefix = event.get("mezzanine_s3_prefix", "fan/film/mezzanine/")
    source_key = event["source_s3_key"]
    master_key = event.get("master_playlist_key", f"{mezzanine_prefix.rstrip('/')}/master.m3u8")

    s3 = boto3.client("s3")

    catalog = _load_json(
        s3,
        bucket,
        catalog_key,
        {"version": "1", "updatedAt": _iso(), "assets": {}, "presets": []},
    )
    scenes_doc = _load_json(s3, bucket, scenes_key, {"scenes": []})
    build_scenes = _load_json(s3, bucket, "fan/_build/catalog-scenes.json", {})

    catalog_scenes = build_scenes if isinstance(build_scenes, list) else build_scenes.get("scenes", scenes_doc.get("scenes", []))

    head = s3.head_object(Bucket=bucket, Key=source_key)
    duration = float(scenes_doc.get("duration_sec") or 0)

    assets = catalog.setdefault("assets", {})
    assets["scenes"] = catalog_scenes
    assets["film"] = {
        "mezzanine": {
            "id": "mezzanine-feature-v1",
            "source_type": "film_mezzanine",
            "playlist_key": master_key,
            "duration_sec": duration,
            "fps": 24,
            "resolution": "1080p",
            "source_key": source_key,
            "metadata": {
                "ingested_at": _iso(),
                "created_at": _iso(),
                "enrichment_pass": 1,
                "director": "Montgomery Markland",
                "file_size": int(head.get("ContentLength", 0)),
            },
        },
        "full": None,
    }

    catalog["updatedAt"] = _iso()
    catalog["cloud_ingest"] = {
        "pipeline": "pr-11i",
        "completed_at": _iso(),
        "source_s3_key": source_key,
        "mediaconvert_job_id": event.get("mediaconvert_job_id"),
    }

    body = json.dumps(catalog, indent=2) + "\n"
    s3.put_object(Bucket=bucket, Key=catalog_key, Body=body.encode(), ContentType="application/json")

    return {
        "catalog_s3_key": catalog_key,
        "scene_count": len(catalog_scenes),
        "updated_at": catalog["updatedAt"],
    }