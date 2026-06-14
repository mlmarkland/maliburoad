import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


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


_jobs: dict[str, CreativeJobOut] = {}


def enqueue_job(body: CreativeJobIn) -> CreativeJobOut:
    job_id = str(uuid.uuid4())
    record = CreativeJobOut(
        job_id=job_id,
        transform_type=body.transform_type,
        status=JobStatus.QUEUED,
        created_at=datetime.now(timezone.utc).isoformat(),
        message="Stub: Bedrock/Step Functions worker not wired yet",
    )
    _jobs[job_id] = record
    return record


def get_job(job_id: str) -> CreativeJobOut | None:
    return _jobs.get(job_id)


def list_jobs(limit: int = 20) -> list[CreativeJobOut]:
    items = sorted(_jobs.values(), key=lambda j: j.created_at, reverse=True)
    return items[:limit]