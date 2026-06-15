"""Adapter webhook callbacks + stub output completion (PR-11h)."""

from __future__ import annotations

import io
from typing import Any

import httpx

from app.config import settings
from app.fan import jobs as fan_jobs
from app.fan import worker as fan_worker
from app.fan.catalog import catalog_source_for_job, get_scene
from app.gen.adapters import ADAPTER_IDS, _load_capabilities


def _get_job_record(fan_job_id: str) -> dict[str, Any] | None:
    if settings.use_dynamodb:
        table = fan_jobs._dynamodb_table()
        response = table.get_item(Key={"fan_job_id": fan_job_id})
        item = response.get("Item")
        return fan_jobs._deserialize(item) if item else None
    return fan_jobs._memory_jobs.get(fan_job_id)


def build_stub_output(
    item: dict[str, Any],
    adapter_id: str,
) -> tuple[bytes, str, str, str]:
    """Return (body, content_type, file_ext, output_type)."""
    output_mode = item.get("output_mode", "static")
    template_id = item["template_id"]
    style_id = item.get("style_id", "")
    aspect = item.get("aspect", "9:16")
    user_text = item.get("user_text") or ""

    caps = _load_capabilities()
    label = caps.get("adapters", {}).get(adapter_id, {}).get("label", adapter_id)
    caption = user_text or f"{label} · {output_mode.replace('_', ' ')}"

    if output_mode in {"short_video", "long_remix", "animated"}:
        source = catalog_source_for_job(item)
        if not source.get("source_key") and not source.get("preview_url"):
            scene = get_scene(item.get("scene_id", ""))
            if scene:
                source = {
                    "preview_url": scene.get("preview_url"),
                    "source_key": scene.get("thumb_key", ""),
                }
        if source.get("source_key") or source.get("preview_url"):
            from PIL import Image

            raw = fan_worker._load_source_bytes(source)
            image = Image.open(io.BytesIO(raw)).convert("RGB")
            image = fan_worker._fit_aspect(image, aspect)
            image = fan_worker._draw_watermark(image, caption=caption)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            return buffer.getvalue(), "image/png", "png", "video"

    source = catalog_source_for_job(item)
    if not source:
        raise ValueError("No source asset available for generative job")
    png_bytes = fan_worker.render_image_output(
        template_id=template_id,
        style_id=style_id,
        aspect=aspect,
        source=source,
        user_text=caption,
    )
    output_type = "video" if output_mode in {"animated", "short_video", "long_remix"} else "image"
    return png_bytes, "image/png", "png", output_type


def complete_from_remote_url(
    item: dict[str, Any],
    url: str,
    *,
    content_type: str,
    ext: str,
    output_type: str,
) -> dict[str, Any]:
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
        output_bytes = response.content
    return complete_external_job(
        item,
        output_bytes,
        content_type=content_type,
        ext=ext,
        output_type=output_type,
    )


def complete_external_job(
    item: dict[str, Any],
    output_bytes: bytes,
    *,
    content_type: str,
    ext: str,
    output_type: str,
) -> dict[str, Any]:
    job_id = item["fan_job_id"]
    adapter_id = item.get("gen_adapter", "gen")
    output_key = f"fan/{job_id}/{adapter_id}-derived.{ext}"
    fan_worker._put_derived_object(output_key, output_bytes, content_type)
    item["outputs"] = [output_key]
    item["output_type"] = output_type
    item["preview_url"] = fan_worker.presigned_preview_url(output_key)
    item["status"] = fan_jobs.FanJobStatus.COMPLETE.value
    if not item.get("message"):
        item["message"] = "Fan output ready — watermarked and shareable."
    fan_jobs._save(item)
    return item


