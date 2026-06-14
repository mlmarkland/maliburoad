import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.config import settings
from app.fan.catalog import catalog_source_for_job, get_scene, get_template, resolve_source
from app.fan.catalog_api import (
    decoder_unlocked,
    resolve_custom_job,
    resolve_preset_job,
)
from app.fan.rate_limit import check_rate_limit
from app.fan.worker import presigned_preview_url, process_fan_job, validate_user_text

_memory_jobs: dict[str, dict] = {}


class FanJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    QUEUED_EXTERNAL = "queued_external"
    COMPLETE = "complete"
    FAILED = "failed"


class FanJobIn(BaseModel):
    preset_id: str | None = None
    workflow: Literal["custom"] | None = None
    source_type: Literal["still", "onesheet", "scene", "trailer", "film"] | None = None
    asset_id: str | None = None
    template_id: str | None = None
    style_id: str | None = None
    source_id: str | None = None
    scene_id: str | None = None
    aspect: str = "1:1"
    user_text: str | None = None
    output_mode: Literal["static", "animated", "short_video", "long_remix"] | None = "static"
    audio_mode: Literal["retain_if_supported", "generate"] | None = "retain_if_supported"
    gen_adapter: str | None = None
    start_tc: str | None = None
    end_tc: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None

    @model_validator(mode="after")
    def validate_slice_pair(self):
        if (self.start_tc is None) ^ (self.end_tc is None):
            raise ValueError("start_tc and end_tc must be provided together")
        return self

    @model_validator(mode="after")
    def validate_job_mode(self):
        if self.preset_id:
            if self.workflow == "custom":
                raise ValueError("preset_id and custom workflow are mutually exclusive")
            return self
        if self.workflow == "custom":
            if not self.source_type or not self.asset_id or not self.template_id or not self.style_id:
                raise ValueError("custom workflow requires source_type, asset_id, template_id, style_id")
            return self
        if self.template_id and self.style_id:
            return self
        raise ValueError("Provide exactly one of: preset_id, workflow=custom, or template_id+style_id")


class FanJobOut(BaseModel):
    fan_job_id: str
    template_id: str
    style_id: str
    status: FanJobStatus
    created_at: str
    preview_url: str | None = None
    share_id: str | None = None
    share_url: str | None = None
    output_type: str | None = None
    outputs: list[str] = Field(default_factory=list)
    message: str | None = None
    preset_id: str | None = None
    workflow: str | None = None
    output_mode: str | None = None
    audio_mode: str | None = None
    start_tc: str | None = None
    end_tc: str | None = None
    duration_sec: float | None = None
    gen_adapter: str | None = None
    external_job_id: str | None = None


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.fan_jobs_table)


def _share_url(share_id: str) -> str:
    base = settings.api_public_url or settings.canonical_url
    return f"{base.rstrip('/')}/fan/share/{share_id}"


def _short_url(share_id: str) -> str:
    base = settings.api_public_url or settings.canonical_url
    return f"{base.rstrip('/')}/s/{share_id}"


def _validate_template_fields(template_id: str, style_id: str, aspect: str, user_text: str | None) -> None:
    template = get_template(template_id)
    if not template:
        raise ValueError(f"Unknown template: {template_id}")
    styles = {style["id"] for style in template.get("styles", [])}
    if style_id not in styles:
        raise ValueError(f"Invalid style_id for template {template_id}")
    aspects = set(template.get("aspects", []))
    if aspects and aspect not in aspects:
        raise ValueError(f"Invalid aspect. Allowed: {', '.join(sorted(aspects))}")
    user_text_cfg = template.get("userText")
    if user_text_cfg and user_text_cfg.get("required") and not user_text:
        raise ValueError("user_text is required for this template")
    if user_text_cfg and user_text:
        max_len = int(user_text_cfg.get("maxLength", 200))
        if len(user_text) > max_len:
            raise ValueError(f"user_text exceeds {max_len} characters")


