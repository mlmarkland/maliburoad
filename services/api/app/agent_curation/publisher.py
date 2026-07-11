from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.agent_curation.paths import in_lambda, local_catalog_candidates

logger = logging.getLogger(__name__)

_DEFAULT_BUCKET = "maliburoad-creatives-source-371397508650"
_DEFAULT_KEY = "fan/catalog.json"


def local_catalog_paths() -> list[Path]:
    return [p for p in local_catalog_candidates() if not in_lambda() or p.exists()]


def load_local_catalog() -> dict[str, Any]:
    for path in local_catalog_candidates():
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    # Lambda / CI: pull live catalog from S3
    return load_s3_catalog()


def load_s3_catalog(
    *,
    bucket: str = _DEFAULT_BUCKET,
    key: str = _DEFAULT_KEY,
    region: str = "us-east-1",
) -> dict[str, Any]:
    import boto3

    body = (
        boto3.client("s3", region_name=region)
        .get_object(Bucket=bucket, Key=key)["Body"]
        .read()
        .decode("utf-8")
    )
    return json.loads(body)


def write_local_catalog(catalog: dict[str, Any]) -> list[str]:
    if in_lambda():
        # Package FS is read-only; only S3 publish matters in Lambda
        return []
    catalog = dict(catalog)
    catalog["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = json.dumps(catalog, indent=2) + "\n"
    written: list[str] = []
    for path in local_catalog_candidates():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload, encoding="utf-8")
            written.append(str(path))
        except OSError as exc:
            logger.warning("skip local catalog write %s: %s", path, exc)
    return written


def publish_s3(
    catalog: dict[str, Any],
    *,
    bucket: str = _DEFAULT_BUCKET,
    key: str = _DEFAULT_KEY,
    region: str = "us-east-1",
) -> str:
    import boto3

    catalog = dict(catalog)
    catalog["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = json.dumps(catalog, indent=2).encode("utf-8")
    boto3.client("s3", region_name=region).put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="application/json",
    )
    uri = f"s3://{bucket}/{key}"
    logger.info("published %s (%s bytes)", uri, len(body))
    return uri
