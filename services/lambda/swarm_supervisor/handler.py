"""Malibu Road swarm Phase 1 supervisor — scout/craft stub, HITL bundle, measure."""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache

import boto3

SEGMENT_HOOKS: dict[str, list[str]] = {
    "cult-indie": [
        "Lynch-adjacent cult discovery — Malibu Road is free on Tubi tonight.",
        "Tubi roulette gold: psychedelic neo-noir with a 1960 Malibu hotel murder loop.",
        "If you liked Mulholland Drive but want something wilder — Malibu Road.",
    ],
    "psychedelic": [
        "First Americans on LSD — New Year's Eve 1960. Malibu Road.",
        "CIA mind control meets Hollywood starlet — watch free on Tubi.",
        "Psychedelic neo-noir: identity, sex, drugs, murder on repeat.",
    ],
    "neo-noir": [
        "Mulholland Drive energy — Malibu Road on Tubi.",
        "Hollywood golden era noir with an LSD twist — free stream tonight.",
        "The other side of Paradise — Malibu hotel, 1960.",
    ],
}

SEGMENT_MOOD_HINTS: dict[str, set[str]] = {
    "cult-indie": {"meditative", "establishing", "dreamy", "noir"},
    "psychedelic": {"psychedelic", "violent", "climax", "tense"},
    "neo-noir": {"noir", "tense", "mysterious", "dreamy"},
}

DEFAULT_SEGMENT = "cult-indie"
CANONICAL_URL = "https://www.montgomerymarkland.com"
CATALOG_KEY = "fan/catalog.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _segment_brief(segment: str) -> dict:
    hooks = {
        "cult-indie": "Lynch-adjacent cult discovery",
        "psychedelic": "First Americans on LSD — New Year's 1960",
        "neo-noir": "If you liked Mulholland Drive",
    }
    return {
        "segment": segment,
        "hook": hooks.get(segment, hooks[DEFAULT_SEGMENT]),
        "platform_weight": {"tubi": 0.6, "amazon": 0.4},
        "briefed_at": _now(),
    }


def _craft_hooks(segment: str) -> list[dict]:
    templates = SEGMENT_HOOKS.get(segment, SEGMENT_HOOKS[DEFAULT_SEGMENT])
    return [
        {
            "hook_id": f"hook-{i + 1}",
            "caption": f"{text} {CANONICAL_URL}?utm_source={segment}&utm_medium=swarm",
            "channel": "email",
        }
        for i, text in enumerate(templates[:3])
    ]


@lru_cache(maxsize=4)
def _load_catalog(ttl_bucket: int, bucket: str) -> dict:
    del ttl_bucket
    s3 = boto3.client("s3")
    response = s3.get_object(Bucket=bucket, Key=CATALOG_KEY)
    return json.loads(response["Body"].read().decode("utf-8"))


def _catalog_snapshot(bucket: str) -> dict:
    ttl_bucket = int(time.time() // 300)
    return _load_catalog(ttl_bucket, bucket)


def _hero_scenes(catalog: dict) -> list[dict]:
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    heroes.sort(
        key=lambda s: (
            (s.get("ops") or {}).get("needs_review", True),
            (s.get("ops") or {}).get("hero_rank") is None,
            (s.get("ops") or {}).get("hero_rank") or 9999,
            s.get("id") or "",
        )
    )
    return heroes


def _mood_overlap_score(scene: dict, segment: str) -> int:
    hints = SEGMENT_MOOD_HINTS.get(segment, SEGMENT_MOOD_HINTS[DEFAULT_SEGMENT])
    moods = {
        str(tag).strip().lower()
        for tag in ((scene.get("metadata") or {}).get("mood_tags") or [])
        if tag
    }
    return len(moods & hints)


def _pick_hero_for_segment(catalog: dict, segment: str) -> dict | None:
    heroes = [h for h in _hero_scenes(catalog) if not h.get("is_spoiler")]
    if not heroes:
        return None
    ranked = sorted(
        heroes,
        key=lambda scene: (
            -_mood_overlap_score(scene, segment),
            (scene.get("ops") or {}).get("needs_review", True),
            (scene.get("ops") or {}).get("hero_rank") or 9999,
        ),
    )
    return ranked[0]


def _presign_s3_key(bucket: str, key: str, *, expires_in: int = 3600) -> str | None:
    if not bucket or not key:
        return None
    s3 = boto3.client("s3")
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )


