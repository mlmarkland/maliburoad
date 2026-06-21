from datetime import datetime, timedelta, timezone

from app.config import settings


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.fan_jobs_table)


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _recent_job_timestamps_for_ip(client_ip: str, *, window_hours: int = 1) -> list[datetime]:
    if not client_ip:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    timestamps: list[datetime] = []

    if settings.use_dynamodb:
        table = _dynamodb_table()
        items: list[dict] = []
        response = table.scan(
            FilterExpression="client_ip = :ip",
            ExpressionAttributeValues={":ip": client_ip},
        )
        items.extend(response.get("Items", []))
        while "LastEvaluatedKey" in response:
            response = table.scan(
                FilterExpression="client_ip = :ip",
                ExpressionAttributeValues={":ip": client_ip},
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response.get("Items", []))
        for item in items:
            created_at = item.get("created_at")
            if not created_at:
                continue
            parsed = _parse_ts(created_at)
            if parsed >= cutoff:
                timestamps.append(parsed)
        return timestamps

    from app.fan.jobs import _memory_jobs

    for item in _memory_jobs.values():
        if item.get("client_ip") != client_ip:
            continue
        created_at = item.get("created_at")
        if created_at:
            parsed = _parse_ts(created_at)
            if parsed >= cutoff:
                timestamps.append(parsed)
    return timestamps


def count_recent_jobs_for_ip(client_ip: str, *, window_hours: int = 1) -> int:
    return len(_recent_job_timestamps_for_ip(client_ip, window_hours=window_hours))


def get_rate_limit_status(client_ip: str, *, window_hours: int = 1) -> dict[str, int | str | None]:
    limit = settings.fan_rate_limit_per_hour
    timestamps = _recent_job_timestamps_for_ip(client_ip, window_hours=window_hours)
    used = len(timestamps)
    remaining = max(0, limit - used)
    resets_at: str | None = None
    if timestamps:
        oldest = min(timestamps)
        resets_at = (oldest + timedelta(hours=window_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "limit": limit,
        "used": used,
        "remaining": remaining,
        "window_hours": window_hours,
        "resets_at": resets_at,
    }


def check_rate_limit(client_ip: str) -> None:
    limit = settings.fan_rate_limit_per_hour
    if count_recent_jobs_for_ip(client_ip) >= limit:
        raise ValueError(f"Rate limit exceeded: {limit} fan jobs per hour")


_guided_prompt_hits: dict[str, list[float]] = {}
_GUIDED_PROMPT_LIMIT = 40
_GUIDED_PROMPT_WINDOW_SEC = 3600


_preview_clip_hits: dict[str, list[float]] = {}
_PREVIEW_CLIP_LIMIT = 60
_PREVIEW_CLIP_WINDOW_SEC = 3600


def check_preview_clip_rate_limit(client_ip: str) -> None:
    import time

    if not client_ip:
        return
    now = time.time()
    hits = [
        ts
        for ts in _preview_clip_hits.get(client_ip, [])
        if now - ts < _PREVIEW_CLIP_WINDOW_SEC
    ]
    if len(hits) >= _PREVIEW_CLIP_LIMIT:
        raise ValueError(f"Rate limit exceeded: {_PREVIEW_CLIP_LIMIT} preview clips per hour")
    hits.append(now)
    _preview_clip_hits[client_ip] = hits


def check_guided_prompt_rate_limit(client_ip: str) -> None:
    import time

    if not client_ip:
        return
    now = time.time()
    hits = [ts for ts in _guided_prompt_hits.get(client_ip, []) if now - ts < _GUIDED_PROMPT_WINDOW_SEC]
    if len(hits) >= _GUIDED_PROMPT_LIMIT:
        raise ValueError(f"Rate limit exceeded: {_GUIDED_PROMPT_LIMIT} guided prompts per hour")
    hits.append(now)
    _guided_prompt_hits[client_ip] = hits