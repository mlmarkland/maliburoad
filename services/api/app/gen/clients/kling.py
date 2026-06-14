"""Kling AI live dispatch — JWT auth (access key + secret key)."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.gen.adapters import get_kling_credentials
from app.gen.clients.common import build_prompt, clip_duration_sec, map_kling_aspect

KLING_BASE = "https://api-singapore.klingai.com"
KLING_IMAGE2VIDEO = "/v1/videos/image2video"
KLING_VIDEO_EXTEND = "/v1/videos/video-extend"
KLING_EXTEND_STEP_SEC = 5
KLING_REMIX_TARGET_CAP_SEC = 60


def _jwt_token(access_key: str, secret_key: str) -> str:
    import jwt

    now = int(time.time())
    payload = {
        "iss": access_key,
        "exp": now + 1800,
        "nbf": now - 5,
    }
    return jwt.encode(payload, secret_key, algorithm="HS256")


def _headers() -> dict[str, str]:
    access_key, secret_key = get_kling_credentials()
    if not access_key or not secret_key:
        raise ValueError(
            "Kling credentials are not configured — add access key + secret key in ops Integrations"
        )
    token = _jwt_token(access_key, secret_key)
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _post(path: str, body: dict[str, Any]) -> str:
    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{KLING_BASE}{path}", headers=_headers(), json=body)
        if response.status_code >= 400:
            raise ValueError(f"Kling API error ({response.status_code}): {response.text[:500]}")
        data = response.json()
    if data.get("code") not in (0, None):
        raise ValueError(f"Kling API error: {data.get('message') or data}")
    task_id = (data.get("data") or {}).get("task_id")
    if not task_id:
        raise ValueError("Kling API did not return a task_id")
    return str(task_id)


def _get(path: str) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{KLING_BASE}{path}", headers=_headers())
        if response.status_code >= 400:
            raise ValueError(f"Kling status error ({response.status_code})")
        data = response.json()
    if data.get("code") not in (0, None):
        raise ValueError(f"Kling status error: {data.get('message') or data}")
    return data.get("data") or {}


def remix_target_sec(payload: dict[str, Any]) -> int:
    raw = payload.get("duration_sec")
    try:
        target = int(float(raw)) if raw is not None else 10
    except (TypeError, ValueError):
        target = 10
    return max(5, min(target, KLING_REMIX_TARGET_CAP_SEC))


def build_remix_chain(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "phase": "generate",
        "target_sec": remix_target_sec(payload),
        "prompt": build_prompt(payload),
        "current_sec": 0.0,
        "query_path": KLING_IMAGE2VIDEO,
    }


def _kling_duration(payload: dict[str, Any]) -> str:
    seconds = clip_duration_sec(payload, default=5, cap=10)
    return "10" if seconds >= 8 else "5"


def submit_kling_image2video(*, payload: dict[str, Any]) -> str:
    image_url = payload.get("input_image_url")
    if not image_url:
        raise ValueError("Kling image-to-video requires an image URL")
    body = {
        "model_name": "kling-v2-1",
        "image": image_url,
        "prompt": build_prompt(payload),
        "mode": "pro",
        "duration": _kling_duration(payload),
        "aspect_ratio": map_kling_aspect(payload.get("aspect", "16:9")),
    }
    return _post(KLING_IMAGE2VIDEO, body)


def submit_kling_video_extend(*, video_id: str, prompt: str) -> str:
    body = {
        "video_id": video_id,
        "prompt": prompt,
    }
    task_id = _post(KLING_VIDEO_EXTEND, body)
    return task_id


def submit_kling_job(*, fan_job_id: str, payload: dict[str, Any]) -> str:
    del fan_job_id
    output_mode = payload.get("output_mode", "animated")
    if output_mode not in {"animated", "long_remix"}:
        raise ValueError(f"Kling does not support output_mode {output_mode}")
    return submit_kling_image2video(payload=payload)


def fetch_kling_image2video(task_id: str) -> dict[str, Any]:
    return _get(f"{KLING_IMAGE2VIDEO}/{task_id}")


def fetch_kling_video_extend(task_id: str) -> dict[str, Any]:
    return _get(f"{KLING_VIDEO_EXTEND}/{task_id}")


def parse_kling_video_result(data: dict[str, Any]) -> tuple[str | None, str | None, float]:
    result = data.get("task_result") or {}
    videos = result.get("videos") or []
    if not videos:
        return None, None, 0.0
    video = videos[0] if isinstance(videos[0], dict) else {}
    url = video.get("url")
    video_id = video.get("id")
    try:
        duration = float(video.get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    return (
        str(url) if url else None,
        str(video_id) if video_id else None,
        duration,
    )


def next_extension_seconds(chain: dict[str, Any]) -> int:
    target = int(chain.get("target_sec") or KLING_REMIX_TARGET_CAP_SEC)
    current = float(chain.get("current_sec") or 0.0)
    remaining = target - current
    if remaining <= 1:
        return 0
    return min(KLING_EXTEND_STEP_SEC, int(round(remaining)))


def task_status(data: dict[str, Any]) -> str:
    return str(data.get("task_status") or "").lower()