def handle_webhook(adapter_id: str, body: dict[str, Any]) -> dict[str, Any]:
    if adapter_id not in ADAPTER_IDS:
        raise ValueError(f"Unknown adapter: {adapter_id}")

    fan_job_id = body.get("fan_job_id") or body.get("job_id")
    if not fan_job_id:
        raise ValueError("fan_job_id is required")

    item = _get_job_record(fan_job_id)
    if not item:
        raise ValueError(f"Fan job not found: {fan_job_id}")

    if item.get("status") == fan_jobs.FanJobStatus.COMPLETE.value:
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}

    if adapter_id == "grok_imagine" and body.get("status"):
        return _handle_grok_callback(item, fan_job_id, body)

    if adapter_id == "kling" and (
        body.get("task_status") or (body.get("data") or {}).get("task_status")
    ):
        return _handle_kling_callback(item, fan_job_id, body)

    if adapter_id == "luma" and body.get("state"):
        return _handle_luma_callback(item, fan_job_id, body)

    if adapter_id == "runway" and (body.get("status") or body.get("taskId")):
        return _handle_runway_callback(item, fan_job_id, body)

    if body.get("status") == "failed":
        item["status"] = fan_jobs.FanJobStatus.FAILED.value
        item["message"] = body.get("message") or f"{adapter_id} generation failed"
        fan_jobs._save(item)
        return {"ok": True, "fan_job_id": fan_job_id, "status": "failed"}

    if body.get("output_bytes_base64"):
        import base64

        output_bytes = base64.b64decode(body["output_bytes_base64"])
        content_type = body.get("content_type", "image/png")
        ext = body.get("ext", "png")
        output_type = body.get("output_type", "video")
        complete_external_job(
            item,
            output_bytes,
            content_type=content_type,
            ext=ext,
            output_type=output_type,
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}

    if body.get("stub_complete", True):
        output_bytes, content_type, ext, output_type = build_stub_output(item, adapter_id)
        complete_external_job(
            item,
            output_bytes,
            content_type=content_type,
            ext=ext,
            output_type=output_type,
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}

    raise ValueError("Webhook payload missing output")


def _handle_grok_callback(item: dict[str, Any], fan_job_id: str, body: dict[str, Any]) -> dict[str, Any]:
    from app.gen.clients.grok_imagine import parse_grok_video_result

    status = (body.get("status") or "").lower()
    if status == "pending":
        return {"ok": True, "fan_job_id": fan_job_id, "status": "pending"}
    if status in {"failed", "expired"}:
        err = body.get("error") or {}
        item["status"] = fan_jobs.FanJobStatus.FAILED.value
        item["message"] = err.get("message") or f"Grok Imagine generation {status}"
        fan_jobs._save(item)
        return {"ok": True, "fan_job_id": fan_job_id, "status": "failed"}
    if status == "done":
        video_url, _duration = parse_grok_video_result(body)
        if not video_url:
            raise ValueError("Grok callback missing video.url")
        complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}
    return {"ok": True, "fan_job_id": fan_job_id, "status": status or "pending"}


def _handle_kling_callback(item: dict[str, Any], fan_job_id: str, body: dict[str, Any]) -> dict[str, Any]:
    from app.gen.clients.kling import parse_kling_video_result, task_status as kling_task_status

    data = body.get("data") or body
    status = kling_task_status(data)
    if status in {"submitted", "processing"}:
        return {"ok": True, "fan_job_id": fan_job_id, "status": "pending"}
    if status == "failed":
        item["status"] = fan_jobs.FanJobStatus.FAILED.value
        item["message"] = data.get("task_status_msg") or "Kling generation failed"
        fan_jobs._save(item)
        return {"ok": True, "fan_job_id": fan_job_id, "status": "failed"}
    if status == "succeed":
        video_url, _video_id, _duration = parse_kling_video_result(data)
        if not video_url:
            raise ValueError("Kling callback missing video URL")
        complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}
    return {"ok": True, "fan_job_id": fan_job_id, "status": status or "pending"}


def _handle_luma_callback(item: dict[str, Any], fan_job_id: str, body: dict[str, Any]) -> dict[str, Any]:
    state = body.get("state")
    if state == "failed":
        item["status"] = fan_jobs.FanJobStatus.FAILED.value
        item["message"] = body.get("failure_reason") or "Luma generation failed"
        fan_jobs._save(item)
        return {"ok": True, "fan_job_id": fan_job_id, "status": "failed"}
    if state == "completed":
        video_url = (body.get("assets") or {}).get("video")
        if not video_url:
            raise ValueError("Luma callback missing assets.video")
        complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}
    return {"ok": True, "fan_job_id": fan_job_id, "status": state or "pending"}


def _handle_runway_callback(item: dict[str, Any], fan_job_id: str, body: dict[str, Any]) -> dict[str, Any]:
    status = (body.get("status") or "").upper()
    if status in {"FAILED", "CANCELLED"}:
        item["status"] = fan_jobs.FanJobStatus.FAILED.value
        item["message"] = body.get("failure") or "Runway generation failed"
        fan_jobs._save(item)
        return {"ok": True, "fan_job_id": fan_job_id, "status": "failed"}
    if status in {"SUCCEEDED", "COMPLETED"}:
        output = body.get("output") or body.get("outputs") or []
        video_url = output[0] if isinstance(output, list) and output else output
        if not video_url:
            raise ValueError("Runway callback missing output URL")
        complete_from_remote_url(
            item,
            video_url,
            content_type="video/mp4",
            ext="mp4",
            output_type="video",
        )
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}
    return {"ok": True, "fan_job_id": fan_job_id, "status": status or "pending"}