"""Bundle asset resolution and presigned download for placement adapters."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from app.config import settings
from app.fan.worker import _guess_content_type, presigned_preview_url

if TYPE_CHECKING:
    from app.place.hitl import BundleAsset, PlacementBundleOut


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def s3_object_exists(bucket: str, key: str) -> bool:
    from botocore.exceptions import ClientError

    key = (key or "").lstrip("/")
    if not bucket or not key or ".." in key:
        return False
    try:
        _s3_client().head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"404", "NoSuchKey", "NotFound"}:
            return False
        raise


def resolve_primary_asset(bundle: PlacementBundleOut) -> BundleAsset | None:
    assets = bundle.assets or []
    return assets[0] if assets else None


def resolve_bundle_asset(bundle: PlacementBundleOut, asset_id: str | None) -> BundleAsset | None:
    if asset_id:
        for asset in bundle.assets or []:
            if asset.asset_id == asset_id:
                return asset
        return None
    return resolve_primary_asset(bundle)


def asset_allowed_for_placement(bundle: PlacementBundleOut, asset: BundleAsset) -> bool:
    """Integrity gate: fan-curated bundles may only place keys under their source job."""
    if bundle.provenance != "fan_curated":
        return True
    fan_job_id = (bundle.source_ref.fan_job_id if bundle.source_ref else None) or ""
    if not fan_job_id:
        return True
    prefix = f"fan/{fan_job_id}/"
    key = (asset.s3_key or "").lstrip("/")
    return key.startswith(prefix) and ".." not in key


def presigned_asset_url(asset: BundleAsset, *, expires_in: int = 3600) -> str:
    if asset.preview_url:
        return asset.preview_url
    bucket = asset.s3_bucket or settings.fan_derived_bucket
    if not bucket:
        raise ValueError("Asset bucket is not configured")
    client = _s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": asset.s3_key},
        ExpiresIn=expires_in,
    )


def download_placement_asset(asset: BundleAsset) -> tuple[bytes, str]:
    bucket = asset.s3_bucket or settings.fan_derived_bucket
    if not bucket:
        raise ValueError("Asset bucket is not configured")
    key = (asset.s3_key or "").lstrip("/")
    if ".." in key or key.startswith("/"):
        raise ValueError("Invalid asset key")
    if not s3_object_exists(bucket, key):
        raise ValueError(f"Placement asset missing in S3: {key}")
    client = _s3_client()
    response = client.get_object(Bucket=bucket, Key=key)
    body = response["Body"].read()
    mime = asset.mime or response.get("ContentType") or _guess_content_type(key, asset.kind)
    return body, mime


def placement_media_for_channel(bundle: PlacementBundleOut, channel_id: str) -> BundleAsset | None:
    payloads = bundle.channel_payloads
    media_asset_id: str | None = None
    if payloads:
        if channel_id == "x" and payloads.x:
            media_asset_id = payloads.x.media_asset_id
        elif channel_id == "telegram" and payloads.telegram:
            media_asset_id = payloads.telegram.media_asset_id
    asset = resolve_bundle_asset(bundle, media_asset_id)
    if asset and asset_allowed_for_placement(bundle, asset):
        return asset
    primary = resolve_primary_asset(bundle)
    if primary and asset_allowed_for_placement(bundle, primary):
        return primary
    return None


def asset_filename(asset: BundleAsset) -> str:
    ext = PurePosixPath(asset.s3_key).suffix
    if ext:
        return f"malibu-road{ext}"
    return "malibu-road.mp4" if asset.kind == "video" else "malibu-road.png"