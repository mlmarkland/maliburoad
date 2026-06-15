"""Live generative adapter submit + status polling (PR-11h)."""

from __future__ import annotations

from typing import Any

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
    build_remix_chain,
    fetch_grok_video,
    next_extension_seconds,
    parse_grok_video_result,
    submit_grok_imagine_job,
    submit_grok_video_extension,
)
from app.gen.clients.luma import fetch_luma_generation, submit_luma_job
from app.gen.clients.runway import fetch_runway_task, submit_runway_job
from app.gen.webhooks import complete_from_remote_url


def prepare_live_payload(item: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Attach presigned media URLs adapters can fetch."""
    live = dict(payload)
    output_mode = live.get("output_mode", "static")

    if output_mode == "long_remix":
        live["input_video_url"] = _prepare_input_video_url(item)
        try:
            live["input_image_url"] = resolve_image_url(live)
        except ValueError:
            pass
    elif output_mode == "animated":
        live["input_image_url"] = resolve_image_url(live)

    return live


def _prepare_input_video_url(item: dict[str, Any]) -> str:
    if not item.get("start_tc") or not item.get("end_tc"):
        raise ValueError("Long remix requires start_tc and end_tc for mezzanine extract")

    from app.fan.mezzanine_extract import process_mezzanine_extract_job

    work_item = dict(item)
    work_item["output_mode"] = "short_video"
    result = process_mezzanine_extract_job(work_item)
    output_key = result["outputs"][0]
    return presigned_preview_url(output_key, expires_in=86_400)


def submit_live_job(item: dict[str, Any], adapter_id: str, payload: dict[str, Any]) -> str:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")

    live_payload = prepare_live_payload(item, payload)
    fan_job_id = item["fan_job_id"]

    if adapter_id == "grok_imagine":
        provider_job_id = submit_grok_imagine_job(fan_job_id=fan_job_id, payload=live_payload)
        if live_payload.get("output_mode") == "long_remix":
            item["grok_chain"] = build_remix_chain(live_payload)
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
            item = _poll_grok_imagine(item, external_id)
        elif adapter_id == "kling":
            item = _poll_kling(item, external_id)
        elif adapter_id == "luma":
            item = _poll_luma(item, external_id)
        elif adapter_id == "runway":
            item = _poll_runway(item, external_id)
    except Exception as exc:
        item["message"] = f"Polling {adapter_id}: {exc}"
        _save(item)
    return item


def _poll_grok_imagine(item: dict[str, Any], request_id: str) -> dict[str, Any]:
    data = fetch_grok_video(request_id)
    status = (data.get("status") or "").lower()
    if status == "pending":
        return item
    if status in {"failed", "expired"}:
        err = data.get("error") or {}
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = err.get("message") or f"Grok Imagine generation {status}"
        _save(item)
        return item
    if status != "done":
        return item

    video_url, video_duration = parse_grok_video_result(data)
    if not video_url:
        return item

    chain = item.get("grok_chain")
    if not chain:
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    chain["current_sec"] = max(float(chain.get("current_sec") or 0.0), video_duration)
    chain["last_video_url"] = video_url
    target_sec = float(chain.get("target_sec") or 0.0)
    extend_sec = next_extension_seconds(chain)

    if chain.get("phase") == "edit":
        chain["phase"] = "extend"
        if extend_sec <= 0 or chain["current_sec"] >= target_sec - 0.5:
            item.pop("grok_chain", None)
            return complete_from_remote_url(
                item,
                video_url,
                content_type="video/mp4",
                ext="mp4",
                output_type="video",
            )
        item["external_job_id"] = submit_grok_video_extension(
            video_url=video_url,
            prompt=str(chain.get("prompt") or ""),
            duration=extend_sec,
        )
        item["message"] = (
            f"Grok remix styled — extending {extend_sec}s "
            f"({chain['current_sec']:.0f}/{target_sec:.0f}s)…"
        )
        _save(item)
        return item

    if extend_sec <= 0 or chain["current_sec"] >= target_sec - 0.5:
        item.pop("grok_chain", None)
        return complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )

    item["external_job_id"] = submit_grok_video_extension(
        video_url=video_url,
        prompt=str(chain.get("prompt") or ""),
        duration=extend_sec,
    )
    item["message"] = (
        f"Grok remix extending {extend_sec}s more "
        f"({chain['current_sec']:.0f}/{target_sec:.0f}s)…"
    )
    _save(item)
    return item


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