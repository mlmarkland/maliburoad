"""Bounded fan-job queries for Lambda — mirrors app/fan/fan_job_store scan paths."""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any

SCAN_PAGE_LIMIT = 50


def _deserialize(item: dict) -> dict:
    out = dict(item)
    duration = out.get("duration_sec")
    if isinstance(duration, Decimal):
        out["duration_sec"] = float(duration)
    return out


def scan_complete_videos(
    table_name: str,
    *,
    workflow: str | None = None,
    limit: int = 100,
    region: str | None = None,
) -> list[dict]:
    import boto3

    table = boto3.resource("dynamodb", region_name=region or os.environ.get("AWS_REGION", "us-east-1")).Table(
        table_name
    )
    values: dict[str, Any] = {":complete": "complete", ":video": "video"}
    filter_expr = "#st = :complete AND output_type = :video"
    expr_names = {"#st": "status"}
    if workflow:
        filter_expr += " AND workflow = :workflow"
        values[":workflow"] = workflow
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
    rows = [_deserialize(item) for item in items]
    rows = [
        row
        for row in rows
        if row.get("outputs") and str(row["outputs"][0]).startswith("fan/")
    ]
    rows.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return rows[:limit]


def pick_recent_complete_video(
    table_name: str,
    *,
    workflow: str | None = None,
    region: str | None = None,
) -> dict | None:
    rows = scan_complete_videos(table_name, workflow=workflow, limit=1, region=region)
    return rows[0] if rows else None