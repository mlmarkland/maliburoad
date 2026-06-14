import re

from app.config import settings

_KEY_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._/-]{0,1023}$")


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def validate_asset_key(key: str) -> None:
    if not key or key.startswith("/") or ".." in key:
        raise ValueError("Invalid asset key")
    if not _KEY_PATTERN.match(key):
        raise ValueError("Invalid asset key")


def source_object_exists(key: str) -> bool:
    if not settings.creative_source_bucket:
        return False

    from botocore.exceptions import ClientError

    client = _s3_client()
    try:
        client.head_object(Bucket=settings.creative_source_bucket, Key=key)
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
            return False
        raise


def get_presigned_upload_url(
    key: str,
    content_type: str | None = None,
    expires_in: int = 3600,
) -> dict[str, str | int]:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket not configured")

    validate_asset_key(key)

    params: dict[str, str] = {
        "Bucket": settings.creative_source_bucket,
        "Key": key,
    }
    if content_type:
        params["ContentType"] = content_type

    url = _s3_client().generate_presigned_url(
        "put_object",
        Params=params,
        ExpiresIn=expires_in,
    )
    return {
        "upload_url": url,
        "key": key,
        "bucket": settings.creative_source_bucket,
        "expires_in": expires_in,
    }