def _validate_request(
    body: FanJobIn,
    *,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> dict:
    unlocked = decoder_unlocked(cookie_header=cookie_header, decoder_header=decoder_header)
    user_text = validate_user_text(body.user_text)

    if body.preset_id:
        fields = resolve_preset_job(
            body.preset_id,
            user_text=user_text,
            output_mode=body.output_mode,
            audio_mode=body.audio_mode,
            gen_adapter=body.gen_adapter,
            start_tc=body.start_tc,
            end_tc=body.end_tc,
            decoder_unlocked=unlocked,
        )
        _validate_template_fields(fields["template_id"], fields["style_id"], fields["aspect"], user_text)
        fields["user_text"] = user_text
        return fields

    if body.workflow == "custom":
        fields = resolve_custom_job(
            source_type=body.source_type or "still",
            asset_id=body.asset_id or "",
            template_id=body.template_id or "",
            style_id=body.style_id or "",
            aspect=body.aspect,
            user_text=user_text,
            output_mode=body.output_mode,
            audio_mode=body.audio_mode,
            gen_adapter=body.gen_adapter,
            start_tc=body.start_tc,
            end_tc=body.end_tc,
            decoder_unlocked=unlocked,
        )
        _validate_template_fields(fields["template_id"], fields["style_id"], fields["aspect"], user_text)
        fields["user_text"] = user_text
        return fields

    template_id = body.template_id or ""
    style_id = body.style_id or ""
    _validate_template_fields(template_id, style_id, body.aspect, user_text)

    if get_template(template_id).get("requiresScene"):
        if not body.scene_id:
            raise ValueError("scene_id is required for this template")
        if not get_scene(body.scene_id):
            raise ValueError(f"Unknown scene_id: {body.scene_id}")
    elif get_template(template_id).get("sources"):
        if not resolve_source(template_id, body.source_id):
            raise ValueError("Invalid source_id for template")

    return {
        "template_id": template_id,
        "style_id": style_id,
        "source_id": body.source_id,
        "scene_id": body.scene_id,
        "aspect": body.aspect,
        "user_text": user_text,
        "output_mode": body.output_mode or "static",
        "audio_mode": body.audio_mode or "retain_if_supported",
        "gen_adapter": body.gen_adapter,
        "utm_source": body.utm_source,
        "utm_medium": body.utm_medium,
        "utm_campaign": body.utm_campaign,
    }


def _dynamo_value(value):
    if isinstance(value, float):
        return Decimal(str(value))
    return value


def _serialize(item: dict) -> dict:
    return {
        "fan_job_id": item["fan_job_id"],
        "template_id": item["template_id"],
        "style_id": item["style_id"],
        "status": item["status"],
        "created_at": item["created_at"],
        "source_id": item.get("source_id"),
        "scene_id": item.get("scene_id"),
        "aspect": item.get("aspect"),
        "user_text": item.get("user_text"),
        "client_ip": item.get("client_ip"),
        "outputs": item.get("outputs", []),
        "output_type": item.get("output_type"),
        "preview_url": item.get("preview_url"),
        "share_id": item.get("share_id"),
        "share_url": item.get("share_url"),
        "message": item.get("message"),
        "preset_id": item.get("preset_id"),
        "workflow": item.get("workflow"),
        "source_type": item.get("source_type"),
        "catalog_asset_id": item.get("catalog_asset_id"),
        "source_key": item.get("source_key"),
        "output_mode": item.get("output_mode"),
        "audio_mode": item.get("audio_mode"),
        "gen_adapter": item.get("gen_adapter"),
        "start_tc": item.get("start_tc"),
        "end_tc": item.get("end_tc"),
        "duration_sec": _dynamo_value(item.get("duration_sec")),
        "utm_source": item.get("utm_source"),
        "utm_medium": item.get("utm_medium"),
        "utm_campaign": item.get("utm_campaign"),
        "external_job_id": item.get("external_job_id"),
        "grok_chain": item.get("grok_chain"),
        "kling_chain": item.get("kling_chain"),
    }


def _deserialize(item: dict) -> dict:
    out = dict(item)
    duration = out.get("duration_sec")
    if isinstance(duration, Decimal):
        out["duration_sec"] = float(duration)
    return out


def _save(item: dict) -> None:
    payload = _serialize(item)
    if settings.use_dynamodb:
        table = _dynamodb_table()
        table.put_item(Item=payload)
    else:
        _memory_jobs[item["fan_job_id"]] = payload


def _to_out(item: dict) -> FanJobOut:
    return FanJobOut(
        fan_job_id=item["fan_job_id"],
        template_id=item["template_id"],
        style_id=item["style_id"],
        status=FanJobStatus(item["status"]),
        created_at=item["created_at"],
        preview_url=item.get("preview_url"),
        share_id=item.get("share_id"),
        share_url=item.get("share_url"),
        output_type=item.get("output_type"),
        outputs=item.get("outputs", []),
        message=item.get("message"),
        preset_id=item.get("preset_id"),
        workflow=item.get("workflow"),
        output_mode=item.get("output_mode"),
        audio_mode=item.get("audio_mode"),
        start_tc=item.get("start_tc"),
        end_tc=item.get("end_tc"),
        duration_sec=item.get("duration_sec"),
        gen_adapter=item.get("gen_adapter"),
        external_job_id=item.get("external_job_id"),
    )


def _maybe_process(item: dict) -> dict:
    if item["status"] not in {
        FanJobStatus.QUEUED.value,
        FanJobStatus.RUNNING.value,
        FanJobStatus.QUEUED_EXTERNAL.value,
    }:
        return item

    if item["status"] == FanJobStatus.QUEUED_EXTERNAL.value:
        from app.gen.live_dispatch import maybe_poll_external_job

        return maybe_poll_external_job(item)

    from app.fan.mezzanine_extract import needs_mezzanine_extract, process_mezzanine_extract_job
    from app.gen.router import dispatch_external_job, needs_external_gen

    if needs_mezzanine_extract(item):
        item["status"] = FanJobStatus.RUNNING.value
        _save(item)
        try:
            item = process_mezzanine_extract_job(item)
            output_key = item["outputs"][0]
            item["preview_url"] = presigned_preview_url(output_key)
            item["status"] = FanJobStatus.COMPLETE.value
        except Exception as exc:
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
        _save(item)
        return item

    output_mode = item.get("output_mode", "static")
    if needs_external_gen(output_mode):
        item["status"] = FanJobStatus.RUNNING.value
        _save(item)
        try:
            item = dispatch_external_job(item)
            if item["status"] not in {
                FanJobStatus.COMPLETE.value,
                FanJobStatus.FAILED.value,
                FanJobStatus.QUEUED_EXTERNAL.value,
            }:
                item["status"] = FanJobStatus.QUEUED_EXTERNAL.value
        except Exception as exc:
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
        _save(item)
        return item

    item["status"] = FanJobStatus.RUNNING.value
    _save(item)

    try:
        item = process_fan_job(item)
        output_key = item["outputs"][0]
        item["preview_url"] = presigned_preview_url(output_key)
        item["status"] = FanJobStatus.COMPLETE.value
    except Exception as exc:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = str(exc)

    _save(item)
    return item


def enqueue_fan_job(
    body: FanJobIn,
    *,
    client_ip: str | None = None,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> FanJobOut:
    check_rate_limit(client_ip or "")
    fields = _validate_request(body, cookie_header=cookie_header, decoder_header=decoder_header)

    fan_job_id = str(uuid.uuid4())
    share_id = uuid.uuid4().hex[:12]
    item = {
        "fan_job_id": fan_job_id,
        "share_id": share_id,
        "share_url": _short_url(share_id),
        "status": FanJobStatus.QUEUED.value,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "client_ip": client_ip or "",
        **fields,
        "outputs": [],
        "utm_source": body.utm_source,
        "utm_medium": body.utm_medium,
        "utm_campaign": body.utm_campaign,
    }
    _save(item)
    # Return immediately — studio polls GET /fan/jobs/{id} which runs _maybe_process.
    # Avoids API Gateway timeouts on slow S3 + image/gen work during POST.
    return _to_out(item)


def get_fan_job(fan_job_id: str, *, process: bool = True) -> FanJobOut | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.get_item(Key={"fan_job_id": fan_job_id})
        item = response.get("Item")
    else:
        item = _memory_jobs.get(fan_job_id)

    if not item:
        return None

    item = _deserialize(item)
    if process:
        item = _maybe_process(item)
    return _to_out(item)


def get_fan_job_record(share_id: str) -> dict | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.scan(
            FilterExpression="share_id = :sid",
            ExpressionAttributeValues={":sid": share_id},
        )
        items = response.get("Items", [])
        if not items:
            response = table.get_item(Key={"fan_job_id": share_id})
            item = response.get("Item")
            return dict(item) if item else None
        return dict(items[0])

    for item in _memory_jobs.values():
        if item.get("share_id") == share_id or item.get("fan_job_id") == share_id:
            return dict(item)
    return None