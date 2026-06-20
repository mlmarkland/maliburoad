import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from app.config import settings


class BundleStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    COMMITTED = "committed"
    REJECTED = "rejected"
    PLACED = "placed"


class PlacementBundleIn(BaseModel):
    creative_job_ids: list[str] = Field(default_factory=list)
    captions: dict[str, str] = Field(default_factory=dict, description="channel_id → caption")
    social_channels: list[str] = Field(default_factory=list)
    private_channels: list[str] = Field(default_factory=list)
    schedule_at: str | None = None


class PlacementBundleUpdate(BaseModel):
    creative_job_ids: list[str] | None = None
    captions: dict[str, str] | None = None
    social_channels: list[str] | None = None
    private_channels: list[str] | None = None
    schedule_at: str | None = None


class PlacementBundleOut(BaseModel):
    bundle_id: str
    status: BundleStatus
    created_at: str
    updated_at: str
    creative_job_ids: list[str] = Field(default_factory=list)
    captions: dict[str, str] = Field(default_factory=dict)
    social_channels: list[str] = Field(default_factory=list)
    private_channels: list[str] = Field(default_factory=list)
    schedule_at: str | None = None
    placement_results: dict[str, str] = Field(default_factory=dict)
    rejection_reason: str | None = None
    placed_at: str | None = None


_memory_bundles: dict[str, PlacementBundleOut] = {}


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.placement_bundles_table)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_bundle(bundle: PlacementBundleOut) -> dict:
    item = {
        "bundle_id": bundle.bundle_id,
        "status": bundle.status.value,
        "created_at": bundle.created_at,
        "updated_at": bundle.updated_at,
        "creative_job_ids": bundle.creative_job_ids,
        "captions": bundle.captions or {},
        "social_channels": bundle.social_channels,
        "private_channels": bundle.private_channels,
        "placement_results": bundle.placement_results or {},
    }
    if bundle.schedule_at:
        item["schedule_at"] = bundle.schedule_at
    if bundle.rejection_reason:
        item["rejection_reason"] = bundle.rejection_reason
    if bundle.placed_at:
        item["placed_at"] = bundle.placed_at
    return item


def _deserialize_bundle(item: dict) -> PlacementBundleOut:
    return PlacementBundleOut(
        bundle_id=item["bundle_id"],
        status=BundleStatus(item["status"]),
        created_at=item["created_at"],
        updated_at=item.get("updated_at", item["created_at"]),
        creative_job_ids=item.get("creative_job_ids", []),
        captions=item.get("captions", {}),
        social_channels=item.get("social_channels", []),
        private_channels=item.get("private_channels", []),
        schedule_at=item.get("schedule_at"),
        placement_results=item.get("placement_results", {}),
        rejection_reason=item.get("rejection_reason"),
        placed_at=item.get("placed_at"),
    )


def _save_bundle(bundle: PlacementBundleOut) -> None:
    bundle.updated_at = _now()
    if settings.use_dynamodb:
        table = _dynamodb_table()
        table.put_item(Item=_serialize_bundle(bundle))
    else:
        _memory_bundles[bundle.bundle_id] = bundle


def create_bundle(body: PlacementBundleIn) -> PlacementBundleOut:
    now = _now()
    bundle_id = str(uuid.uuid4())
    record = PlacementBundleOut(
        bundle_id=bundle_id,
        status=BundleStatus.PENDING_REVIEW,
        created_at=now,
        updated_at=now,
        creative_job_ids=body.creative_job_ids,
        captions=body.captions,
        social_channels=body.social_channels,
        private_channels=body.private_channels,
        schedule_at=body.schedule_at,
    )
    _save_bundle(record)
    return record


def get_bundle(bundle_id: str) -> PlacementBundleOut | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.get_item(Key={"bundle_id": bundle_id})
        item = response.get("Item")
        if not item:
            return None
        return _deserialize_bundle(item)
    return _memory_bundles.get(bundle_id)


