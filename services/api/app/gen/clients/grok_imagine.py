"""xAI Grok Imagine live dispatch — image/video in, video out."""

from __future__ import annotations

from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import (
    build_prompt,
    clip_duration_sec,
    map_aspect,
    map_grok_resolution,
)

XAI_BASE = "https://api.x.ai/v1"
VIDEO_MODEL = "grok-imagine-video"
GROK_EDIT_MAX_SEC = 8.7
GROK_EXTEND_MAX_SEC = 15
GROK_REMIX_TARGET_CAP_SEC = 60


def _api_key() -> str:
    api_key = get_api_key("grok_imagine")
    if not api_key:
        raise ValueError(
            "Grok Imagine API key is not configured — add maliburoad-imagine in Secrets Manager"
        )
    return api_key


def _headers(*, json_body: bool = True) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {_api_key()}",
        "Accept": "application/json",
    }
    if json_body:
        headers["Content-Type"] = "application/json"
    return headers


def _post_video_endpoint(endpoint: str, body: dict[str, Any]) -> str:
    with httpx.Client(timeout=60.0) as client:
        response = client.post(endpoint, headers=_headers(), json=body)
        if response.status_code >= 400:
            detail = response.text[:500]
            raise ValueError(f"Grok Imagine API error ({response.status_code}): {detail}")
        data = response.json()

    request_id = data.get("request_id")
    if not request_id:
        raise ValueError("Grok Imagine API did not return a request_id")
    return str(request_id)


def remix_target_sec(payload: dict[str, Any]) -> int:
    raw = payload.get("duration_sec")
    try:
        target = int(float(raw)) if raw is not None else 15
    except (TypeError, ValueError):
        target = 15
    return max(3, min(target, GROK_REMIX_TARGET_CAP_SEC))


def build_remix_chain(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "phase": "edit",
        "target_sec": remix_target_sec(payload),
        "prompt": build_prompt(payload),
        "current_sec": 0.0,
    }


def submit_grok_video_edit(*, video_url: str, prompt: str) -> str:
    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "video": {"url": video_url},
    }
    return _post_video_endpoint(f"{XAI_BASE}/videos/edits", body)


def submit_grok_video_extension(*, video_url: str, prompt: str, duration: int) -> str:
    extend_sec = max(1, min(int(duration), GROK_EXTEND_MAX_SEC))
    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "duration": extend_sec,
        "video": {"url": video_url},
    }
    return _post_video_endpoint(f"{XAI_BASE}/videos/extensions", body)


def submit_grok_imagine_job(
    *,
    fan_job_id: str,
    payload: dict[str, Any],
) -> str:
    del fan_job_id  # poll path uses request_id only; fan_job_id reserved for future webhooks
    output_mode = payload.get("output_mode", "animated")
    prompt = build_prompt(payload)

    if output_mode == "long_remix":
        video_url = payload.get("input_video_url")
        if not video_url:
            raise ValueError("Grok Imagine long remix requires a mezzanine video URL")
        return submit_grok_video_edit(video_url=video_url, prompt=prompt)

    if output_mode == "animated":
        image_url = payload.get("input_image_url")
        if not image_url:
            raise ValueError("Grok Imagine animated generation requires an image URL")
        duration = clip_duration_sec(payload, default=5, cap=GROK_EXTEND_MAX_SEC)
        body = {
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "image": {"url": image_url},
            "duration": duration,
            "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
            "resolution": map_grok_resolution(payload.get("gen_resolution")),
        }
        return _post_video_endpoint(f"{XAI_BASE}/videos/generations", body)

    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "duration": clip_duration_sec(payload, default=5, cap=GROK_EXTEND_MAX_SEC),
        "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
        "resolution": map_grok_resolution(payload.get("gen_resolution")),
    }
    return _post_video_endpoint(f"{XAI_BASE}/videos/generations", body)


def fetch_grok_video(request_id: str) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{XAI_BASE}/videos/{request_id}",
            headers=_headers(json_body=False),
        )
        if response.status_code >= 400:
            raise ValueError(f"Grok Imagine status error ({response.status_code})")
        return response.json()


def parse_grok_video_result(data: dict[str, Any]) -> tuple[str | None, float]:
    video = data.get("video") or {}
    url = video.get("url")
    duration_raw = video.get("duration")
    try:
        duration = float(duration_raw) if duration_raw is not None else 0.0
    except (TypeError, ValueError):
        duration = 0.0
    return (str(url) if url else None, duration)


def next_extension_seconds(chain: dict[str, Any]) -> int:
    target = int(chain.get("target_sec") or GROK_REMIX_TARGET_CAP_SEC)
    current = float(chain.get("current_sec") or 0.0)
    remaining = target - current
    if remaining <= 0.5:
        return 0
    return max(1, min(int(round(remaining)), GROK_EXTEND_MAX_SEC))