import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.config import settings


class BundleStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    COMMITTED = "committed"
    REJECTED = "rejected"
    PLACED = "placed"


class BundleAsset(BaseModel):
    asset_id: str
    kind: Literal["image", "video"]
    s3_bucket: str
    s3_key: str
    mime: str
    aspect: str | None = None
    duration_sec: float | None = None
    has_audio: bool | None = None
    preview_url: str | None = None
    share_url: str | None = None
    poster_url: str | None = None


class SourceRef(BaseModel):
    fan_job_id: str | None = None
    creative_job_id: str | None = None
    swarm_hook_id: str | None = None
    agent_mission_id: str | None = None


class Attribution(BaseModel):
    display_enabled: bool = True
    display: str = "via a fan"
    label: str = "Fan Generated"
    fan_handle: str | None = None
    fan_handle_source: str | None = None


class XChannelPayload(BaseModel):
    text: str = ""
    media_asset_id: str | None = None


class TelegramChannelPayload(BaseModel):
    text: str = ""
    media_asset_id: str | None = None
    parse_mode: str | None = None


class EmailChannelPayload(BaseModel):
    subject: str = ""
    body_text: str = ""
    body_html: str = ""
    format: Literal["enriched", "basic"] = "enriched"


class ChannelPayloads(BaseModel):
    x: XChannelPayload | None = None
    telegram: TelegramChannelPayload | None = None
    email: EmailChannelPayload | None = None


class PlacementBundleIn(BaseModel):
    creative_job_ids: list[str] = Field(default_factory=list)
    captions: dict[str, str] = Field(default_factory=dict, description="channel_id → caption")
    social_channels: list[str] = Field(default_factory=list)
    private_channels: list[str] = Field(default_factory=list)
    schedule_at: str | None = None
    provenance: Literal["team", "fan_curated", "swarm", "agent_draft"] | None = None
    actor_cohort: str | None = None
    source_ref: SourceRef | None = None
    assets: list[BundleAsset] = Field(default_factory=list)
    attribution: Attribution | None = None
    channel_payloads: ChannelPayloads | None = None


class PlacementBundleUpdate(BaseModel):
    creative_job_ids: list[str] | None = None
    captions: dict[str, str] | None = None
    social_channels: list[str] | None = None
    private_channels: list[str] | None = None
    schedule_at: str | None = None
    assets: list[BundleAsset] | None = None
    attribution: Attribution | None = None
    channel_payloads: ChannelPayloads | None = None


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
    provenance: Literal["team", "fan_curated", "swarm", "agent_draft"] | None = None
    actor_cohort: str | None = None
    source_ref: SourceRef | None = None
    assets: list[BundleAsset] = Field(default_factory=list)
    attribution: Attribution | None = None
    channel_payloads: ChannelPayloads | None = None


_memory_bundles: dict[str, PlacementBundleOut] = {}


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.placement_bundles_table)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def captions_from_channel_payloads(payloads: ChannelPayloads | None) -> dict[str, str]:
    captions: dict[str, str] = {}
    if not payloads:
        return captions
    if payloads.x and payloads.x.text:
        captions["x"] = payloads.x.text
    if payloads.telegram and payloads.telegram.text:
        captions["telegram"] = payloads.telegram.text
    if payloads.email and payloads.email.body_text:
        captions["email"] = payloads.email.body_text
    return captions


def merge_captions_into_payloads(
    captions: dict[str, str],
    payloads: ChannelPayloads | None = None,
) -> ChannelPayloads:
    existing = payloads or ChannelPayloads()
    if "x" in captions:
        existing.x = XChannelPayload(
            text=captions["x"],
            media_asset_id=existing.x.media_asset_id if existing.x else None,
        )
    if "telegram" in captions:
        existing.telegram = TelegramChannelPayload(
            text=captions["telegram"],
            media_asset_id=existing.telegram.media_asset_id if existing.telegram else None,
            parse_mode=existing.telegram.parse_mode if existing.telegram else None,
        )
    if "email" in captions:
        existing.email = EmailChannelPayload(
            subject=existing.email.subject if existing.email else "",
            body_text=captions["email"],
            body_html=existing.email.body_html if existing.email else "",
            format=existing.email.format if existing.email else "enriched",
        )
    return existing


def dual_write_bundle_text_fields(bundle: PlacementBundleOut) -> None:
    if bundle.channel_payloads:
        merged = dict(bundle.captions or {})
        merged.update(captions_from_channel_payloads(bundle.channel_payloads))
        bundle.captions = merged
    elif bundle.captions:
        bundle.channel_payloads = merge_captions_into_payloads(bundle.captions, bundle.channel_payloads)


def _dynamo_value(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _dynamo_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_dynamo_value(item) for item in value]
    return value


