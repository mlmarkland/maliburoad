"""Generative adapter capability matrix + BYOK status (PR-11f/PR-11h)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings

GEN_SETTINGS_S3_KEY = "fan/gen/settings.json"

ADAPTER_IDS = (
    "grok_imagine",
    "runway",
    "luma",
    "kling",
    "pika",
    "midjourney",
)

_MEMORY_KEYS: dict[str, str] = {}


def _capabilities_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "data" / "gen_adapter_capabilities.json"


@lru_cache
def _load_capabilities() -> dict[str, Any]:
    path = _capabilities_path()
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache
def _load_gen_settings() -> dict[str, Any]:
    if not settings.creative_source_bucket:
        return {}
    try:
        client = _s3_client()
        response = client.get_object(
            Bucket=settings.creative_source_bucket,
            Key=GEN_SETTINGS_S3_KEY,
        )
        return json.loads(response["Body"].read().decode("utf-8"))
    except Exception:
        return {}


def gen_mode() -> str:
    env = os.environ.get("MALIBUROAD_GEN_MODE") or os.environ.get("GEN_MODE")
    if env in {"stub", "live"}:
        return env
    remote = _load_gen_settings().get("gen_mode")
    if remote in {"stub", "live"}:
        return remote
    return _load_capabilities().get("gen_mode", "stub")


def audio_retain_supported(adapter_id: str) -> bool:
    retain = _load_capabilities().get("adapters", {}).get(adapter_id, {}).get("audio_retain", False)
    return retain is True or retain == "partial"


def get_api_key(adapter_id: str) -> str | None:
    if adapter_id in _MEMORY_KEYS and _MEMORY_KEYS[adapter_id]:
        return _MEMORY_KEYS[adapter_id]
    try:
        client = _secrets_client()
        response = client.get_secret_value(SecretId=_secret_name(adapter_id))
        return response.get("SecretString")
    except Exception:
        return None


def _secret_name(adapter_id: str) -> str:
    return f"maliburoad/gen/{adapter_id}_api_key"


def _secrets_client():
    import boto3

    return boto3.client("secretsmanager", region_name=settings.aws_region)


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def secret_configured(adapter_id: str) -> bool:
    if adapter_id in _MEMORY_KEYS and _MEMORY_KEYS[adapter_id]:
        return True
    try:
        client = _secrets_client()
        client.describe_secret(SecretId=_secret_name(adapter_id))
        return True
    except Exception:
        return False


def list_integrations() -> dict[str, Any]:
    caps = _load_capabilities()
    adapters = []
    for adapter_id in ADAPTER_IDS:
        info = caps.get("adapters", {}).get(adapter_id, {})
        adapters.append(
            {
                "id": adapter_id,
                "label": info.get("label", adapter_id),
                "provider": info.get("provider", adapter_id),
                "audio_retain": info.get("audio_retain", False),
                "max_duration_sec": info.get("max_duration_sec"),
                "webhook_path": f"/gen/webhook/{adapter_id}",
                "configured": secret_configured(adapter_id),
            }
        )
    return {
        "gen_mode": gen_mode(),
        "fallback_chain": caps.get("fallback_chain", []),
        "adapters": adapters,
    }


def save_integration_key(adapter_id: str, api_key: str) -> dict[str, Any]:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")
    cleaned = (api_key or "").strip()
    if len(cleaned) < 8:
        raise ValueError("API key is too short")

    _MEMORY_KEYS[adapter_id] = cleaned

    try:
        client = _secrets_client()
        name = _secret_name(adapter_id)
        try:
            client.put_secret_value(SecretId=name, SecretString=cleaned)
        except client.exceptions.ResourceNotFoundException:
            client.create_secret(Name=name, SecretString=cleaned)
    except Exception as exc:
        _MEMORY_KEYS.pop(adapter_id, None)
        raise ValueError(f"Could not store API key in Secrets Manager: {exc}") from exc

    return {"id": adapter_id, "configured": secret_configured(adapter_id)}


def delete_integration_key(adapter_id: str) -> dict[str, Any]:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")
    _MEMORY_KEYS.pop(adapter_id, None)
    try:
        client = _secrets_client()
        client.delete_secret(SecretId=_secret_name(adapter_id), ForceDeleteWithoutRecovery=True)
    except Exception:
        pass
    return {"id": adapter_id, "configured": False}


def save_gen_settings(*, gen_mode_value: str) -> dict[str, Any]:
    if gen_mode_value not in {"stub", "live"}:
        raise ValueError("gen_mode must be stub or live")

    payload = {
        "gen_mode": gen_mode_value,
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    body = json.dumps(payload, indent=2) + "\n"

    if settings.creative_source_bucket:
        client = _s3_client()
        client.put_object(
            Bucket=settings.creative_source_bucket,
            Key=GEN_SETTINGS_S3_KEY,
            Body=body.encode("utf-8"),
            ContentType="application/json",
        )

    _load_gen_settings.cache_clear()
    return {"gen_mode": gen_mode_value, "updatedAt": payload["updatedAt"]}