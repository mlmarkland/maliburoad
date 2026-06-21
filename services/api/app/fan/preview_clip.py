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
MIN_PREVIEW_CACHE_BYTES = 2048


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
    return _preview_cache_valid(key)


def _preview_cache_valid(key: str) -> bool:
    if not settings.fan_derived_bucket:
        return False
    try:
        head = _s3_client().head_object(Bucket=settings.fan_derived_bucket, Key=key)
        return int(head.get("ContentLength") or 0) >= MIN_PREVIEW_CACHE_BYTES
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


def _invoke_preview_lambda(item: dict[str, Any], cache_key: str) -> None:
    import json

    import boto3

    if not settings.fan_extract_lambda:
        raise ValueError("Fan extract Lambda is not configured")
    client = boto3.client("lambda", region_name=settings.aws_region)
    payload = {
        **item,
        "extract_kind": "preview",
        "output_key": cache_key,
        "creative_source_bucket": settings.creative_source_bucket,
        "fan_derived_bucket": settings.fan_derived_bucket,
        "aws_region": settings.aws_region,
        "mezzanine_source_key": settings.mezzanine_source_key,
    }
    response = client.invoke(
        FunctionName=settings.fan_extract_lambda,
        InvocationType="RequestResponse",
        Payload=json.dumps(payload, default=str).encode("utf-8"),
    )
    raw = response["Payload"].read()
    result = json.loads(raw)
    if response.get("FunctionError"):
        raise ValueError(result.get("errorMessage", "Fan extract Lambda failed"))
    if result.get("error"):
        raise ValueError(result["error"])
    if not _preview_cache_valid(cache_key):
        raise ValueError("Preview Lambda did not produce a valid clip")


def process_preview_extract_job(event: dict[str, Any]) -> dict[str, Any]:
    """Run in maliburoad-fan-extract Lambda (has bundled FFmpeg)."""
    output_key = event.get("output_key")
    if not output_key:
        raise ValueError("output_key is required for preview extract")

    ffmpeg_bin = resolve_ffmpeg()
    if not ffmpeg_bin:
        raise ValueError("FFmpeg not available for preview extract")

    item = {
        "fan_job_id": event.get("fan_job_id", "preview"),
        "source_type": event.get("source_type", "scene"),
        "catalog_asset_id": event.get("catalog_asset_id") or event.get("scene_id"),
        "scene_id": event.get("scene_id"),
        "start_tc": event.get("start_tc"),
        "end_tc": event.get("end_tc"),
        "duration_sec": event.get("duration_sec"),
        "aspect": event.get("aspect", "16:9"),
        "audio_mode": event.get("audio_mode", "retain_if_supported"),
    }
    mp4_bytes = _generate_preview_mp4(item, ffmpeg_bin)
    _put_preview_cache(output_key, mp4_bytes)
    return {
        "output_key": output_key,
        "output_type": "video",
        "message": "Preview clip ready.",
    }


def _generate_preview_clip_bytes(
    item: dict[str, Any],
    *,
    mode: str,
) -> None:
    cache_key = item.pop("_cache_key")
    ffmpeg_bin = resolve_ffmpeg()

    if mode == "lambda" and settings.fan_extract_lambda:
        _invoke_preview_lambda(item, cache_key)
        return

    if ffmpeg_bin and mode in {"ffmpeg", "auto"}:
        try:
            mp4_bytes = _generate_preview_mp4(item, ffmpeg_bin)
            _put_preview_cache(cache_key, mp4_bytes)
            return
        except Exception as exc:
            if mode == "ffmpeg":
                raise ValueError(f"Preview clip generation failed: {exc}") from exc
            if settings.fan_extract_lambda:
                _invoke_preview_lambda(item, cache_key)
                return

    if settings.fan_extract_lambda and mode in {"lambda", "auto"}:
        _invoke_preview_lambda(item, cache_key)
        return

    if mode in {"ffmpeg", "lambda"}:
        raise ValueError("Preview clip generation failed — FFmpeg/Lambda unavailable")

    _put_preview_cache(cache_key, _preview_stub_mp4())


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
    was_cached = _preview_cache_valid(cache_key)

    if not was_cached:
        mode = (settings.fan_preview_clip_mode or settings.fan_extract_mode or "auto").lower()
        item = _preview_item(asset_id, slice_info, source_type=timeline["source_type"])
        item["_cache_key"] = cache_key
        _generate_preview_clip_bytes(item, mode=mode)

    return PreviewClipOut(
        url=presigned_preview_url(cache_key),
        duration_sec=float(slice_info["duration_sec"]),
        start_tc=str(slice_info["start_tc"]),
        end_tc=str(slice_info["end_tc"]),
        cached=was_cached,
        asset_id=asset_id,
    )