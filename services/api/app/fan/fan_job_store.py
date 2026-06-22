"""Fan job persistence — DynamoDB + in-memory store (PR-cleanup-overnight-1)."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

VISITOR_HISTORY_GSI = "visitor_id-created_at-index"
SCAN_PAGE_LIMIT = 50

# Shared in-memory backing store (tests mutate this dict directly).
memory_jobs: dict[str, dict] = {}


def dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.fan_jobs_table)


def dynamo_value(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: dynamo_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [dynamo_value(item) for item in value]
    return value


def deserialize(item: dict) -> dict:
    out = dict(item)
    duration = out.get("duration_sec")
    if isinstance(duration, Decimal):
        out["duration_sec"] = float(duration)
    return out


def serialize(item: dict) -> dict:
    return {
        "fan_job_id": item["fan_job_id"],
        "template_id": item["template_id"],
        "style_id": item["style_id"],
        "status": item["status"],
        "created_at": item["created_at"],
        "source_id": item.get("source_id"),
        "scene_id": item.get("scene_id"),
        "aspect": item.get("aspect"),
        "user_text": item.get("user_text"),
        "client_ip": item.get("client_ip"),
        "outputs": item.get("outputs", []),
        "output_type": item.get("output_type"),
        "preview_url": item.get("preview_url"),
        "share_id": item.get("share_id"),
        "share_url": item.get("share_url"),
        "message": item.get("message"),
        "preset_id": item.get("preset_id"),
        "workflow": item.get("workflow"),
        "guided_preset_id": item.get("guided_preset_id"),
        "guided_scope": item.get("guided_scope"),
        "source_type": item.get("source_type"),
        "catalog_asset_id": item.get("catalog_asset_id"),
        "source_key": item.get("source_key"),
        "output_mode": item.get("output_mode"),
        "audio_mode": item.get("audio_mode"),
        "gen_adapter": item.get("gen_adapter"),
        "gen_resolution": item.get("gen_resolution"),
        "gen_target_sec": item.get("gen_target_sec"),
        "gen_extend_sec": item.get("gen_extend_sec"),
        "start_tc": item.get("start_tc"),
        "end_tc": item.get("end_tc"),
        "duration_sec": dynamo_value(item.get("duration_sec")),
        "utm_source": item.get("utm_source"),
        "utm_medium": item.get("utm_medium"),
        "utm_campaign": item.get("utm_campaign"),
        "external_job_id": item.get("external_job_id"),
        "external_timeout_sec": item.get("external_timeout_sec"),
        "external_started_at": item.get("external_started_at"),
        "external_deadline_at": item.get("external_deadline_at"),
        "grok_chain": dynamo_value(item.get("grok_chain")),
        "kling_chain": dynamo_value(item.get("kling_chain")),
        "visitor_id": item.get("visitor_id"),
        "source_job_id": item.get("source_job_id"),
        "root_job_id": item.get("root_job_id"),
        "chain_depth": item.get("chain_depth"),
        "extend_parent_output_key": item.get("extend_parent_output_key"),
        "character_refs": item.get("character_refs"),
    }


def save(item: dict) -> None:
    payload = serialize(item)
    if settings.use_dynamodb:
        dynamodb_table().put_item(Item=payload)
    else:
        memory_jobs[item["fan_job_id"]] = payload


def load(fan_job_id: str) -> dict | None:
    if settings.use_dynamodb:
        response = dynamodb_table().get_item(Key={"fan_job_id": fan_job_id})
        item = response.get("Item")
        return deserialize(item) if item else None
    raw = memory_jobs.get(fan_job_id)
    return deserialize(raw) if raw else None


def _scan_table(*, filter_expression: str | None = None, expression_values: dict | None = None):
    table = dynamodb_table()
    kwargs: dict[str, Any] = {}
    if filter_expression:
        kwargs["FilterExpression"] = filter_expression
        kwargs["ExpressionAttributeValues"] = expression_values or {}
    response = table.scan(**kwargs)
    items = list(response.get("Items", []))
    pages = 1
    while "LastEvaluatedKey" in response and pages < SCAN_PAGE_LIMIT:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
        items.extend(response.get("Items", []))
        pages += 1
    return items


def scan_all() -> list[dict]:
    if settings.use_dynamodb:
        return [deserialize(item) for item in _scan_table()]
    return [deserialize(item) for item in memory_jobs.values()]


def scan_complete_jobs(
    *,
    workflow: str | None = None,
    limit: int = 500,
) -> list[dict]:
    """Recent complete jobs (all output types) — bounded scan for ops gallery."""
    if settings.use_dynamodb:
        values: dict[str, Any] = {":complete": "complete"}
        filter_expr = "#st = :complete"
        expr_names = {"#st": "status"}
        if workflow:
            filter_expr += " AND workflow = :workflow"
            values[":workflow"] = workflow
        table = dynamodb_table()
        kwargs: dict[str, Any] = {
            "FilterExpression": filter_expr,
            "ExpressionAttributeValues": values,
            "ExpressionAttributeNames": expr_names,
        }
        items: list[dict] = []
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        pages = 1
        while "LastEvaluatedKey" in response and pages < SCAN_PAGE_LIMIT:
            response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
            items.extend(response.get("Items", []))
            pages += 1
        rows = [deserialize(item) for item in items]
    else:
        rows = [
            deserialize(item)
            for item in memory_jobs.values()
            if item.get("status") == "complete"
            and (not workflow or item.get("workflow") == workflow)
        ]
    rows = [
        row
        for row in rows
        if row.get("outputs") and str(row["outputs"][0]).startswith("fan/")
    ]
    rows.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return rows[:limit]


def scan_complete_videos(
    *,
    workflow: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Recent complete video jobs — bounded scan for ops/swarm pickers."""
    if settings.use_dynamodb:
        values: dict[str, Any] = {":complete": "complete", ":video": "video"}
        filter_expr = "#st = :complete AND output_type = :video"
        expr_names = {"#st": "status"}
        if workflow:
            filter_expr += " AND workflow = :workflow"
            values[":workflow"] = workflow
        table = dynamodb_table()
        kwargs: dict[str, Any] = {
            "FilterExpression": filter_expr,
            "ExpressionAttributeValues": values,
            "ExpressionAttributeNames": expr_names,
        }
        items: list[dict] = []
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        pages = 1
        while "LastEvaluatedKey" in response and pages < SCAN_PAGE_LIMIT:
            response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
            items.extend(response.get("Items", []))
            pages += 1
        rows = [deserialize(item) for item in items]
    else:
        rows = [
            deserialize(item)
            for item in memory_jobs.values()
            if item.get("status") == "complete" and item.get("output_type") == "video"
            and (not workflow or item.get("workflow") == workflow)
        ]
    rows = [
        row
        for row in rows
        if row.get("outputs") and str(row["outputs"][0]).startswith("fan/")
    ]
    rows.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return rows[:limit]