def _float_value(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def _serialize_bundle(bundle: PlacementBundleOut) -> dict:
    dual_write_bundle_text_fields(bundle)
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
    if bundle.provenance:
        item["provenance"] = bundle.provenance
    if bundle.actor_cohort:
        item["actor_cohort"] = bundle.actor_cohort
    if bundle.source_ref:
        item["source_ref"] = bundle.source_ref.model_dump(exclude_none=True)
    if bundle.assets:
        item["assets"] = [_dynamo_value(asset.model_dump(exclude_none=True)) for asset in bundle.assets]
    if bundle.attribution:
        item["attribution"] = bundle.attribution.model_dump(exclude_none=True)
    if bundle.channel_payloads:
        item["channel_payloads"] = _dynamo_value(bundle.channel_payloads.model_dump(exclude_none=True))
    return item


def _deserialize_bundle(item: dict) -> PlacementBundleOut:
    assets_raw = item.get("assets", [])
    assets = []
    for raw in assets_raw:
        payload = dict(raw)
        if "duration_sec" in payload:
            payload["duration_sec"] = _float_value(payload["duration_sec"])
        assets.append(BundleAsset(**payload))

    source_ref = SourceRef(**item["source_ref"]) if item.get("source_ref") else None
    attribution = Attribution(**item["attribution"]) if item.get("attribution") else None
    channel_payloads = ChannelPayloads(**item["channel_payloads"]) if item.get("channel_payloads") else None

    bundle = PlacementBundleOut(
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
        provenance=item.get("provenance"),
        actor_cohort=item.get("actor_cohort"),
        source_ref=source_ref,
        assets=assets,
        attribution=attribution,
        channel_payloads=channel_payloads,
    )
    dual_write_bundle_text_fields(bundle)
    return bundle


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
    channel_payloads = body.channel_payloads
    captions = dict(body.captions or {})
    if channel_payloads:
        captions.update(captions_from_channel_payloads(channel_payloads))
    elif captions:
        channel_payloads = merge_captions_into_payloads(captions, channel_payloads)

    record = PlacementBundleOut(
        bundle_id=bundle_id,
        status=BundleStatus.PENDING_REVIEW,
        created_at=now,
        updated_at=now,
        creative_job_ids=body.creative_job_ids,
        captions=captions,
        social_channels=body.social_channels,
        private_channels=body.private_channels,
        schedule_at=body.schedule_at,
        provenance=body.provenance,
        actor_cohort=body.actor_cohort,
        source_ref=body.source_ref,
        assets=body.assets,
        attribution=body.attribution,
        channel_payloads=channel_payloads,
    )
    _save_bundle(record)
    return record


def _refresh_asset_urls(bundle: PlacementBundleOut) -> None:
    from app.ops.fan_gallery import _fresh_media_url, _poster_key_for_video

    for asset in bundle.assets:
        if not asset.s3_key:
            continue
        fresh = _fresh_media_url(asset.s3_key)
        if fresh:
            asset.preview_url = fresh
        if asset.kind == "video":
            poster_key = _poster_key_for_video(asset.s3_key)
            if poster_key:
                asset.poster_url = _fresh_media_url(poster_key)


def get_bundle(bundle_id: str) -> PlacementBundleOut | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.get_item(Key={"bundle_id": bundle_id})
        item = response.get("Item")
        if not item:
            return None
        bundle = _deserialize_bundle(item)
    else:
        bundle = _memory_bundles.get(bundle_id)
    if bundle and bundle.assets:
        _refresh_asset_urls(bundle)
    return bundle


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
    if body.social_channels is not None:
        bundle.social_channels = body.social_channels
    if body.private_channels is not None:
        bundle.private_channels = body.private_channels
    if body.schedule_at is not None:
        bundle.schedule_at = body.schedule_at
    if body.assets is not None:
        bundle.assets = body.assets
    if body.attribution is not None:
        bundle.attribution = body.attribution
    if body.channel_payloads is not None:
        bundle.channel_payloads = body.channel_payloads
    if body.captions is not None:
        bundle.captions = body.captions

    dual_write_bundle_text_fields(bundle)
    _save_bundle(bundle)
    return bundle


def _can_approve(bundle: PlacementBundleOut) -> bool:
    if bundle.status in (BundleStatus.PENDING_REVIEW, BundleStatus.DRAFT):
        return True

    results = bundle.placement_results or {}
    channels = bundle.social_channels + bundle.private_channels

    if bundle.status == BundleStatus.PLACED:
        return any(":error:" in results.get(channel_id, "") for channel_id in channels)

    if bundle.status != BundleStatus.COMMITTED:
        return False

    from app.place.live_common import placement_succeeded

    if not results:
        return True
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