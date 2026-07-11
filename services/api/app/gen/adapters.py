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


def _parse_secret_string(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("{"):
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                for key in (
                    "api_key",
                    "XAI_API_KEY",
                    "xai_api_key",
                    "key",
                    "token",
                    "maliburoad-imagine",
                    "secret",
                ):
                    value = data.get(key)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
                string_values = [
                    str(value).strip()
                    for value in data.values()
                    if isinstance(value, str) and str(value).strip()
                ]
                if len(string_values) == 1:
                    return string_values[0]
        except json.JSONDecodeError:
            pass
    return cleaned or None


def _secret_ids(adapter_id: str) -> tuple[str, ...]:
    if adapter_id == "grok_imagine":
        # agent_curation alias first (Grok 4.5 curation plane), then imagine, then generic
        return (
            "maliburoad/gen/agent_curation",
            "maliburoad-imagine",
            f"maliburoad/gen/{adapter_id}_api_key",
        )
    return (f"maliburoad/gen/{adapter_id}_api_key",)


def _parse_kling_secret(raw: str | None) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    cleaned = raw.strip()
    if cleaned.startswith("{"):
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                access = data.get("access_key") or data.get("ak") or data.get("AccessKey")
                secret = data.get("secret_key") or data.get("sk") or data.get("SecretKey")
                if access and secret:
                    return str(access).strip(), str(secret).strip()
        except json.JSONDecodeError:
            pass
    return None, None


def get_kling_credentials() -> tuple[str | None, str | None]:
    cached = _MEMORY_KEYS.get("kling")
    if cached:
        return _parse_kling_secret(cached)
    client = _secrets_client()
    for secret_id in ("maliburoad/gen/kling_api_key", "maliburoad-kling"):
        try:
            response = client.get_secret_value(SecretId=secret_id)
            access, secret = _parse_kling_secret(response.get("SecretString"))
            if access and secret:
                return access, secret
        except Exception:
            continue
    return None, None


def get_api_key(adapter_id: str) -> str | None:
    if adapter_id in _MEMORY_KEYS and _MEMORY_KEYS[adapter_id]:
        return _MEMORY_KEYS[adapter_id]
    client = _secrets_client()
    for secret_id in _secret_ids(adapter_id):
        try:
            response = client.get_secret_value(SecretId=secret_id)
            parsed = _parse_secret_string(response.get("SecretString"))
            if parsed:
                return parsed
        except Exception:
            continue
    return None


def _secret_name(adapter_id: str) -> str:
    return _secret_ids(adapter_id)[0]


def _secrets_client():
    import boto3

    return boto3.client("secretsmanager", region_name=settings.aws_region)


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def secret_configured(adapter_id: str) -> bool:
    if adapter_id == "kling":
        access, secret = get_kling_credentials()
        return bool(access and secret)
    if adapter_id in _MEMORY_KEYS and _MEMORY_KEYS[adapter_id]:
        return True
    if get_api_key(adapter_id):
        return True
    client = _secrets_client()
    for secret_id in _secret_ids(adapter_id):
        try:
            client.describe_secret(SecretId=secret_id)
            return True
        except Exception:
            continue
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
                "auth": info.get("auth", "api_key"),
                "webhook_path": f"/gen/webhook/{adapter_id}",
                "configured": secret_configured(adapter_id),
            }
        )
    return {
        "gen_mode": gen_mode(),
        "fallback_chain": caps.get("fallback_chain", []),
        "adapters": adapters,
    }


def save_integration_key(
    adapter_id: str,
    api_key: str,
    *,
    secret_key: str | None = None,
) -> dict[str, Any]:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")
    cleaned = (api_key or "").strip()
    if adapter_id == "kling":
        cleaned_secret = (secret_key or "").strip()
        if len(cleaned) < 4 or len(cleaned_secret) < 8:
            raise ValueError("Kling requires access key and secret key")
        payload = json.dumps({"access_key": cleaned, "secret_key": cleaned_secret})
        _MEMORY_KEYS[adapter_id] = payload
        secret_string = payload
    else:
        if len(cleaned) < 8:
            raise ValueError("API key is too short")
        _MEMORY_KEYS[adapter_id] = cleaned
        secret_string = cleaned

    try:
        client = _secrets_client()
        name = _secret_name(adapter_id)
        try:
            client.put_secret_value(SecretId=name, SecretString=secret_string)
        except client.exceptions.ResourceNotFoundException:
            client.create_secret(Name=name, SecretString=secret_string)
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