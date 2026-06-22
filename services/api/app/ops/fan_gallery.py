"""OPS fan gallery — staff-pick viewport for complete fan-derived jobs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any

from app.config import settings
from app.fan.jobs import FanJobStatus, _load_item
from app.fan.worker import _guess_content_type, presigned_preview_url
from app.place.assets import s3_object_exists
from app.place.channel_text import build_enriched_email_html


def _parse_created_at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fan_job_has_integrity(item: dict[str, Any]) -> bool:
    outputs = item.get("outputs") or []
    if not outputs or not isinstance(outputs[0], str):
        return False
    key = outputs[0].lstrip("/")
    if not key.startswith("fan/") or ".." in key:
        return False
    bucket = settings.fan_derived_bucket
    if bucket:
        return s3_object_exists(bucket, key)
    return bool(item.get("preview_url"))


def infer_has_audio(item: dict[str, Any]) -> bool:
    output_type = item.get("output_type")
    if output_type != "video":
        return False
    audio_mode = item.get("audio_mode") or "retain_if_supported"
    return audio_mode in {"retain_if_supported", "generate"}


def _fresh_media_url(output_key: str | None, *, expires_in: int = 3600) -> str | None:
    if not output_key or not settings.fan_derived_bucket:
        return None
    return presigned_preview_url(output_key, expires_in=expires_in)


def _poster_key_for_video(output_key: str) -> str | None:
    if not output_key.endswith(".mp4"):
        return None
    candidates = [
        str(PurePosixPath(output_key).with_suffix(".png")),
        str(PurePosixPath(output_key).with_name("clip-preview.png")),
    ]
    for candidate in candidates:
        if candidate != output_key:
            return candidate
    return None


def _resolve_thumb_key(item: dict[str, Any], output_key: str | None) -> str | None:
    if not output_key or not settings.fan_derived_bucket:
        return None
    output_type = item.get("output_type") or "image"
    bucket = settings.fan_derived_bucket
    if output_type != "video":
        return output_key if s3_object_exists(bucket, output_key) else None
    poster_key = _poster_key_for_video(output_key)
    if poster_key and s3_object_exists(bucket, poster_key):
        return poster_key
    for extra in (
        str(PurePosixPath(output_key).parent / "clip-preview.png"),
        str(PurePosixPath(output_key).with_suffix(".jpg")),
    ):
        if s3_object_exists(bucket, extra):
            return extra
    return output_key if s3_object_exists(bucket, output_key) else None


def _thumb_api_path(fan_job_id: str) -> str:
    return f"/ops/fan-jobs/{fan_job_id}/thumb"


VIDEO_THUMB_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">'
    '<rect width="120" height="120" fill="#120a1c"/>'
    '<circle cx="60" cy="60" r="28" fill="none" stroke="#00ffd5" stroke-width="3"/>'
    '<polygon points="52,44 52,76 78,60" fill="#c44dff"/>'
    "</svg>"
)


def stream_ops_fan_job_thumb(fan_job_id: str) -> tuple[bytes, str]:
    item = _load_item(fan_job_id)
    if not item or item.get("status") != FanJobStatus.COMPLETE.value:
        raise ValueError("Fan job not found or not complete")
    if not fan_job_has_integrity(item):
        raise ValueError("Fan job failed integrity check")

    outputs = item.get("outputs") or []
    output_key = outputs[0] if outputs else None
    thumb_key = _resolve_thumb_key(item, output_key)
    if not thumb_key:
        return VIDEO_THUMB_SVG.encode("utf-8"), "image/svg+xml"

    from app.place.assets import download_placement_asset
    from app.place.hitl import BundleAsset

    asset = BundleAsset(
        asset_id="thumb",
        kind="image",
        s3_bucket=settings.fan_derived_bucket,
        s3_key=thumb_key,
        mime=_guess_content_type(thumb_key, "image"),
    )
    body, mime = download_placement_asset(asset)
    if mime.startswith("video/"):
        return VIDEO_THUMB_SVG.encode("utf-8"), "image/svg+xml"
    return body, mime


def _list_memory_fan_jobs() -> list[dict[str, Any]]:
    from app.fan import jobs as fan_jobs

    return [dict(item) for item in fan_jobs._memory_jobs.values()]


def _list_dynamodb_fan_jobs() -> list[dict[str, Any]]:
    from app.fan import jobs as fan_jobs

    table = fan_jobs._dynamodb_table()
    items: list[dict[str, Any]] = []
    response = table.scan()
    items.extend(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    return [fan_jobs._deserialize(item) for item in items]


def _eligible_fan_jobs(
    *,
    days: int,
    status: str | None = None,
    workflow: str | None = None,
) -> list[dict[str, Any]]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    if settings.use_dynamodb:
        items = _list_dynamodb_fan_jobs()
    else:
        items = _list_memory_fan_jobs()

    status_filter = status or FanJobStatus.COMPLETE.value
    eligible: list[dict[str, Any]] = []
    for item in items:
        if item.get("status") != status_filter:
            continue
        if status_filter == FanJobStatus.COMPLETE.value and not fan_job_has_integrity(item):
            continue
        if workflow and item.get("workflow") != workflow:
            continue
        created_at = item.get("created_at")
        if not created_at:
            continue
        if _parse_created_at(created_at) < cutoff:
            continue
        eligible.append(item)
    eligible.sort(key=lambda row: row.get("created_at", ""), reverse=True)
    return eligible


def _gallery_row(item: dict[str, Any]) -> dict[str, Any]:
    outputs = item.get("outputs") or []
    output_key = outputs[0] if outputs else None
    output_type = item.get("output_type") or "image"
    media_url = _fresh_media_url(output_key)
    thumb_key = _resolve_thumb_key(item, output_key)
    thumb_url = _fresh_media_url(thumb_key) if thumb_key else None

    return {
        "fan_job_id": item["fan_job_id"],
        "created_at": item.get("created_at"),
        "template_id": item.get("template_id"),
        "style_id": item.get("style_id"),
        "output_type": output_type,
        "output_mode": item.get("output_mode"),
        "workflow": item.get("workflow"),
        "aspect": item.get("aspect"),
        "duration_sec": item.get("duration_sec"),
        "has_audio": infer_has_audio(item),
        "preview_url": media_url,
        "thumb_url": thumb_url,
        "thumb_api_path": _thumb_api_path(item["fan_job_id"]),
        "share_url": item.get("share_url"),
        "output_key": output_key,
    }


def list_ops_fan_jobs(
    *,
    days: int = 30,
    limit: int = 20,
    cursor: str | None = None,
    status: str | None = None,
    workflow: str | None = None,
) -> dict[str, Any]:
    limit = max(1, min(limit, 100))
    days = max(1, min(days, 90))
    if status and status not in {s.value for s in FanJobStatus}:
        raise ValueError(f"Invalid status filter: {status}")
    if workflow and workflow not in {"custom", "quick", "guided"}:
        raise ValueError(f"Invalid workflow filter: {workflow}")
    items = _eligible_fan_jobs(days=days, status=status, workflow=workflow)

    start_index = 0
    if cursor:
        for index, item in enumerate(items):
            if item["fan_job_id"] == cursor:
                start_index = index + 1
                break

    page = items[start_index : start_index + limit]
    next_cursor = page[-1]["fan_job_id"] if len(page) == limit and start_index + limit < len(items) else None
    return {
        "jobs": [_gallery_row(item) for item in page],
        "next_cursor": next_cursor,
        "days": days,
    }


def get_ops_fan_job_preview(fan_job_id: str) -> dict[str, Any]:
    item = _load_item(fan_job_id)
    if not item or item.get("status") != FanJobStatus.COMPLETE.value:
        raise ValueError("Fan job not found or not complete")
    if not fan_job_has_integrity(item):
        raise ValueError("Fan job failed integrity check")

    outputs = item.get("outputs") or []
    output_key = outputs[0]
    output_type = item.get("output_type") or "image"
    mime = _guess_content_type(output_key, output_type)
    media_url = _fresh_media_url(output_key)
    preview_url = media_url
    poster_url = None
    if output_type == "video":
        poster_key = _poster_key_for_video(output_key)
        if poster_key:
            poster_url = _fresh_media_url(poster_key)

    return {
        "fan_job_id": fan_job_id,
        "preview_url": preview_url,
        "media_url": media_url,
        "poster_url": poster_url,
        "duration_sec": item.get("duration_sec"),
        "has_audio": infer_has_audio(item),
        "output_type": output_type,
        "mime": mime,
        "aspect": item.get("aspect"),
        "share_url": item.get("share_url"),
        "template_id": item.get("template_id"),
        "style_id": item.get("style_id"),
    }


def create_bundle_from_fan_job(fan_job_id: str):
    import uuid

    from app.fan.worker import _guess_content_type
    from app.place.hitl import (
        Attribution,
        BundleAsset,
        ChannelPayloads,
        EmailChannelPayload,
        PlacementBundleIn,
        SourceRef,
        TelegramChannelPayload,
        XChannelPayload,
        create_bundle,
    )
    from app.place.live_common import default_share_text

    item = _load_item(fan_job_id)
    if not item or item.get("status") != FanJobStatus.COMPLETE.value:
        raise ValueError("Fan job not found or not complete")
    if not fan_job_has_integrity(item):
        raise ValueError("Fan job failed integrity check")

    outputs = item.get("outputs") or []
    output_key = outputs[0]
    output_type = item.get("output_type") or "image"
    kind = "video" if output_type == "video" else "image"
    mime = _guess_content_type(output_key, output_type)
    share_url = item.get("share_url") or ""
    asset_id = str(uuid.uuid4())
    media_url = _fresh_media_url(output_key)
    poster_url = None
    if kind == "video":
        poster_key = _poster_key_for_video(output_key)
        if poster_key:
            poster_url = _fresh_media_url(poster_key)

    asset = BundleAsset(
        asset_id=asset_id,
        kind=kind,
        s3_bucket=settings.fan_derived_bucket,
        s3_key=output_key,
        mime=mime,
        aspect=item.get("aspect"),
        duration_sec=item.get("duration_sec"),
        has_audio=infer_has_audio(item),
        preview_url=media_url,
        share_url=share_url or None,
        poster_url=poster_url,
    )

    attribution_line = "via a fan"
    x_text = f"Malibu Road — {attribution_line}"[:280]

    telegram_text = f"🎬 Malibu Road — {attribution_line}"
    if share_url:
        telegram_text = f"{telegram_text}\n{share_url}"

    email_text = default_share_text("email")
    if share_url:
        email_text = f"{email_text}\n{share_url}"

    channel_payloads = ChannelPayloads(
        x=XChannelPayload(text=x_text, media_asset_id=asset_id),
        telegram=TelegramChannelPayload(text=telegram_text, media_asset_id=asset_id),
        email=EmailChannelPayload(
            subject="Malibu Road — fan creation",
            body_text=email_text,
            body_html="",
            format="enriched",
        ),
    )

    body = PlacementBundleIn(
        provenance="fan_curated",
        actor_cohort="malibu_ops_team",
        source_ref=SourceRef(fan_job_id=fan_job_id),
        assets=[asset],
        attribution=Attribution(display_enabled=True),
        channel_payloads=channel_payloads,
        social_channels=["x"],
        private_channels=["telegram", "email"],
    )
    bundle = create_bundle(body)
    if bundle.channel_payloads and bundle.channel_payloads.email:
        bundle.channel_payloads.email.body_html = build_enriched_email_html(bundle)
        from app.place.hitl import _save_bundle

        _save_bundle(bundle)
    return bundle