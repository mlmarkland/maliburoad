"""Corporate connectivity — pointer events, Harness HITL inbox mirror."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings


def publish_pointer_event(*, vertical: str, pointer: str, status: str = "updated") -> dict[str, Any]:
    """Publish PointerChanged to corporate EventBridge bus."""
    import boto3

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    detail = {
        "vertical": vertical,
        "pointer": pointer,
        "status": status,
        "updated_at": now,
        "account": "371397508650",
    }
    client = boto3.client("events", region_name=settings.aws_region)
    response = client.put_events(
        Entries=[
            {
                "Source": f"markland.{vertical}",
                "DetailType": "PointerChanged",
                "Detail": json.dumps(detail),
                "EventBusName": settings.corporate_event_bus,
            }
        ]
    )
    return {"detail": detail, "put_events": response.get("Entries", [])}


def load_harness_hitl_inbox() -> dict[str, Any]:
    """Read Harness HITL inbox JSON (local path or S3 URI)."""
    uri = (settings.harness_inbox_s3_uri or "").strip()
    if uri.startswith("s3://"):
        import boto3

        _, rest = uri.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        obj = boto3.client("s3").get_object(Bucket=bucket, Key=key)
        return json.loads(obj["Body"].read().decode("utf-8"))

    candidates = [
        Path(r"C:\dev\markland-makato-harness\infra\LATEST-HITL-INBOX.json"),
        Path(__file__).resolve().parents[3] / "infra" / "harness-hitl-inbox.json",
    ]
    for path in candidates:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return {"updated_at": None, "count": 0, "items": [], "note": "Run harness scripts/sync_hitl_inbox.py"}