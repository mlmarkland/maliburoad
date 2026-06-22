"""Live generative adapter submit + status polling (PR-11h)."""

from __future__ import annotations

import logging
import math
from typing import Any

import httpx

from app.config import settings
from app.fan.jobs import FanJobStatus, _save
from app.fan.worker import presigned_preview_url
from app.gen.adapters import ADAPTER_IDS
from app.gen.clients.common import resolve_image_url
from app.gen.clients.kling import (
    build_remix_chain as build_kling_remix_chain,
    fetch_kling_image2video,
    fetch_kling_video_extend,
    next_extension_seconds as kling_next_extension_seconds,
    parse_kling_video_result,
    submit_kling_job,
    submit_kling_video_extend,
    task_status as kling_task_status,
)
from app.gen.clients.grok_imagine import (
    GROK_EXTEND_MAX_INPUT_SEC,
    GROK_EXTEND_STALLED_MESSAGE,
    GROK_MAX_EXTEND_HOPS,
    GROK_VIDEO_MAX_API_CALLS,
    build_grok_video_chain,
    chain_extend_complete,
    fetch_grok_image,
    fetch_grok_video,
    grok_fan_error_message,
    next_chain_extend_seconds,
    parse_grok_image_result,
    parse_grok_video_result,
    submit_grok_imagine_job,
    submit_grok_video_extension,
    upload_grok_video_file,
)
from app.gen.clients.luma import fetch_luma_generation, submit_luma_job
from app.gen.clients.runway import fetch_runway_task, submit_runway_job
from app.gen.grok_chain_log import log_grok_chain
from app.gen.webhooks import complete_from_remote_url

logger = logging.getLogger(__name__)


def _download_parent_output_bytes(parent_output_key: str) -> bytes:
    bucket = settings.fan_derived_bucket
    if not bucket:
        raise ValueError("Fan derived bucket is not configured for extend remix")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    response = client.get_object(Bucket=bucket, Key=parent_output_key)
    body = response["Body"].read()
    if not body:
        raise ValueError("Parent remix output was empty")
    return body


def extend_from_parent_output(item: dict[str, Any]) -> str:
    """Seed a cross-job extend remix from a completed parent output in fan_derived_bucket."""
    parent_output_key = item.get("extend_parent_output_key")
    if not parent_output_key:
        raise ValueError("Missing parent output key for extend remix")

    video_bytes = _download_parent_output_bytes(parent_output_key)
    stage_bytes, staged_input_sec = _prepare_extend_stage_bytes(
        video_bytes,
        reported_sec=item.get("duration_sec"),
    )
    item["extend_parent_input_sec"] = staged_input_sec

    fan_job_id = item["fan_job_id"]
    staged_key = f"fan/{fan_job_id}/extend-parent-input.mp4"
    bucket = settings.fan_derived_bucket
    if not bucket:
        raise ValueError("Fan derived bucket is not configured for extend remix")

    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    client.put_object(
        Bucket=bucket,
        Key=staged_key,
        Body=stage_bytes,
        ContentType="video/mp4",
    )
    log_grok_chain(
        "extend_parent_staged",
        fan_job_id=fan_job_id,
        parent_output_key=parent_output_key,
        staged_key=staged_key,
        video_bytes=len(stage_bytes),
        staged_input_sec=staged_input_sec,
    )
    return presigned_preview_url(staged_key, expires_in=86_400)


