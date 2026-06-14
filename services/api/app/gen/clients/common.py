"""Shared helpers for gen adapter HTTP clients."""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.fan.worker import presigned_preview_url


def webhook_url(adapter_id: str, fan_job_id: str) -> str:
    base = (settings.api_public_url or settings.canonical_url).rstrip("/")
    return f"{base}/gen/webhook/{adapter_id}?fan_job_id={fan_job_id}"


def build_prompt(payload: dict[str, Any]) -> str:
    user_text = (payload.get("user_text") or "").strip()
    if user_text:
        return user_text
    style_id = payload.get("style_id") or ""
    output_mode = (payload.get("output_mode") or "static").replace("_", " ")
    return f"Malibu Road · {style_id} · {output_mode}"


def map_aspect(aspect: str) -> str:
    allowed = {"1:1", "16:9", "9:16", "4:3", "3:4", "21:9", "9:21", "4:5"}
    if aspect in allowed:
        return aspect
    if aspect in {"2.39:1", "2.35:1"}:
        return "21:9"
    if aspect == "4:5":
        return "3:4"
    return "9:16"


def map_kling_aspect(aspect: str) -> str:
    allowed = {"16:9", "9:16", "1:1"}
    if aspect in allowed:
        return aspect
    if aspect in {"2.39:1", "2.35:1", "21:9", "4:5", "4:3", "3:4"}:
        return "16:9"
    return "16:9"


def map_runway_ratio(aspect: str) -> str:
    mapping = {
        "9:16": "720:1280",
        "16:9": "1280:720",
        "1:1": "960:960",
        "4:5": "1080:1350",
        "4:3": "1280:960",
    }
    return mapping.get(aspect, "720:1280")


def presign_creative_source(source_key: str, *, expires_in: int = 86_400) -> str:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.creative_source_bucket, "Key": source_key},
        ExpiresIn=expires_in,
    )


def resolve_image_url(payload: dict[str, Any]) -> str:
    if payload.get("preview_url"):
        return payload["preview_url"]
    key = payload.get("preview_source_key")
    if key:
        return presign_creative_source(key)
    raise ValueError("No image source URL available for animated generation")


def clip_duration_sec(payload: dict[str, Any], *, default: int = 5, cap: int | None = 10) -> int:
    raw = payload.get("duration_sec")
    try:
        duration = int(float(raw)) if raw is not None else default
    except (TypeError, ValueError):
        duration = default
    duration = max(3, duration)
    if cap is not None:
        duration = min(duration, cap)
    return duration