def query_by_visitor(visitor_id: str) -> list[dict] | None:
    """Query visitor history by GSI; None when index unavailable."""
    if not settings.use_dynamodb:
        return None
    table = dynamodb_table()
    kwargs = {
        "IndexName": VISITOR_HISTORY_GSI,
        "KeyConditionExpression": "visitor_id = :vid",
        "ExpressionAttributeValues": {":vid": visitor_id},
        "ScanIndexForward": False,
    }
    try:
        response = table.query(**kwargs)
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        if code in {"ValidationException", "ResourceNotFoundException"}:
            logger.info("visitor history GSI unavailable — falling back to scan")
            return None
        raise
    items: list[dict] = []
    items.extend(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = table.query(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
        items.extend(response.get("Items", []))
    return [deserialize(item) for item in items]


def load_by_share_id(share_id: str) -> dict | None:
    if settings.use_dynamodb:
        response = dynamodb_table().scan(
            FilterExpression="share_id = :sid",
            ExpressionAttributeValues={":sid": share_id},
        )
        items = response.get("Items", [])
        if not items:
            item = dynamodb_table().get_item(Key={"fan_job_id": share_id}).get("Item")
            return deserialize(item) if item else None
        return deserialize(items[0])
    for item in memory_jobs.values():
        if item.get("share_id") == share_id or item.get("fan_job_id") == share_id:
            return deserialize(item)
    return None