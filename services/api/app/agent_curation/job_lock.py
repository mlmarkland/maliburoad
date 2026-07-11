"""Single-flight locks for agent-curation / identity jobs.

Local: file under AGENT-CURATION-JOBS/.
Lambda: S3 object with job_id + expires_at (no DynamoDB dependency).
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_TTL_SEC = 3600
LOCK_NAME_IDENTITY = "identity_expand"
LOCK_NAME_CURATION = "full_curation"
LOCK_NAME_FILM_UNKNOWN = "film_unknown"

_S3_BUCKET = os.environ.get(
    "AGENT_CURATION_FLAGS_BUCKET", "maliburoad-creatives-source-371397508650"
)
_S3_LOCK_PREFIX = os.environ.get(
    "AGENT_CURATION_LOCK_PREFIX", "fan/agent-curation/locks/"
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_lock_path(name: str) -> Path | None:
    try:
        from app.agent_curation.paths import repo_root

        root = repo_root()
        if root:
            d = root / "infra" / "green" / "AGENT-CURATION-JOBS"
            d.mkdir(parents=True, exist_ok=True)
            return d / f".lock-{name}.json"
    except Exception:
        pass
    try:
        p = Path("/tmp/agent-curation-jobs")
        p.mkdir(parents=True, exist_ok=True)
        return p / f".lock-{name}.json"
    except Exception:
        return None


def _s3():
    import boto3

    return boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def _read_lock_payload(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw or not isinstance(raw, dict):
        return None
    exp = float(raw.get("expires_at_epoch") or 0)
    if exp and exp < time.time():
        return None
    return raw


def _get_local(name: str) -> dict[str, Any] | None:
    path = _local_lock_path(name)
    if not path or not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return _read_lock_payload(data)
    except Exception:
        return None


def _put_local(name: str, payload: dict[str, Any]) -> None:
    path = _local_lock_path(name)
    if not path:
        raise RuntimeError("no local lock path")
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _del_local(name: str) -> None:
    path = _local_lock_path(name)
    if path and path.exists():
        try:
            path.unlink()
        except OSError:
            pass


def _get_s3(name: str) -> dict[str, Any] | None:
    key = f"{_S3_LOCK_PREFIX}{name}.json"
    try:
        raw = _s3().get_object(Bucket=_S3_BUCKET, Key=key)["Body"].read()
        return _read_lock_payload(json.loads(raw.decode("utf-8")))
    except Exception:
        return None


def _put_s3(name: str, payload: dict[str, Any]) -> None:
    key = f"{_S3_LOCK_PREFIX}{name}.json"
    _s3().put_object(
        Bucket=_S3_BUCKET,
        Key=key,
        Body=json.dumps(payload, indent=2).encode("utf-8"),
        ContentType="application/json",
    )


def _del_s3(name: str) -> None:
    key = f"{_S3_LOCK_PREFIX}{name}.json"
    try:
        _s3().delete_object(Bucket=_S3_BUCKET, Key=key)
    except Exception:
        pass


def _use_s3() -> bool:
    from app.agent_curation.paths import in_lambda

    return in_lambda() or os.environ.get("AGENT_CURATION_LOCK_S3", "").strip() in {
        "1",
        "true",
        "yes",
    }


def get_lock(name: str) -> dict[str, Any] | None:
    if _use_s3():
        return _get_s3(name)
    return _get_local(name) or _get_s3(name)


def try_acquire(
    name: str,
    *,
    job_id: str,
    ttl_sec: int = DEFAULT_TTL_SEC,
    meta: dict[str, Any] | None = None,
) -> tuple[bool, dict[str, Any] | None]:
    """Return (acquired, existing_or_new_payload)."""
    existing = get_lock(name)
    if existing and existing.get("job_id") != job_id:
        return False, existing
    payload = {
        "name": name,
        "job_id": job_id,
        "acquired_at": _now_iso(),
        "expires_at_epoch": time.time() + max(60, int(ttl_sec)),
        "meta": meta or {},
    }
    try:
        if _use_s3():
            # Optimistic: if existing same job_id, refresh; if none, write.
            # (No If-None-Match on all buckets; TTL handles dead holders.)
            cur = _get_s3(name)
            if cur and cur.get("job_id") != job_id:
                return False, cur
            _put_s3(name, payload)
        else:
            cur = _get_local(name)
            if cur and cur.get("job_id") != job_id:
                return False, cur
            _put_local(name, payload)
        return True, payload
    except Exception as exc:
        logger.warning("lock acquire failed %s: %s", name, exc)
        return False, existing


def release(name: str, *, job_id: str) -> bool:
    cur = get_lock(name)
    if not cur:
        return True
    if cur.get("job_id") != job_id:
        return False
    if _use_s3():
        _del_s3(name)
    else:
        _del_local(name)
    return True


def lock_for_mode(mode: str) -> str:
    m = (mode or "").strip().lower()
    if m in {
        "identity_expand",
        "identity_subset",
        "identity_expand_chunk",
        "identity_secondary",
        "identity_film_unknown",
    }:
        return LOCK_NAME_IDENTITY
    if m in {"identity_secondary", "identity_film_unknown"}:
        return LOCK_NAME_FILM_UNKNOWN
    if m in {"full_curation", "character_refs"}:
        return LOCK_NAME_CURATION
    return f"mode_{m or 'unknown'}"
