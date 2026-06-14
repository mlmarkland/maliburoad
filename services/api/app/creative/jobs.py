import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from app.config import settings
from app.creative.upload import source_object_exists, validate_asset_key


class TransformType(str, Enum):
    IMAGE_VARIANT = "image_variant"
    VIDEO_CLIP = "video_clip"
    CAPTION_PACK = "caption_pack"
    OG_DYNAMIC = "og_dynamic"
    HUB_HERO = "hub_hero"
    MEME_TEMPLATE = "meme_template"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"


class CreativeJobIn(BaseModel):
    transform_type: TransformType
    source_asset_key: str = Field(..., description="S3 key in maliburoad-creatives-source")
    segment_id: str | None = None
    params: dict = Field(default_factory=dict)


class CreativeJobOut(BaseModel):
    job_id: str
    transform_type: TransformType
    status: JobStatus
    created_at: str
    outputs: list[str] = Field(default_factory=list)
    message: str | None = None


_memory_jobs: dict[str, CreativeJobOut] = {}


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.creative_jobs_table)


def _serialize_job(record: CreativeJobOut, body: CreativeJobIn) -> dict:
    item = {
        "job_id": record.job_id,
        "transform_type": record.transform_type.value,
        "status": record.status.value,
        "created_at": record.created_at,
        "source_asset_key": body.source_asset_key,
        "outputs": record.outputs,
    }
    if record.message:
        item["message"] = record.message
    if body.segment_id:
        item["segment_id"] = body.segment_id
    if body.params:
        item["params"] = body.params
    return item


def _deserialize_job(item: dict) -> CreativeJobOut:
    return CreativeJobOut(
        job_id=item["job_id"],
        transform_type=TransformType(item["transform_type"]),
        status=JobStatus(item["status"]),
        created_at=item["created_at"],
        outputs=item.get("outputs", []),
        message=item.get("message"),
    )


def _validate_source_asset(key: str) -> None:
    validate_asset_key(key)
    if not settings.validate_source_assets:
        return
    if not source_object_exists(key):
        raise ValueError(f"source_asset_key not found: {key}")


def _save_job(record: CreativeJobOut, body: CreativeJobIn) -> None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        table.put_item(Item=_serialize_job(record, body))
    else:
        _memory_jobs[record.job_id] = record


def enqueue_job(body: CreativeJobIn) -> CreativeJobOut:
    _validate_source_asset(body.source_asset_key)

    job_id = str(uuid.uuid4())
    record = CreativeJobOut(
        job_id=job_id,
        transform_type=body.transform_type,
        status=JobStatus.QUEUED,
        created_at=datetime.now(timezone.utc).isoformat(),
        message="Stub: Bedrock/Step Functions worker not wired yet",
    )
    _save_job(record, body)
    return record


def get_job(job_id: str) -> CreativeJobOut | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.get_item(Key={"job_id": job_id})
        item = response.get("Item")
        if not item:
            return None
        return _deserialize_job(item)

    return _memory_jobs.get(job_id)


def list_jobs(limit: int = 20) -> list[CreativeJobOut]:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.scan(Limit=limit)
        items = [_deserialize_job(item) for item in response.get("Items", [])]
        items.sort(key=lambda job: job.created_at, reverse=True)
        return items[:limit]

    items = sorted(_memory_jobs.values(), key=lambda job: job.created_at, reverse=True)
    return items[:limit]