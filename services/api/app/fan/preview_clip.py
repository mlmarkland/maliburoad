"""Cached mezzanine preview clips for Studio trim scrubber (PR-studio-trim-preview-a)."""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.config import settings
from app.fan.catalog_api import asset_timeline
from app.fan.mezzanine_extract import (
    _presigned_source_url,
    resolve_extract_source,
    resolve_ffmpeg,
    run_ffmpeg_preview_extract,
)
from app.fan.rate_limit import check_preview_clip_rate_limit
from app.fan.timecode import parse_tc, validate_fan_slice
from app.fan.worker import _put_derived_object, presigned_preview_url

PREVIEW_CACHE_PREFIX = "fan/preview-cache/"
PREVIEW_CACHE_CONTROL = "public,max-age=86400"


class PreviewClipOut(BaseModel):
    url: str
    duration_sec: float
    start_tc: str
    end_tc: str
    cached: bool
    asset_id: str


def _cache_key(asset_id: str, start_tc: str, end_tc: str) -> str:
    digest = hashlib.sha256(f"{asset_id}|{start_tc}|{end_tc}".encode()).hexdigest()[:32]
    return f"{PREVIEW_CACHE_PREFIX}{digest}.mp4"


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def _preview_cache_exists(key: str) -> bool:
    if not settings.fan_derived_bucket:
        return False
    try:
        _s3_client().head_object(Bucket=settings.fan_derived_bucket, Key=key)
        return True
    except Exception:
        return False


def _put_preview_cache(key: str, body: bytes) -> None:
    if not settings.fan_derived_bucket:
        raise ValueError("Fan derived bucket is not configured")
    client = _s3_client()
    client.put_object(
        Bucket=settings.fan_derived_bucket,
        Key=key,
        Body=body,
        ContentType="video/mp4",
        CacheControl=PREVIEW_CACHE_CONTROL,
    )


def resolve_preview_slice(
    asset_id: str,
    start_tc: str,
    end_tc: str,
    *,
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    timeline = asset_timeline(asset_id, decoder_unlocked=decoder_unlocked)
    source_type = timeline.get("source_type")
    if source_type not in {"scene", "trailer", "film"}:
        raise ValueError("Preview clip not available for this asset type")

    bounds = timeline["bounds"]
    bounds_start = parse_tc(bounds["start_tc"])
    bounds_end = parse_tc(bounds["end_tc"])
    start = parse_tc(start_tc)
    end = parse_tc(end_tc)
    if start < bounds_start - 0.05 or end > bounds_end + 0.05:
        raise ValueError("Trim range must stay within scene bounds")

    return validate_fan_slice(
        start_tc,
        end_tc,
        film_duration_sec=timeline.get("film_duration_sec"),
        max_slice_sec=float(timeline["max_slice_sec"]),
    )


def _preview_item(asset_id: str, slice_info: dict[str, Any], *, source_type: str) -> dict[str, Any]:
    return {
        "fan_job_id": "preview",
        "source_type": source_type,
        "catalog_asset_id": asset_id,
        "scene_id": asset_id,
        "start_tc": slice_info["start_tc"],
        "end_tc": slice_info["end_tc"],
        "duration_sec": slice_info["duration_sec"],
        "aspect": "16:9",
        "audio_mode": "retain_if_supported",
    }


def _generate_preview_mp4(item: dict[str, Any], ffmpeg_bin: str) -> bytes:
    source = resolve_extract_source(item)
    input_url = _presigned_source_url(source["source_key"])
    start_sec = parse_tc(source["start_tc"])
    duration_sec = float(source["duration_sec"])

    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "preview.mp4"
        run_ffmpeg_preview_extract(
            input_url=input_url,
            start_sec=start_sec,
            duration_sec=duration_sec,
            output_path=out_path,
            ffmpeg_bin=ffmpeg_bin,
        )
        mp4_bytes = out_path.read_bytes()
        if not mp4_bytes:
            raise ValueError("FFmpeg preview produced empty output")
        return mp4_bytes


def _preview_stub_mp4() -> bytes:
    """Minimal valid MP4 for local/test environments without FFmpeg."""
    return (
        b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2mp41"
        b"\x00\x00\x00\x08free"
        b"\x00\x00\x00\x08mdat"
    )


def get_preview_clip(
    asset_id: str,
    *,
    start_tc: str,
    end_tc: str,
    client_ip: str | None = None,
    decoder_unlocked: bool = False,
) -> PreviewClipOut:
    check_preview_clip_rate_limit(client_ip or "")

    slice_info = resolve_preview_slice(
        asset_id,
        start_tc,
        end_tc,
        decoder_unlocked=decoder_unlocked,
    )
    timeline = asset_timeline(asset_id, decoder_unlocked=decoder_unlocked)
    cache_key = _cache_key(asset_id, slice_info["start_tc"], slice_info["end_tc"])
    was_cached = _preview_cache_exists(cache_key)

    if not was_cached:
        mode = (settings.fan_preview_clip_mode or settings.fan_extract_mode or "auto").lower()
        ffmpeg_bin = resolve_ffmpeg()
        if ffmpeg_bin and mode in {"ffmpeg", "lambda", "auto"}:
            item = _preview_item(asset_id, slice_info, source_type=timeline["source_type"])
            try:
                mp4_bytes = _generate_preview_mp4(item, ffmpeg_bin)
            except Exception as exc:
                if mode == "ffmpeg":
                    raise ValueError(f"Preview clip generation failed: {exc}") from exc
                mp4_bytes = _preview_stub_mp4()
        else:
            mp4_bytes = _preview_stub_mp4()
        _put_preview_cache(cache_key, mp4_bytes)

    return PreviewClipOut(
        url=presigned_preview_url(cache_key),
        duration_sec=float(slice_info["duration_sec"]),
        start_tc=str(slice_info["start_tc"]),
        end_tc=str(slice_info["end_tc"]),
        cached=was_cached,
        asset_id=asset_id,
    )