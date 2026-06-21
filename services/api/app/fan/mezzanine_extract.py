"""FFmpeg mezzanine scene extract (PR-10d) — clean clips, no burn-in branding."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.catalog import catalog_source_for_job, get_scene, load_fan_catalog
from app.fan.catalog_api import FILM_FULL_ID
from app.fan.timecode import parse_tc
from app.fan.worker import (
    _fit_aspect,
    _load_source_bytes,
    _put_derived_object,
)

MEZZANINE_EXTRACT_MODES = frozenset({"short_video"})
MEZZANINE_SOURCE_TYPES = frozenset({"scene", "trailer", "film"})


def needs_mezzanine_extract(item: dict[str, Any]) -> bool:
    output_mode = item.get("output_mode", "static")
    if output_mode not in MEZZANINE_EXTRACT_MODES:
        return False
    return item.get("source_type") in MEZZANINE_SOURCE_TYPES


def resolve_ffmpeg() -> str | None:
    candidates = [
        os.environ.get("FFMPEG_PATH"),
        "/opt/bin/ffmpeg",
        "/var/task/bin/ffmpeg",
        shutil.which("ffmpeg"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if path.is_file():
            return str(path)
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    bundled = Path(__file__).resolve().parents[3] / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.is_file():
        return str(bundled)
    return None


def _mezzanine_source_key() -> str:
    if settings.mezzanine_source_key:
        return settings.mezzanine_source_key
    from app.fan.mezzanine_pointer import active_source_key

    pointer_source = active_source_key()
    if pointer_source:
        return pointer_source
    catalog = load_fan_catalog()
    mezzanine = (catalog.get("assets") or {}).get("film", {}).get("mezzanine") or {}
    source_key = mezzanine.get("source_key")
    if not source_key:
        raise ValueError("Film mezzanine source MP4 is not configured in catalog")
    return source_key


def resolve_extract_source(item: dict[str, Any]) -> dict[str, Any]:
    start_tc = item.get("start_tc")
    end_tc = item.get("end_tc")
    if not start_tc or not end_tc:
        raise ValueError("start_tc and end_tc are required for mezzanine extract")

    source_type = item.get("source_type")
    duration_sec = item.get("duration_sec") or (parse_tc(end_tc) - parse_tc(start_tc))

    if source_type in {"scene", "film"}:
        scene_id = item.get("scene_id") or item.get("catalog_asset_id") or ""
        label = "Full feature" if scene_id == FILM_FULL_ID else scene_id
        return {
            "source_key": _mezzanine_source_key(),
            "start_tc": start_tc,
            "end_tc": end_tc,
            "duration_sec": duration_sec,
            "label": label,
        }

    if source_type == "trailer":
        asset_id = item.get("catalog_asset_id") or item.get("source_id") or ""
        catalog = load_fan_catalog()
        for trailer in catalog.get("assets", {}).get("trailers", []):
            if trailer.get("id") == asset_id:
                source_key = trailer.get("source_key")
                if not source_key:
                    break
                return {
                    "source_key": source_key,
                    "start_tc": start_tc,
                    "end_tc": end_tc,
                    "duration_sec": duration_sec,
                    "label": trailer.get("title") or asset_id,
                }
        raise ValueError(f"Trailer asset not found for extract: {asset_id}")

    raise ValueError(f"Unsupported source_type for mezzanine extract: {source_type}")


def _presigned_source_url(source_key: str) -> str:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.creative_source_bucket, "Key": source_key},
        ExpiresIn=3600,
    )


def _aspect_filter(aspect: str) -> str:
    if aspect == "9:16":
        return (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,"
            "setsar=1"
        )
    if aspect == "4:5":
        return (
            "scale=1080:1350:force_original_aspect_ratio=increase,"
            "crop=1080:1350,"
            "setsar=1"
        )
    if aspect == "1:1":
        return (
            "scale=1080:1080:force_original_aspect_ratio=increase,"
            "crop=1080:1080,"
            "setsar=1"
        )
    if aspect == "16:9":
        return (
            "scale=1920:1080:force_original_aspect_ratio=increase,"
            "crop=1920:1080,"
            "setsar=1"
        )
    if aspect == "2.39:1":
        return (
            "scale=1920:803:force_original_aspect_ratio=increase,"
            "crop=1920:803,"
            "setsar=1"
        )
    return "scale=1080:-2,setsar=1"


def trim_video_bytes(
    video_bytes: bytes,
    *,
    max_duration_sec: float,
    ffmpeg_bin: str,
) -> tuple[bytes, float]:
    """Trim from t=0 so Grok /videos/extensions input stays within xAI's 15s cap."""
    if not video_bytes:
        raise ValueError("trim_video_bytes received empty input")
    if max_duration_sec <= 0:
        raise ValueError("trim max_duration_sec must be positive")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        in_path = tmp_dir / "in.mp4"
        out_path = tmp_dir / "out.mp4"
        in_path.write_bytes(video_bytes)
        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(in_path),
            "-t",
            f"{max_duration_sec:.3f}",
            "-map",
            "0:v",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-map",
            "0:a?",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-y",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "ffmpeg trim failed").strip()
            raise ValueError(f"FFmpeg trim failed: {detail[:500]}")
        trimmed = out_path.read_bytes()
        if not trimmed:
            raise ValueError("FFmpeg trim produced empty output")
        return trimmed, float(max_duration_sec)


