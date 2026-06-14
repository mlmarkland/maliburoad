import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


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


class PlacementBundleOut(BaseModel):
    bundle_id: str
    status: BundleStatus
    created_at: str
    social_channels: list[str]
    private_channels: list[str]
    placement_results: dict[str, str] = Field(default_factory=dict)
    rejection_reason: str | None = None


_bundles: dict[str, PlacementBundleOut] = {}


def create_bundle(body: PlacementBundleIn) -> PlacementBundleOut:
    bundle_id = str(uuid.uuid4())
    record = PlacementBundleOut(
        bundle_id=bundle_id,
        status=BundleStatus.PENDING_REVIEW,
        created_at=datetime.now(timezone.utc).isoformat(),
        social_channels=body.social_channels,
        private_channels=body.private_channels,
    )
    _bundles[bundle_id] = record
    return record


def get_bundle(bundle_id: str) -> PlacementBundleOut | None:
    return _bundles.get(bundle_id)


def list_bundles(limit: int = 20) -> list[PlacementBundleOut]:
    items = sorted(_bundles.values(), key=lambda bundle: bundle.created_at, reverse=True)
    return items[:limit]


def approve_and_push(bundle_id: str) -> PlacementBundleOut:
    bundle = _bundles.get(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)
    if bundle.status not in (BundleStatus.PENDING_REVIEW, BundleStatus.DRAFT):
        raise ValueError(f"Bundle {bundle_id} not approvable from {bundle.status}")

    bundle.status = BundleStatus.COMMITTED
    results: dict[str, str] = {}
    for ch in bundle.social_channels + bundle.private_channels:
        results[ch] = f"stub:queued:{ch}"
    bundle.placement_results = results
    bundle.status = BundleStatus.PLACED
    return bundle


def reject_bundle(bundle_id: str, reason: str) -> PlacementBundleOut:
    bundle = _bundles.get(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)
    bundle.status = BundleStatus.REJECTED
    bundle.rejection_reason = reason
    return bundle