def list_bundles(limit: int = 20, status: BundleStatus | None = None) -> list[PlacementBundleOut]:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        if status:
            from boto3.dynamodb.conditions import Attr

            response = table.scan(
                FilterExpression=Attr("status").eq(status.value),
                Limit=limit,
            )
        else:
            response = table.scan(Limit=limit)
        items = [_deserialize_bundle(item) for item in response.get("Items", [])]
        items.sort(key=lambda bundle: bundle.created_at, reverse=True)
        return items[:limit]

    items = list(_memory_bundles.values())
    if status:
        items = [bundle for bundle in items if bundle.status == status]
    items.sort(key=lambda bundle: bundle.created_at, reverse=True)
    return items[:limit]


def update_bundle(bundle_id: str, body: PlacementBundleUpdate) -> PlacementBundleOut:
    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)
    if bundle.status not in (BundleStatus.PENDING_REVIEW, BundleStatus.DRAFT):
        raise ValueError(f"Bundle {bundle_id} not editable from {bundle.status}")

    if body.creative_job_ids is not None:
        bundle.creative_job_ids = body.creative_job_ids
    if body.captions is not None:
        bundle.captions = body.captions
    if body.social_channels is not None:
        bundle.social_channels = body.social_channels
    if body.private_channels is not None:
        bundle.private_channels = body.private_channels
    if body.schedule_at is not None:
        bundle.schedule_at = body.schedule_at

    _save_bundle(bundle)
    return bundle


def _can_approve(bundle: PlacementBundleOut) -> bool:
    if bundle.status in (BundleStatus.PENDING_REVIEW, BundleStatus.DRAFT):
        return True
    if bundle.status != BundleStatus.COMMITTED:
        return False
    from app.place.live_common import placement_succeeded

    results = bundle.placement_results or {}
    if not results:
        return True
    channels = bundle.social_channels + bundle.private_channels
    return not all(placement_succeeded(results.get(channel_id, "")) for channel_id in channels)


def approve_and_push(bundle_id: str) -> PlacementBundleOut:
    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)
    if not _can_approve(bundle):
        raise ValueError(f"Bundle {bundle_id} not approvable from {bundle.status}")
    if not bundle.social_channels and not bundle.private_channels:
        raise ValueError("Bundle has no channels selected")

    from app.place.adapters import place_bundle_channels
    from app.place.live_common import placement_succeeded

    bundle.status = BundleStatus.COMMITTED
    bundle.placement_results = place_bundle_channels(bundle)

    channels = bundle.social_channels + bundle.private_channels
    channel_results = [bundle.placement_results.get(channel_id, "") for channel_id in channels]
    if channel_results and not all(":error:" in result for result in channel_results):
        bundle.status = BundleStatus.PLACED
        bundle.placed_at = bundle.placed_at or _now()
    _save_bundle(bundle)

    from app.events import log_event

    email_result = (bundle.placement_results or {}).get("email", "")
    if email_result.startswith("ses:sent:"):
        log_event(
            {
                "event_type": "placement_ses_live",
                "segment": "hitl_placement",
                "utm_medium": "ses",
                "bundle_id": bundle.bundle_id,
                "placement_result": email_result,
            }
        )
    elif email_result.startswith("ses:dry-run:"):
        log_event(
            {
                "event_type": "placement_ses_dry_run",
                "segment": "hitl_placement",
                "utm_medium": "ses",
                "bundle_id": bundle.bundle_id,
            }
        )
    return bundle


def reject_bundle(bundle_id: str, reason: str) -> PlacementBundleOut:
    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)
    if bundle.status in (BundleStatus.PLACED, BundleStatus.COMMITTED):
        raise ValueError(f"Bundle {bundle_id} cannot be rejected from {bundle.status}")

    bundle.status = BundleStatus.REJECTED
    bundle.rejection_reason = reason
    _save_bundle(bundle)
    return bundle