PREVIEW_VF = "scale=854:-2:flags=fast_bilinear,format=yuv420p"


def run_ffmpeg_preview_extract(
    *,
    input_url: str,
    start_sec: float,
    duration_sec: float,
    output_path: Path,
    ffmpeg_bin: str,
) -> None:
    """Low-res mezzanine slice for Studio trim preview (no aspect crop)."""
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        input_url,
        "-t",
        f"{duration_sec:.3f}",
        "-vf",
        PREVIEW_VF,
        "-map",
        "0:v",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "28",
        "-pix_fmt",
        "yuv420p",
        "-map",
        "0:a?",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-y",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "ffmpeg failed").strip()
        raise ValueError(f"FFmpeg preview extract failed: {detail[:500]}")


def run_ffmpeg_extract(
    *,
    input_url: str,
    start_sec: float,
    duration_sec: float,
    aspect: str,
    retain_audio: bool,
    output_path: Path,
    ffmpeg_bin: str,
) -> None:
    vf = f"{_aspect_filter(aspect)},format=yuv420p"
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        input_url,
        "-t",
        f"{duration_sec:.3f}",
        "-vf",
        vf,
        "-map",
        "0:v",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
    ]
    if retain_audio:
        cmd.extend(
            [
                "-map",
                "0:a?",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "48000",
            ]
        )
    else:
        cmd.append("-an")
    cmd.extend(["-movflags", "+faststart", "-y", str(output_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "ffmpeg failed").strip()
        raise ValueError(f"FFmpeg extract failed: {detail[:500]}")


def _extract_with_ffmpeg(item: dict[str, Any], ffmpeg_bin: str) -> dict[str, Any]:
    source = resolve_extract_source(item)
    input_url = _presigned_source_url(source["source_key"])
    start_sec = parse_tc(source["start_tc"])
    duration_sec = float(source["duration_sec"])
    retain_audio = item.get("audio_mode", "retain_if_supported") == "retain_if_supported"
    aspect = item.get("aspect", "9:16")
    job_id = item["fan_job_id"]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        out_path = tmp_dir / "clip.mp4"
        run_ffmpeg_extract(
            input_url=input_url,
            start_sec=start_sec,
            duration_sec=duration_sec,
            aspect=aspect,
            retain_audio=retain_audio,
            output_path=out_path,
            ffmpeg_bin=ffmpeg_bin,
        )
        mp4_bytes = out_path.read_bytes()

    asset_label = source.get("label", "scene")
    output_key = f"fan/{job_id}/clip-{asset_label}.mp4".replace("__", "")
    _put_derived_object(output_key, mp4_bytes, "video/mp4")
    item["outputs"] = [output_key]
    item["output_type"] = "video"
    audio_note = "with original audio" if retain_audio else "without audio"
    item["message"] = (
        f"Scene clip ready — {duration_sec:.0f}s MP4 {audio_note} "
        f"({source['start_tc']}→{source['end_tc']})."
    )
    return item


def _extract_stub_thumb(item: dict[str, Any]) -> dict[str, Any]:
    """Fallback when FFmpeg is unavailable (local dev / tests)."""
    from PIL import Image

    scene = get_scene(item.get("scene_id", ""))
    preview_source = catalog_source_for_job(item)
    if not preview_source.get("source_key") and not preview_source.get("preview_url") and scene:
        preview_source = {
            "preview_url": scene.get("preview_url"),
            "source_key": scene.get("thumb_key", ""),
        }
    preview_bytes = _load_source_bytes(preview_source)
    aspect = item.get("aspect", "9:16")
    image = Image.open(io.BytesIO(preview_bytes)).convert("RGB")
    image = _fit_aspect(image, aspect)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)

    job_id = item["fan_job_id"]
    output_key = f"fan/{job_id}/clip-preview.png"
    _put_derived_object(output_key, buffer.getvalue(), "image/png")
    item["outputs"] = [output_key]
    item["output_type"] = "image"
    slice_note = ""
    if item.get("start_tc") and item.get("end_tc"):
        dur = item.get("duration_sec")
        dur_label = f" ({dur}s)" if dur else ""
        slice_note = f" Slice {item['start_tc']}→{item['end_tc']}{dur_label}."
    item["message"] = (
        f"Clip preview ready.{slice_note} FFmpeg mezzanine extract unavailable in this environment."
    )
    return item


def _invoke_extract_lambda(item: dict[str, Any]) -> dict[str, Any]:
    import boto3

    client = boto3.client("lambda", region_name=settings.aws_region)
    payload = {
        **item,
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
    item["outputs"] = [result["output_key"]]
    item["output_type"] = result.get("output_type", "video")
    item["message"] = result.get("message", "Scene clip ready — MP4.")
    return item


def process_mezzanine_extract_job(item: dict[str, Any]) -> dict[str, Any]:
    mode = settings.fan_extract_mode

    if mode == "lambda" and settings.fan_extract_lambda:
        return _invoke_extract_lambda(item)

    ffmpeg_bin = resolve_ffmpeg()
    if ffmpeg_bin and mode in {"ffmpeg", "lambda", "auto"}:
        try:
            return _extract_with_ffmpeg(item, ffmpeg_bin)
        except Exception as exc:
            if mode == "ffmpeg":
                raise
            item["message"] = f"FFmpeg extract failed ({exc}); using preview fallback."
            return _extract_stub_thumb(item)

    return _extract_stub_thumb(item)