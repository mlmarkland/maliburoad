"""Runway Gen-4 live dispatch (PR-11h)."""

from __future__ import annotations

from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import build_prompt, clip_duration_sec, map_runway_ratio

RUNWAY_BASE = "https://api.dev.runwayml.com/v1"
RUNWAY_VERSION = "2024-11-06"


def submit_runway_job(
    *,
    fan_job_id: str,
    payload: dict[str, Any],
) -> str:
    api_key = get_api_key("runway")
    if not api_key:
        raise ValueError("Runway API key is not configured — add it in ops Integrations")

    image_url = payload.get("input_image_url")
    if not image_url:
        raise ValueError("Runway image-to-video requires an image URL")

    prompt = build_prompt(payload)
    duration = clip_duration_sec(payload, default=5, cap=10)
    body = {
        "model": "gen4.5",
        "promptImage": image_url,
        "promptText": prompt,
        "ratio": map_runway_ratio(payload.get("aspect", "9:16")),
        "duration": duration,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Runway-Version": RUNWAY_VERSION,
    }

    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{RUNWAY_BASE}/image_to_video", headers=headers, json=body)
        if response.status_code >= 400:
            detail = response.text[:500]
            raise ValueError(f"Runway API error ({response.status_code}): {detail}")
        data = response.json()

    task_id = data.get("id") or data.get("taskId")
    if not task_id:
        raise ValueError("Runway API did not return a task id")
    return str(task_id)


def fetch_runway_task(task_id: str) -> dict[str, Any]:
    api_key = get_api_key("runway")
    if not api_key:
        raise ValueError("Runway API key is not configured")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "X-Runway-Version": RUNWAY_VERSION,
    }
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{RUNWAY_BASE}/tasks/{task_id}", headers=headers)
        if response.status_code >= 400:
            raise ValueError(f"Runway status error ({response.status_code})")
        return response.json()