def prepare_live_payload(item: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Attach presigned media URLs adapters can fetch."""
    live = dict(payload)
    output_mode = live.get("output_mode", "static")
    source_type = live.get("source_type") or item.get("source_type")

    if output_mode in {"long_remix", "animated"} and item.get("extend_parent_output_key"):
        live["input_video_url"] = extend_from_parent_output(item)
    elif output_mode in {"long_remix", "animated"} and source_type in {"scene", "trailer", "film"}:
        if item.get("start_tc") and item.get("end_tc"):
            live["input_video_url"] = _prepare_input_video_url(item)
        elif output_mode == "long_remix":
            raise ValueError("Grok extender requires start_tc and end_tc for mezzanine extract")

    if output_mode in {"static", "animated"}:
        try:
            live["input_image_url"] = resolve_image_url(live)
        except ValueError:
            pass

    if item.get("gen_target_sec") is not None:
        live["gen_target_sec"] = item.get("gen_target_sec")
    if item.get("gen_extend_sec") is not None:
        live["gen_extend_sec"] = item.get("gen_extend_sec")
    live["source_type"] = source_type
    return live


def _prepare_input_video_url(item: dict[str, Any]) -> str:
    if not item.get("start_tc") or not item.get("end_tc"):
        raise ValueError("Scene video modes require start_tc and end_tc for mezzanine extract")

    from app.fan.mezzanine_extract import process_mezzanine_extract_job

    work_item = dict(item)
    work_item["output_mode"] = "short_video"
    result = process_mezzanine_extract_job(work_item)
    output_key = result["outputs"][0]
    return presigned_preview_url(output_key, expires_in=86_400)


def _download_remote_video(video_url: str) -> bytes:
    response = httpx.get(video_url, timeout=120.0, follow_redirects=True)
    response.raise_for_status()
    body = response.content
    if not body:
        raise ValueError("Grok video output was empty")
    return body


def _stage_remote_video_to_s3(item: dict[str, Any], video_url: str, *, video_bytes: bytes | None = None) -> str:
    fan_job_id = item["fan_job_id"]
    key = f"fan/{fan_job_id}/remix-edit.mp4"
    bucket = settings.fan_derived_bucket
    if not bucket:
        return video_url

    body = video_bytes if video_bytes is not None else _download_remote_video(video_url)

    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="video/mp4",
    )
    return key


def _prepare_extend_stage_bytes(
    video_bytes: bytes,
    *,
    reported_sec: float | None,
) -> tuple[bytes, float]:
    """Trim extend-chain staging input to xAI's 15s cap when Grok overshoots duration."""
    from app.fan.mezzanine_extract import resolve_ffmpeg, trim_video_bytes

    reported = float(reported_sec or 0.0)
    if reported <= GROK_EXTEND_MAX_INPUT_SEC + 0.05:
        return video_bytes, reported if reported > 0 else float(GROK_EXTEND_MAX_INPUT_SEC)

    ffmpeg_bin = resolve_ffmpeg()
    if not ffmpeg_bin:
        raise ValueError(
            "Grok extend output exceeded 15s and FFmpeg is unavailable to trim for the next hop"
        )
    trimmed, staged_sec = trim_video_bytes(
        video_bytes,
        max_duration_sec=float(GROK_EXTEND_MAX_INPUT_SEC),
        ffmpeg_bin=ffmpeg_bin,
    )
    return trimmed, staged_sec


def _stage_edit_for_extend(
    chain: dict[str, Any],
    item: dict[str, Any],
    video_url: str,
    *,
    reported_sec: float | None = None,
) -> None:
    """Persist edit output for extend hops — xAI file_id first, S3 for ops recovery."""
    fan_job_id = item.get("fan_job_id")
    video_bytes = _download_remote_video(video_url)
    stage_bytes, staged_input_sec = _prepare_extend_stage_bytes(
        video_bytes,
        reported_sec=reported_sec if reported_sec is not None else chain.get("current_sec"),
    )
    chain["last_grok_video_url"] = video_url
    chain["staged_input_sec"] = staged_input_sec
    chain["staged_edit_file_id"] = upload_grok_video_file(video_bytes=stage_bytes)
    chain["staged_edit_key"] = _stage_remote_video_to_s3(
        item,
        video_url,
        video_bytes=stage_bytes,
    )
    log_grok_chain(
        "stage_video",
        fan_job_id=fan_job_id,
        chain=chain,
        video_bytes=len(stage_bytes),
        trimmed_from=len(video_bytes) if len(stage_bytes) != len(video_bytes) else None,
        staged_input_sec=staged_input_sec,
    )


def _extend_video_source(chain: dict[str, Any], fallback_url: str) -> tuple[str | None, str | None]:
    """Prefer fresh xAI file_id from last hop, else Grok-hosted URL — never presigned S3."""
    grok_url = chain.get("last_grok_video_url") or fallback_url
    file_id = chain.get("staged_edit_file_id")
    if file_id:
        return None, str(file_id)
    if grok_url:
        return str(grok_url), None
    return None, None


def _complete_from_staged_edit(item: dict[str, Any], chain: dict[str, Any], *, message: str) -> dict[str, Any]:
    from app.gen.webhooks import complete_external_job

    staged_key = chain.get("staged_edit_key")
    if not staged_key or not settings.fan_derived_bucket:
        raise ValueError("No staged edit available to deliver")

    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    response = client.get_object(Bucket=settings.fan_derived_bucket, Key=staged_key)
    output_bytes = response["Body"].read()
    item.pop("grok_chain", None)
    item["message"] = message
    return complete_external_job(
        item,
        output_bytes,
        content_type="video/mp4",
        ext="mp4",
        output_type="video",
    )


def _grok_step_message(chain: dict[str, Any], *, extend_sec: int = 0) -> str:
    planned = int(chain.get("planned_calls") or 1)
    used = int(chain.get("api_calls_used") or 0)
    step = min(used + 1, planned)
    if chain.get("phase") == "edit":
        return f"Reimagining your clip… (step {step} of {planned})"
    if chain.get("mode") == "extender":
        add_target = int(chain.get("extend_add_sec") or 0)
        added = int(chain.get("extend_added_sec") or 0)
        return f"Adding +{extend_sec}s more ({added}/{add_target} added)… (step {step} of {planned})"
    target = chain.get("target_output_sec")
    if target:
        return f"Finishing your clip ({int(target)}s)… (step {step} of {planned})"
    return f"Finishing your clip… (step {step} of {planned})"


def _submit_grok_extend_hop(
    item: dict[str, Any],
    chain: dict[str, Any],
    *,
    video_url: str,
    extend_sec: int,
) -> dict[str, Any] | None:
    fan_job_id = item.get("fan_job_id")
    if int(chain.get("api_calls_used") or 0) >= GROK_VIDEO_MAX_API_CALLS:
        log_grok_chain("extend_rejected_api_cap", level=logging.WARNING, fan_job_id=fan_job_id, chain=chain)
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = (
            "Your settings are too long for Grok Imagine — try shortening your duration."
        )
        item.pop("grok_chain", None)
        _save(item)
        return item
    if int(chain.get("extend_hops_used") or 0) >= GROK_MAX_EXTEND_HOPS:
        log_grok_chain("extend_rejected_hop_cap", level=logging.WARNING, fan_job_id=fan_job_id, chain=chain)
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = (
            "Your settings are too long for Grok Imagine — try shortening your duration."
        )
        item.pop("grok_chain", None)
        _save(item)
        return item

    video_url_input, video_file_id = _extend_video_source(chain, video_url)
    source_kind = "file_id" if video_file_id else "url" if video_url_input else "missing"
    log_grok_chain(
        "extend_submit",
        fan_job_id=fan_job_id,
        chain=chain,
        extend_sec=extend_sec,
        source=source_kind,
    )
    try:
        request_id = submit_grok_video_extension(
            video_url=video_url_input,
            video_file_id=video_file_id,
            prompt=str(chain.get("prompt") or ""),
            duration=extend_sec,
        )
    except ValueError as exc:
        log_grok_chain(
            "extend_submit_error",
            level=logging.WARNING,
            fan_job_id=fan_job_id,
            chain=chain,
            extend_sec=extend_sec,
            source=source_kind,
            error=str(exc)[:240],
        )
        if chain.get("staged_edit_key"):
            return _complete_from_staged_edit(
                item,
                chain,
                message=(
                    "Grok Imagine could not extend this clip — delivering your reimagined edit instead."
                ),
            )
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = str(exc)
        item.pop("grok_chain", None)
        _save(item)
        return item
    chain["phase"] = "extend"
    chain["api_calls_used"] = int(chain.get("api_calls_used") or 0) + 1
    chain["extend_hops_used"] = int(chain.get("extend_hops_used") or 0) + 1
    chain["last_request_id"] = request_id
    item["external_job_id"] = request_id
    item["grok_chain"] = chain
    item["message"] = _grok_step_message(chain, extend_sec=extend_sec)
    log_grok_chain(
        "extend_queued",
        fan_job_id=fan_job_id,
        chain=chain,
        request_id=request_id,
        extend_sec=extend_sec,
        source=source_kind,
    )
    _save(item)
    return None


def submit_live_job(item: dict[str, Any], adapter_id: str, payload: dict[str, Any]) -> str:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")

    live_payload = prepare_live_payload(item, payload)
    fan_job_id = item["fan_job_id"]

    if adapter_id == "grok_imagine":
        output_mode = live_payload.get("output_mode")
        if output_mode in {"long_remix", "animated"} and live_payload.get("input_video_url"):
            chain = build_grok_video_chain(live_payload)
            item["grok_chain"] = chain
            log_grok_chain(
                "chain_built",
                fan_job_id=fan_job_id,
                chain=chain,
                output_mode=output_mode,
                gen_extend_sec=live_payload.get("gen_extend_sec"),
                gen_target_sec=live_payload.get("gen_target_sec"),
                trim_sec=live_payload.get("duration_sec"),
            )

        provider_job_id = submit_grok_imagine_job(fan_job_id=fan_job_id, payload=live_payload)

        if provider_job_id.startswith("sync:"):
            if output_mode == "static":
                item["message"] = "Grok is restyling your image…"
            return provider_job_id

        if item.get("grok_chain"):
            chain = item["grok_chain"]
            chain["last_request_id"] = provider_job_id
            chain["api_calls_used"] = 1
            item["grok_chain"] = chain
            item["message"] = _grok_step_message(chain)
            log_grok_chain(
                "edit_queued",
                fan_job_id=fan_job_id,
                chain=chain,
                request_id=provider_job_id,
                output_mode=output_mode,
            )
        elif output_mode == "static":
            item["message"] = "Grok is restyling your image…"
        return provider_job_id

    if adapter_id == "kling":
        provider_job_id = submit_kling_job(fan_job_id=fan_job_id, payload=live_payload)
        if live_payload.get("output_mode") == "long_remix":
            item["kling_chain"] = build_kling_remix_chain(live_payload)
        return provider_job_id
    if adapter_id == "luma":
        return submit_luma_job(fan_job_id=fan_job_id, payload=live_payload)
    if adapter_id == "runway":
        if live_payload.get("output_mode") == "long_remix":
            raise ValueError(
                "Runway does not support long remix in v1 — pick Luma in studio or ops fallback chain"
            )
        return submit_runway_job(fan_job_id=fan_job_id, payload=live_payload)

    if adapter_id == "pika":
        raise ValueError(
            "Pika live dispatch is not wired in v1 — use Grok Imagine, Kling, Luma, or Runway"
        )
    if adapter_id == "midjourney":
        raise ValueError("Midjourney is image-only and not supported for fan video jobs")

    raise ValueError(
        f"Live dispatch is not implemented for {adapter_id} — configure Grok Imagine (maliburoad-imagine secret)"
    )


def maybe_poll_external_job(item: dict[str, Any]) -> dict[str, Any]:
    if item.get("status") != FanJobStatus.QUEUED_EXTERNAL.value:
        return item

    from app.gen.gc import external_job_timed_out, fail_external_job_gc

    if external_job_timed_out(item):
        return fail_external_job_gc(item)

    adapter_id = item.get("gen_adapter")
    external_id = item.get("external_job_id")
    if not adapter_id or not external_id:
        return item

    try:
        if adapter_id == "grok_imagine":
            if (item.get("output_mode") or "") == "static":
                item = _poll_grok_image(item, external_id)
            else:
                item = _poll_grok_imagine(item, external_id)
        elif adapter_id == "kling":
            item = _poll_kling(item, external_id)
        elif adapter_id == "luma":
            item = _poll_luma(item, external_id)
        elif adapter_id == "runway":
            item = _poll_runway(item, external_id)
    except Exception as exc:
        chain = item.get("grok_chain") or {}
        if adapter_id == "grok_imagine":
            log_grok_chain(
                "poll_exception",
                level=logging.ERROR,
                fan_job_id=item.get("fan_job_id"),
                chain=chain,
                request_id=external_id,
                error=str(exc)[:240],
            )
        if adapter_id == "grok_imagine" and chain.get("staged_edit_key"):
            try:
                return _complete_from_staged_edit(
                    item,
                    chain,
                    message=(
                        "Grok Imagine hit an error during extension — delivering your reimagined edit instead."
                    ),
                )
            except Exception:
                pass
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = f"Polling {adapter_id}: {exc}"
        item.pop("grok_chain", None)
        _save(item)
    return item


def _poll_grok_image(item: dict[str, Any], request_id: str) -> dict[str, Any]:
    if request_id.startswith("sync:"):
        url = request_id.split("sync:", 1)[1]
        return complete_from_remote_url(
            item,
            url,
            content_type="image/png",
            ext="png",
            output_type="image",
        )

    data = fetch_grok_image(request_id)
    status = (data.get("status") or "done").lower()
    if status == "pending":
        return item
    if status in {"failed", "expired"}:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = grok_fan_error_message(data.get("error"))
        _save(item)
        return item

    image_url = parse_grok_image_result(data)
    if not image_url:
        return item

    return complete_from_remote_url(
        item,
        image_url,
        content_type="image/png",
        ext="png",
        output_type="image",
    )


def _poll_grok_imagine(item: dict[str, Any], request_id: str) -> dict[str, Any]:
    chain = item.get("grok_chain") or {}
    fan_job_id = item.get("fan_job_id")
    if chain and chain.get("last_request_id") and chain["last_request_id"] != request_id:
        log_grok_chain(
            "poll_stale_request",
            level=logging.DEBUG,
            fan_job_id=fan_job_id,
            chain=chain,
            request_id=request_id,
        )
        return item

    data = fetch_grok_video(request_id)
    status = (data.get("status") or "").lower()
    if status == "pending":
        return item
    if status in {"failed", "expired"}:
        err = data.get("error") or {}
        log_grok_chain(
            "poll_failed",
            level=logging.WARNING,
            fan_job_id=fan_job_id,
            chain=chain,
            request_id=request_id,
            xai_status=status,
            xai_code=err.get("code"),
            xai_message=str(err.get("message") or "")[:240],
        )
        if chain.get("phase") == "extend":
            last_url = chain.get("last_grok_video_url")
            edit_sec = int(chain.get("edit_sec") or 0)
            current_sec = int(chain.get("current_sec") or 0)
            if last_url and current_sec > edit_sec:
                log_grok_chain(
                    "deliver_partial_combined",
                    fan_job_id=fan_job_id,
                    chain=chain,
                    request_id=request_id,
                    delivery="last_grok_video_url",
                )
                item.pop("grok_chain", None)
                item["message"] = GROK_EXTEND_STALLED_MESSAGE
                return complete_from_remote_url(
                    item,
                    str(last_url),
                    content_type="video/mp4",
                    ext="mp4",
                    output_type="video",
                )
            if chain.get("staged_edit_key"):
                try:
                    log_grok_chain(
                        "deliver_partial_staged_edit",
                        fan_job_id=fan_job_id,
                        chain=chain,
                        request_id=request_id,
                        delivery="staged_edit_key",
                    )
                    return _complete_from_staged_edit(
                        item,
                        chain,
                        message=(
                            "Grok Imagine could not extend this clip — delivering your reimagined edit instead."
                        ),
                    )
                except Exception:
                    pass
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = grok_fan_error_message(data.get("error"))
        item.pop("grok_chain", None)
        _save(item)
        return item
    if status != "done":
        return item

    video_url, video_duration = parse_grok_video_result(data)
    if not video_url:
        return item

    if not chain:
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    prev_sec = int(chain.get("current_sec") or 0)
    reported = float(video_duration or 0.0)
    new_sec = int(math.ceil(max(float(prev_sec), reported))) if reported > 0 else prev_sec
    if chain.get("phase") == "extend" and new_sec <= prev_sec:
        log_grok_chain(
            "extend_stalled",
            level=logging.WARNING,
            fan_job_id=fan_job_id,
            chain=chain,
            request_id=request_id,
            prev_sec=prev_sec,
            new_sec=new_sec,
        )
        item.pop("grok_chain", None)
        item["message"] = GROK_EXTEND_STALLED_MESSAGE
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    chain["current_sec"] = new_sec
    chain["last_grok_video_url"] = video_url
    log_grok_chain(
        "poll_done",
        fan_job_id=fan_job_id,
        chain=chain,
        request_id=request_id,
        prev_sec=prev_sec,
        new_sec=new_sec,
        reported_duration=video_duration,
    )

    if chain.get("phase") == "edit":
        chain["edit_sec"] = new_sec
        try:
            _stage_edit_for_extend(chain, item, video_url, reported_sec=reported)
        except Exception as exc:
            log_grok_chain(
                "stage_failed",
                level=logging.ERROR,
                fan_job_id=fan_job_id,
                chain=chain,
                request_id=request_id,
                error=str(exc)[:240],
            )
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
            item.pop("grok_chain", None)
            _save(item)
            return item

        extend_sec = next_chain_extend_seconds(chain)
        if extend_sec <= 0 or chain_extend_complete({**chain, "phase": "extend"}):
            log_grok_chain(
                "complete_after_edit",
                fan_job_id=fan_job_id,
                chain=chain,
                request_id=request_id,
                extend_sec=extend_sec,
            )
            item.pop("grok_chain", None)
            return complete_from_remote_url(
                item,
                video_url,
                content_type="video/mp4",
                ext="mp4",
                output_type="video",
            )

        item["grok_chain"] = chain
        completed = _submit_grok_extend_hop(item, chain, video_url=video_url, extend_sec=extend_sec)
        return completed or item

    if chain.get("mode") == "extender":
        prev_added = int(chain.get("extend_added_sec") or 0)
        chain["extend_added_sec"] = prev_added + max(0, new_sec - prev_sec)
        if new_sec > prev_sec:
            try:
                _stage_edit_for_extend(chain, item, video_url, reported_sec=reported)
            except Exception as exc:
                log_grok_chain(
                    "restage_failed",
                    level=logging.WARNING,
                    fan_job_id=fan_job_id,
                    chain=chain,
                    request_id=request_id,
                    error=str(exc)[:240],
                )
                chain["last_grok_video_url"] = video_url
                chain.pop("staged_edit_file_id", None)

    if chain_extend_complete(chain):
        log_grok_chain("complete_extend_target_met", fan_job_id=fan_job_id, chain=chain, request_id=request_id)
        item.pop("grok_chain", None)
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    extend_sec = next_chain_extend_seconds(chain)
    if extend_sec <= 0:
        log_grok_chain(
            "complete_extend_blocked",
            fan_job_id=fan_job_id,
            chain=chain,
            request_id=request_id,
            reason="no_extend_sec_or_input_cap",
        )
        item.pop("grok_chain", None)
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    item["grok_chain"] = chain
    completed = _submit_grok_extend_hop(item, chain, video_url=video_url, extend_sec=extend_sec)
    return completed or item


def _poll_kling(item: dict[str, Any], task_id: str) -> dict[str, Any]:
    chain = item.get("kling_chain") or {}
    query_path = chain.get("query_path") or "/v1/videos/image2video"
    if query_path.endswith("video-extend"):
        data = fetch_kling_video_extend(task_id)
    else:
        data = fetch_kling_image2video(task_id)

    status = kling_task_status(data)
    if status in {"submitted", "processing"}:
        return item
    if status == "failed":
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = data.get("task_status_msg") or "Kling generation failed"
        _save(item)
        return item
    if status != "succeed":
        return item

    video_url, video_id, video_duration = parse_kling_video_result(data)
    if not video_url:
        return item

    if not chain:
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    chain["current_sec"] = max(float(chain.get("current_sec") or 0.0), video_duration)
    if video_id:
        chain["video_id"] = video_id
    target_sec = float(chain.get("target_sec") or 0.0)
    extend_sec = kling_next_extension_seconds(chain)

    if extend_sec <= 0 or chain["current_sec"] >= target_sec - 0.5:
        item.pop("kling_chain", None)
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    kling_video_id = chain.get("video_id")
    if not kling_video_id:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = "Kling remix missing video_id for extension"
        _save(item)
        return item

    item["external_job_id"] = submit_kling_video_extend(
        video_id=kling_video_id,
        prompt=str(chain.get("prompt") or ""),
    )
    chain["phase"] = "extend"
    chain["query_path"] = "/v1/videos/video-extend"
    item["message"] = (
        f"Kling remix extending (~{extend_sec}s) "
        f"({chain['current_sec']:.0f}/{target_sec:.0f}s)…"
    )
    _save(item)
    return item


def _poll_luma(item: dict[str, Any], generation_id: str) -> dict[str, Any]:
    data = fetch_luma_generation(generation_id)
    state = data.get("state")
    if state in {"queued", "dreaming"}:
        return item
    if state == "failed":
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = data.get("failure_reason") or "Luma generation failed"
        _save(item)
        return item
    if state == "completed":
        video_url = (data.get("assets") or {}).get("video")
        if video_url:
            return complete_from_remote_url(
                item,
                video_url,
                content_type="video/mp4",
                ext="mp4",
                output_type="video",
            )
    return item


def _poll_runway(item: dict[str, Any], task_id: str) -> dict[str, Any]:
    data = fetch_runway_task(task_id)
    status = (data.get("status") or "").upper()
    if status in {"PENDING", "RUNNING", "THROTTLED"}:
        return item
    if status in {"FAILED", "CANCELLED"}:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = data.get("failure") or data.get("failureCode") or "Runway task failed"
        _save(item)
        return item
    if status in {"SUCCEEDED", "COMPLETED"}:
        output = data.get("output") or data.get("outputs") or []
        video_url = None
        if isinstance(output, list) and output:
            video_url = output[0]
        elif isinstance(output, str):
            video_url = output
        if video_url:
            return complete_from_remote_url(
                item,
                video_url,
                content_type="video/mp4",
                ext="mp4",
                output_type="video",
            )
    return item