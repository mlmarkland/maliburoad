"""Adapter webhook callbacks + stub output completion (PR-11h)."""

from __future__ import annotations

import io
from typing import Any

from app.config import settings
from app.fan.catalog import catalog_source_for_job, get_scene
from app.fan.jobs import FanJobStatus, _deserialize, _memory_jobs, _save, presigned_preview_url
from app.fan.worker import _draw_watermark, _fit_aspect, _load_source_bytes, _put_derived_object, render_image_output
from app.gen.adapters import ADAPTER_IDS, _load_capabilities


def _get_job_record(fan_job_id: str) -> dict[str, Any] | None:
    if settings.use_dynamodb:
        from app.fan.jobs import _dynamodb_table

        table = _dynamodb_table()
        response = table.get_item(Key={"fan_job_id": fan_job_id})
        item = response.get("Item")
        return _deserialize(item) if item else None
    return _memory_jobs.get(fan_job_id)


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

            raw = _load_source_bytes(source)
            image = Image.open(io.BytesIO(raw)).convert("RGB")
            image = _fit_aspect(image, aspect)
            image = _draw_watermark(image, caption=caption)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            return buffer.getvalue(), "image/png", "png", "video"

    source = catalog_source_for_job(item)
    if not source:
        raise ValueError("No source asset available for generative job")
    png_bytes = render_image_output(
        template_id=template_id,
        style_id=style_id,
        aspect=aspect,
        source=source,
        user_text=caption,
    )
    output_type = "video" if output_mode in {"animated", "short_video", "long_remix"} else "image"
    return png_bytes, "image/png", "png", output_type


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
    _put_derived_object(output_key, output_bytes, content_type)
    item["outputs"] = [output_key]
    item["output_type"] = output_type
    item["preview_url"] = presigned_preview_url(output_key)
    item["status"] = FanJobStatus.COMPLETE.value
    if not item.get("message"):
        item["message"] = "Fan output ready — watermarked and shareable."
    _save(item)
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

    if item.get("status") == FanJobStatus.COMPLETE.value:
        return {"ok": True, "fan_job_id": fan_job_id, "status": "complete"}

    if body.get("status") == "failed":
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = body.get("message") or f"{adapter_id} generation failed"
        _save(item)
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