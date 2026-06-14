"""xAI Grok Imagine live dispatch (image-to-video for animated fan jobs)."""

from __future__ import annotations

from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import build_prompt, clip_duration_sec, map_aspect

XAI_BASE = "https://api.x.ai/v1"
VIDEO_MODEL = "grok-imagine-video"


def submit_grok_imagine_job(
    *,
    fan_job_id: str,
    payload: dict[str, Any],
) -> str:
    api_key = get_api_key("grok_imagine")
    if not api_key:
        raise ValueError(
            "Grok Imagine API key is not configured — add maliburoad-imagine in Secrets Manager"
        )

    output_mode = payload.get("output_mode", "animated")
    if output_mode == "long_remix":
        raise ValueError(
            "Grok Imagine long remix is not enabled yet — use animated photo or pick Luma for remix"
        )

    prompt = build_prompt(payload)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    if output_mode == "animated":
        image_url = payload.get("input_image_url")
        if not image_url:
            raise ValueError("Grok Imagine animated generation requires an image URL")
        duration = clip_duration_sec(payload, default=5, cap=8)
        body = {
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "image": {"url": image_url},
            "duration": duration,
            "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
            "resolution": "720p",
        }
    else:
        body = {
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "duration": clip_duration_sec(payload, default=5, cap=8),
            "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
            "resolution": "720p",
        }

    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{XAI_BASE}/videos/generations", headers=headers, json=body)
        if response.status_code >= 400:
            detail = response.text[:500]
            raise ValueError(f"Grok Imagine API error ({response.status_code}): {detail}")
        data = response.json()

    request_id = data.get("request_id")
    if not request_id:
        raise ValueError("Grok Imagine API did not return a request_id")
    return str(request_id)


def fetch_grok_video(request_id: str) -> dict[str, Any]:
    api_key = get_api_key("grok_imagine")
    if not api_key:
        raise ValueError("Grok Imagine API key is not configured")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{XAI_BASE}/videos/{request_id}", headers=headers)
        if response.status_code >= 400:
            raise ValueError(f"Grok Imagine status error ({response.status_code})")
        return response.json()