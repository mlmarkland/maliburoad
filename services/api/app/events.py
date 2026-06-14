import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import settings

_memory_events: list[dict[str, Any]] = []


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.events_table)


def log_event(payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **payload,
    }

    if settings.use_dynamodb:
        table = _dynamodb_table()
        table.put_item(Item=record)
    else:
        _memory_events.append(record)

    return record


def list_events(limit: int = 50) -> list[dict[str, Any]]:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.scan(Limit=limit)
        return response.get("Items", [])
    return _memory_events[-limit:]