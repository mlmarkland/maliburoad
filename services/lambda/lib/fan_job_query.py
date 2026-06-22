"""Bounded fan-job queries for Lambda — uses shared fan_job_scan."""

from __future__ import annotations

import os
from typing import Any

from fan_job_scan import scan_complete_dynamo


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
    return scan_complete_dynamo(table, output_type="video", workflow=workflow, limit=limit)


def pick_recent_complete_video(
    table_name: str,
    *,
    workflow: str | None = None,
    region: str | None = None,
) -> dict | None:
    rows = scan_complete_videos(table_name, workflow=workflow, limit=1, region=region)
    return rows[0] if rows else None