"""Bounded complete-job Dynamo/memory scans — shared by API store and Lambda lib."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable

SCAN_PAGE_LIMIT = 50


def deserialize_row(item: dict) -> dict:
    out = dict(item)
    duration = out.get("duration_sec")
    if isinstance(duration, Decimal):
        out["duration_sec"] = float(duration)
    return out


def _filter_fan_output_rows(rows: list[dict]) -> list[dict]:
    filtered = [
        row
        for row in rows
        if row.get("outputs") and str(row["outputs"][0]).startswith("fan/")
    ]
    filtered.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return filtered


def scan_complete_dynamo(
    table: Any,
    *,
    output_type: str | None = None,
    workflow: str | None = None,
    limit: int = 100,
    page_limit: int = SCAN_PAGE_LIMIT,
    deserialize: Callable[[dict], dict] = deserialize_row,
) -> list[dict]:
    values: dict[str, Any] = {":complete": "complete"}
    filter_expr = "#st = :complete"
    expr_names = {"#st": "status"}
    if output_type:
        filter_expr += " AND output_type = :output_type"
        values[":output_type"] = output_type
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
    while "LastEvaluatedKey" in response and pages < page_limit:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
        items.extend(response.get("Items", []))
        pages += 1
    rows = [deserialize(item) for item in items]
    return _filter_fan_output_rows(rows)[:limit]


def scan_complete_memory(
    memory_jobs: dict[str, dict],
    *,
    output_type: str | None = None,
    workflow: str | None = None,
    limit: int = 100,
    deserialize: Callable[[dict], dict] = deserialize_row,
) -> list[dict]:
    rows = [
        deserialize(item)
        for item in memory_jobs.values()
        if item.get("status") == "complete"
        and (not output_type or item.get("output_type") == output_type)
        and (not workflow or item.get("workflow") == workflow)
    ]
    return _filter_fan_output_rows(rows)[:limit]