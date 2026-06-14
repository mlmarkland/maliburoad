import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from app.config import settings
from app.fan.catalog import get_scene, get_template, resolve_source
from app.fan.rate_limit import check_rate_limit
from app.fan.worker import presigned_preview_url, process_fan_job, validate_user_text

_memory_jobs: dict[str, dict] = {}


class FanJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"


class FanJobIn(BaseModel):
    template_id: str = Field(..., min_length=1)
    style_id: str = Field(..., min_length=1)
    source_id: str | None = None
    scene_id: str | None = None
    aspect: str = "1:1"
    user_text: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None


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


def _validate_request(body: FanJobIn) -> dict:
    template = get_template(body.template_id)
    if not template:
        raise ValueError(f"Unknown template: {body.template_id}")

    styles = {style["id"] for style in template.get("styles", [])}
    if body.style_id not in styles:
        raise ValueError(f"Invalid style_id for template {body.template_id}")

    aspects = set(template.get("aspects", []))
    if aspects and body.aspect not in aspects:
        raise ValueError(f"Invalid aspect. Allowed: {', '.join(sorted(aspects))}")

    user_text_cfg = template.get("userText")
    user_text = validate_user_text(body.user_text)
    if user_text_cfg and user_text_cfg.get("required") and not user_text:
        raise ValueError("user_text is required for this template")
    if user_text_cfg and user_text:
        max_len = int(user_text_cfg.get("maxLength", 200))
        if len(user_text) > max_len:
            raise ValueError(f"user_text exceeds {max_len} characters")

    if template.get("requiresScene"):
        if not body.scene_id:
            raise ValueError("scene_id is required for this template")
        if not get_scene(body.scene_id):
            raise ValueError(f"Unknown scene_id: {body.scene_id}")
    elif template.get("sources"):
        if not resolve_source(body.template_id, body.source_id):
            raise ValueError("Invalid source_id for template")

    return {
        "template_id": body.template_id,
        "style_id": body.style_id,
        "source_id": body.source_id,
        "scene_id": body.scene_id,
        "aspect": body.aspect,
        "user_text": user_text,
        "utm_source": body.utm_source,
        "utm_medium": body.utm_medium,
        "utm_campaign": body.utm_campaign,
    }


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
        "utm_source": item.get("utm_source"),
        "utm_medium": item.get("utm_medium"),
        "utm_campaign": item.get("utm_campaign"),
    }


def _deserialize(item: dict) -> dict:
    return dict(item)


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
    )


def _maybe_process(item: dict) -> dict:
    if item["status"] not in {FanJobStatus.QUEUED.value, FanJobStatus.RUNNING.value}:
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


def enqueue_fan_job(body: FanJobIn, *, client_ip: str | None = None) -> FanJobOut:
    check_rate_limit(client_ip or "")
    fields = _validate_request(body)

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
    }
    _save(item)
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