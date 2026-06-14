"""Luma Dream Machine live dispatch (PR-11h)."""

from __future__ import annotations

from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import build_prompt, clip_duration_sec, map_aspect, webhook_url

LUMA_BASE = "https://api.lumalabs.ai/dream-machine/v1"


def submit_luma_job(
    *,
    fan_job_id: str,
    payload: dict[str, Any],
) -> str:
    api_key = get_api_key("luma")
    if not api_key:
        raise ValueError("Luma API key is not configured — add it in ops Integrations")

    output_mode = payload.get("output_mode", "animated")
    prompt = build_prompt(payload)
    callback_url = webhook_url("luma", fan_job_id)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    if output_mode == "long_remix":
        video_url = payload.get("input_video_url") or payload.get("mezzanine_source_url")
        if not video_url:
            raise ValueError("Long remix requires a mezzanine video URL for Luma modify_video")
        body = {
            "generation_type": "modify_video",
            "media": {"url": video_url},
            "model": "ray-2",
            "mode": "flex_2",
            "prompt": prompt,
            "callback_url": callback_url,
        }
    else:
        image_url = payload.get("input_image_url")
        if not image_url:
            raise ValueError("Animated generation requires an image URL")
        duration = clip_duration_sec(payload, default=5, cap=9)
        body = {
            "generation_type": "video",
            "prompt": prompt,
            "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
            "model": "ray-2",
            "duration": f"{duration}s",
            "keyframes": {
                "frame0": {"type": "image", "url": image_url},
            },
            "callback_url": callback_url,
        }

    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{LUMA_BASE}/generations", headers=headers, json=body)
        if response.status_code >= 400:
            detail = response.text[:500]
            raise ValueError(f"Luma API error ({response.status_code}): {detail}")
        data = response.json()

    generation_id = data.get("id")
    if not generation_id:
        raise ValueError("Luma API did not return a generation id")
    return str(generation_id)


def fetch_luma_generation(generation_id: str) -> dict[str, Any]:
    api_key = get_api_key("luma")
    if not api_key:
        raise ValueError("Luma API key is not configured")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{LUMA_BASE}/generations/{generation_id}", headers=headers)
        if response.status_code >= 400:
            raise ValueError(f"Luma status error ({response.status_code})")
        return response.json()