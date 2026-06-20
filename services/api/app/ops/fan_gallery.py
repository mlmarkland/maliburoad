"""OPS fan gallery — staff-pick viewport for complete fan-derived jobs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any

from app.config import settings
from app.fan.jobs import FanJobStatus, _load_item
from app.fan.worker import _guess_content_type, presigned_preview_url


def _parse_created_at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fan_job_has_integrity(item: dict[str, Any]) -> bool:
    if item.get("preview_url"):
        return True
    outputs = item.get("outputs") or []
    if not outputs or not isinstance(outputs[0], str):
        return False
    key = outputs[0].lstrip("/")
    return key.startswith("fan/") and ".." not in key


def infer_has_audio(item: dict[str, Any]) -> bool:
    output_type = item.get("output_type")
    if output_type != "video":
        return False
    audio_mode = item.get("audio_mode") or "retain_if_supported"
    return audio_mode in {"retain_if_supported", "generate"}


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


def _eligible_fan_jobs(*, days: int) -> list[dict[str, Any]]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    if settings.use_dynamodb:
        items = _list_dynamodb_fan_jobs()
    else:
        items = _list_memory_fan_jobs()

    eligible: list[dict[str, Any]] = []
    for item in items:
        if item.get("status") != FanJobStatus.COMPLETE.value:
            continue
        if not fan_job_has_integrity(item):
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
    preview_url = item.get("preview_url")
    if not preview_url and output_key and settings.fan_derived_bucket:
        preview_url = presigned_preview_url(output_key)

    return {
        "fan_job_id": item["fan_job_id"],
        "created_at": item.get("created_at"),
        "template_id": item.get("template_id"),
        "style_id": item.get("style_id"),
        "output_type": item.get("output_type"),
        "output_mode": item.get("output_mode"),
        "aspect": item.get("aspect"),
        "duration_sec": item.get("duration_sec"),
        "has_audio": infer_has_audio(item),
        "preview_url": preview_url,
        "share_url": item.get("share_url"),
        "output_key": output_key,
    }


def list_ops_fan_jobs(
    *,
    days: int = 30,
    limit: int = 20,
    cursor: str | None = None,
) -> dict[str, Any]:
    limit = max(1, min(limit, 100))
    days = max(1, min(days, 90))
    items = _eligible_fan_jobs(days=days)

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
    media_url = presigned_preview_url(output_key, expires_in=3600) if settings.fan_derived_bucket else item.get(
        "preview_url"
    )
    preview_url = item.get("preview_url") or media_url
    poster_url = None
    if output_type == "video" and output_key.endswith(".mp4"):
        poster_candidate = PurePosixPath(output_key).with_suffix(".png")
        if str(poster_candidate) != output_key:
            poster_url = presigned_preview_url(str(poster_candidate), expires_in=3600)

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

    asset = BundleAsset(
        asset_id=asset_id,
        kind=kind,
        s3_bucket=settings.fan_derived_bucket,
        s3_key=output_key,
        mime=mime,
        aspect=item.get("aspect"),
        duration_sec=item.get("duration_sec"),
        has_audio=infer_has_audio(item),
        preview_url=item.get("preview_url") or presigned_preview_url(output_key),
        share_url=share_url or None,
    )

    attribution_line = "via a fan"
    x_text = f"Malibu Road — {attribution_line}"
    if share_url:
        x_text = f"{x_text}\n{share_url}"
    x_text = x_text[:280]

    telegram_text = f"🎬 Malibu Road — {attribution_line}"
    if share_url:
        telegram_text = f"{telegram_text}\n{share_url}"

    email_text = default_share_text("email")
    if share_url:
        email_text = f"{email_text}\n{share_url}"
    email_html = (
        f"<p>{email_text.replace(chr(10), '<br/>')}</p>"
        f'<p><a href="{share_url}">Watch Malibu Road</a></p>'
        if share_url
        else f"<p>{email_text.replace(chr(10), '<br/>')}</p>"
    )
    if asset.preview_url and kind == "image":
        email_html += f'<p><img src="{asset.preview_url}" alt="Malibu Road fan creation" style="max-width:100%;"/></p>'

    channel_payloads = ChannelPayloads(
        x=XChannelPayload(text=x_text, media_asset_id=asset_id),
        telegram=TelegramChannelPayload(text=telegram_text, media_asset_id=asset_id),
        email=EmailChannelPayload(
            subject="Malibu Road — fan creation",
            body_text=email_text,
            body_html=email_html,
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
    return create_bundle(body)