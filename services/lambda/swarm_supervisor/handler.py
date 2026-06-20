"""Malibu Road swarm Phase 1 supervisor — scout/craft stub, HITL bundle, measure."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone

import boto3

SEGMENT_HOOKS: dict[str, list[str]] = {
    "cult-indie": [
        "Lynch on a B-movie budget — Malibu Road is free on Tubi tonight.",
        "Tubi roulette gold: psychedelic neo-noir with a 1960 Malibu hotel murder loop.",
        "If you liked Mulholland Drive but want something wilder — Malibu Road.",
    ],
    "psychedelic": [
        "First Americans on LSD — New Year's Eve 1960. Malibu Road.",
        "CIA mind control meets Hollywood starlet — watch free on Tubi.",
        "Psychedelic neo-noir: identity, sex, drugs, murder on repeat.",
    ],
    "neo-noir": [
        "Mulholland Drive energy, B-movie budget — Malibu Road on Tubi.",
        "Hollywood golden era noir with an LSD twist — free stream tonight.",
        "The other side of Paradise — Malibu hotel, 1960.",
    ],
}

DEFAULT_SEGMENT = "cult-indie"
CANONICAL_URL = "https://www.montgomerymarkland.com"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _segment_brief(segment: str) -> dict:
    hooks = {
        "cult-indie": "Lynch on a B-movie budget",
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


def _save_mission(table_name: str, mission: dict) -> None:
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(table_name)
    table.put_item(Item=mission)


def _create_hitl_bundle(bundles_table: str, segment: str, hooks: list[dict]) -> str:
    bundle_id = str(uuid.uuid4())
    captions = {f"hook_{h['hook_id']}": h["caption"] for h in hooks}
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
    }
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
    segment = (event or {}).get("segment", DEFAULT_SEGMENT)
    step = (event or {}).get("step", "full")

    missions_table = os.environ["SWARM_MISSIONS_TABLE"]
    bundles_table = os.environ["PLACEMENT_BUNDLES_TABLE"]
    events_table = os.environ["EVENTS_TABLE"]
    source_bucket = os.environ["CREATIVE_SOURCE_BUCKET"]

    mission_id = (event or {}).get("mission_id") or str(uuid.uuid4())

    if step == "scout":
        brief = _segment_brief(segment)
        return {"mission_id": mission_id, "segment": segment, "brief": brief, "step": "scout"}

    if step == "craft":
        brief = (event or {}).get("brief") or _segment_brief(segment)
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
    bundle_id = _create_hitl_bundle(bundles_table, segment, hooks)
    _log_measure_event(events_table, mission_id, segment, bundle_id)

    mission = {
        "mission_id": mission_id,
        "segment": segment,
        "status": "pending_review",
        "brief": brief,
        "hooks": hooks,
        "bundle_id": bundle_id,
        "created_at": _now(),
        "report_uri": None,
    }
    report_uri = _write_report(source_bucket, mission)
    mission["report_uri"] = report_uri
    _save_mission(missions_table, {
        "mission_id": mission_id,
        "segment": segment,
        "status": "pending_review",
        "bundle_id": bundle_id,
        "created_at": mission["created_at"],
        "report_uri": report_uri,
    })

    return {
        "mission_id": mission_id,
        "segment": segment,
        "bundle_id": bundle_id,
        "status": "pending_review",
        "hooks_count": len(hooks),
        "report_uri": report_uri,
        "step": "complete",
    }