def _scan_fan_jobs(table_name: str) -> list[dict]:
    table = boto3.resource("dynamodb").Table(table_name)
    items: list[dict] = []
    response = table.scan()
    items.extend(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    return items


def _pick_fan_remix_for_segment(
    fan_jobs_table: str,
    segment: str,
    *,
    workflow: str | None = None,
) -> dict | None:
    hints = SEGMENT_MOOD_HINTS.get(segment, SEGMENT_MOOD_HINTS[DEFAULT_SEGMENT])
    candidates = []
    for item in _scan_fan_jobs(fan_jobs_table):
        if item.get("status") != "complete":
            continue
        if workflow and item.get("workflow") != workflow:
            continue
        if item.get("output_type") != "video":
            continue
        outputs = item.get("outputs") or []
        if not outputs or not str(outputs[0]).startswith("fan/"):
            continue
        candidates.append(item)
    if not candidates:
        return None
    candidates.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return candidates[0]


def _save_mission(table_name: str, mission: dict) -> None:
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(table_name)
    table.put_item(Item=mission)


def _create_hitl_bundle(
    bundles_table: str,
    segment: str,
    hooks: list[dict],
    *,
    hero_scene: dict | None = None,
    hero_thumb_url: str | None = None,
    fan_job: dict | None = None,
    fan_thumb_url: str | None = None,
    source_bucket: str | None = None,
) -> str:
    bundle_id = str(uuid.uuid4())
    captions = {f"hook_{h['hook_id']}": h["caption"] for h in hooks}
    assets: list[dict] = []
    if hero_scene and hero_scene.get("thumb_key") and source_bucket:
        assets.append(
            {
                "asset_id": "hero-thumb",
                "kind": "image",
                "s3_bucket": source_bucket,
                "s3_key": hero_scene["thumb_key"],
                "mime": "image/webp",
                "preview_url": hero_thumb_url,
            }
        )
    if fan_job and fan_job.get("outputs"):
        assets.append(
            {
                "asset_id": "fan-remix",
                "kind": "video",
                "s3_bucket": os.environ.get("FAN_DERIVED_BUCKET"),
                "s3_key": fan_job["outputs"][0],
                "mime": "video/mp4",
                "preview_url": fan_thumb_url,
            }
        )
    item = {
        "bundle_id": bundle_id,
        "status": "pending_review",
        "created_at": _now(),
        "updated_at": _now(),
        "creative_job_ids": [h["hook_id"] for h in hooks],
        "captions": captions,
        "social_channels": [],
        "private_channels": ["email"],
        "placement_results": {},
        "swarm_segment": segment,
        "swarm_mission": True,
        "provenance": "swarm",
    }
    if assets:
        item["assets"] = assets
    if hero_scene:
        item["hero_scene_id"] = hero_scene.get("id")
        item["source_ref"] = {"swarm_hook_id": hooks[0]["hook_id"] if hooks else None}
    if fan_job:
        item.setdefault("source_ref", {})
        item["source_ref"]["fan_job_id"] = fan_job.get("fan_job_id")
    dynamodb = boto3.resource("dynamodb")
    dynamodb.Table(bundles_table).put_item(Item=item)
    return bundle_id


def _log_measure_event(events_table: str, mission_id: str, segment: str, bundle_id: str) -> None:
    dynamodb = boto3.resource("dynamodb")
    dynamodb.Table(events_table).put_item(
        Item={
            "event_id": str(uuid.uuid4()),
            "timestamp": _now(),
            "event_type": "swarm_mission_complete",
            "mission_id": mission_id,
            "segment": segment,
            "bundle_id": bundle_id,
            "utm_source": segment,
            "utm_medium": "swarm",
        }
    )


def _write_report(bucket: str, mission: dict) -> str:
    mission_id = mission["mission_id"]
    key = f"swarm/reports/{mission_id}.json"
    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(mission, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    return f"s3://{bucket}/{key}"


def handler(event, context):
    """Run scout → craft → HITL bundle → measure for one segment."""
    event = event or {}
    segment = event.get("segment", DEFAULT_SEGMENT)
    step = event.get("step", "full")
    use_fan_asset = bool(event.get("use_fan_asset"))

    missions_table = os.environ["SWARM_MISSIONS_TABLE"]
    bundles_table = os.environ["PLACEMENT_BUNDLES_TABLE"]
    events_table = os.environ["EVENTS_TABLE"]
    source_bucket = os.environ["CREATIVE_SOURCE_BUCKET"]
    fan_jobs_table = os.environ.get("FAN_JOBS_TABLE", "maliburoad-fan-jobs")
    fan_derived_bucket = os.environ.get("FAN_DERIVED_BUCKET")

    mission_id = event.get("mission_id") or str(uuid.uuid4())

    if step == "scout":
        brief = _segment_brief(segment)
        return {"mission_id": mission_id, "segment": segment, "brief": brief, "step": "scout"}

    if step == "craft":
        brief = event.get("brief") or _segment_brief(segment)
        hooks = _craft_hooks(segment)
        return {
            "mission_id": mission_id,
            "segment": segment,
            "brief": brief,
            "hooks": hooks,
            "step": "craft",
        }

    brief = _segment_brief(segment)
    hooks = _craft_hooks(segment)

    hero_scene = None
    hero_thumb_url = None
    try:
        catalog = _catalog_snapshot(source_bucket)
        hero_scene = _pick_hero_for_segment(catalog, segment)
        if hero_scene and hero_scene.get("thumb_key"):
            hero_thumb_url = _presign_s3_key(source_bucket, hero_scene["thumb_key"])
    except Exception:
        hero_scene = None
        hero_thumb_url = None

    fan_job = None
    fan_thumb_url = None
    if use_fan_asset:
        fan_job = _pick_fan_remix_for_segment(
            fan_jobs_table,
            segment,
            workflow=event.get("fan_workflow"),
        )
        if fan_job and fan_derived_bucket and fan_job.get("outputs"):
            fan_thumb_url = _presign_s3_key(fan_derived_bucket, fan_job["outputs"][0])

    bundle_id = _create_hitl_bundle(
        bundles_table,
        segment,
        hooks,
        hero_scene=hero_scene,
        hero_thumb_url=hero_thumb_url,
        fan_job=fan_job,
        fan_thumb_url=fan_thumb_url,
        source_bucket=source_bucket,
    )
    _log_measure_event(events_table, mission_id, segment, bundle_id)

    mission = {
        "mission_id": mission_id,
        "segment": segment,
        "status": "pending_review",
        "brief": brief,
        "hooks": hooks,
        "bundle_id": bundle_id,
        "hero_scene_id": hero_scene.get("id") if hero_scene else None,
        "fan_job_id": fan_job.get("fan_job_id") if fan_job else None,
        "created_at": _now(),
        "report_uri": None,
    }
    report_uri = _write_report(source_bucket, mission)
    mission["report_uri"] = report_uri
    _save_mission(
        missions_table,
        {
            "mission_id": mission_id,
            "segment": segment,
            "status": "pending_review",
            "bundle_id": bundle_id,
            "created_at": mission["created_at"],
            "report_uri": report_uri,
            "hero_scene_id": mission.get("hero_scene_id"),
        },
    )

    return {
        "mission_id": mission_id,
        "segment": segment,
        "bundle_id": bundle_id,
        "status": "pending_review",
        "hooks_count": len(hooks),
        "hero_scene_id": mission.get("hero_scene_id"),
        "fan_job_id": mission.get("fan_job_id"),
        "report_uri": report_uri,
        "step": "complete",
    }