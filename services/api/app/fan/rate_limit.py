from datetime import datetime, timedelta, timezone

from app.config import settings


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.fan_jobs_table)


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def count_recent_jobs_for_ip(client_ip: str, *, window_hours: int = 1) -> int:
    if not client_ip:
        return 0

    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)

    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.scan(
            FilterExpression="client_ip = :ip",
            ExpressionAttributeValues={":ip": client_ip},
        )
        items = response.get("Items", [])
        count = 0
        for item in items:
            created_at = item.get("created_at")
            if not created_at:
                continue
            if _parse_ts(created_at) >= cutoff:
                count += 1
        return count

    from app.fan.jobs import _memory_jobs

    count = 0
    for item in _memory_jobs.values():
        if item.get("client_ip") != client_ip:
            continue
        created_at = item.get("created_at")
        if created_at and _parse_ts(created_at) >= cutoff:
            count += 1
    return count


def check_rate_limit(client_ip: str) -> None:
    limit = settings.fan_rate_limit_per_hour
    if count_recent_jobs_for_ip(client_ip) >= limit:
        raise ValueError(f"Rate limit exceeded: {limit} fan jobs per hour")