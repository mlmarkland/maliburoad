"""xAI Grok Imagine live dispatch — image/video in, image or video out."""

from __future__ import annotations

import logging
import math
from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.grok_chain_log import log_grok_api
from app.gen.clients.common import (
    GROK_VIDEO_PROMPT_MAX,
    build_prompt,
    clip_duration_sec,
    map_aspect,
    map_grok_resolution,
)

XAI_BASE = "https://api.x.ai/v1"
VIDEO_MODEL = "grok-imagine-video"
# grok-imagine-image-pro deprecated 2026-05-15 — use -quality for /images/* (xAI Imagine docs).
IMAGE_MODEL = "grok-imagine-image-quality"

# xAI video/editing caps (docs.x.ai/developers/model-capabilities/video/*).
GROK_EDIT_MAX_SEC = 8.7  # edit output inherits input duration, capped at 8.7s
GROK_EXTEND_MIN_SEC = 2  # /videos/extensions added-seconds floor (live API)
GROK_EXTEND_MAX_SEC = 10  # /videos/extensions added-seconds ceiling (live API)
GROK_EXTEND_MAX_INPUT_SEC = 15  # /videos/extensions input video must be ≤15s (live API)
GROK_VIDEO_MAX_API_CALLS = 5  # 1 edit + up to 4 extend hops (each hop = 1 API call)
GROK_EXTENDER_MAX_ADD_SEC = 20  # ~2 paced hops after edit (7s+10s from 8s base → ~25s total)
GROK_SHORT_MAX_OUTPUT_SEC = 10
GROK_ANIMATED_DEFAULT_SEC = 8
GROK_ANIMATED_MIN_SEC = 6
GROK_ANIMATED_MAX_SEC = 10
GROK_MAX_EXTEND_HOPS = 4

GROK_FAIL_TOO_LONG = (
    "Your settings are too long for Grok Imagine — try shortening your duration."
)
GROK_FAIL_TRIM = (
    "Your clip trim is too long for Grok Imagine — shorten the trim to 8 seconds or less."
)
GROK_EXTEND_STALLED_MESSAGE = (
    "Grok Imagine capped extension early — delivering your clip at its current length."
)


def normalize_grok_target_for_edit_only(fields: dict[str, Any]) -> None:
    """Drop gen_target_sec when it would not exceed trim — edit output is the deliverable."""
    if fields.get("output_mode") != "animated":
        return
    duration = fields.get("duration_sec")
    target = fields.get("gen_target_sec")
    if duration is None or target in (None, 0):
        return
    trim_dur = int(float(duration))
    if int(target) <= trim_dur:
        fields["gen_target_sec"] = None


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


def _endpoint_name(endpoint: str) -> str:
    marker = "/v1/"
    if marker in endpoint:
        return endpoint.split(marker, 1)[1]
    return endpoint.rsplit("/", 1)[-1]


def _post_json_endpoint(endpoint: str, body: dict[str, Any]) -> str:
    route = _endpoint_name(endpoint)
    duration = body.get("duration")
    video = body.get("video") or {}
    input_kind = "file_id" if video.get("file_id") else "url" if video.get("url") else None
    with httpx.Client(timeout=60.0) as client:
        response = client.post(endpoint, headers=_headers(), json=body)
        if response.status_code >= 400:
            detail = response.text[:500]
            log_grok_api(
                "submit_error",
                level=logging.ERROR,
                route=route,
                status=response.status_code,
                duration=duration,
                input=input_kind,
                detail=detail,
            )
            raise ValueError(f"Grok Imagine API error ({response.status_code}): {detail}")
        data = response.json()

    request_id = data.get("request_id")
    if request_id:
        log_grok_api(
            "submit_ok",
            route=route,
            request_id=str(request_id),
            duration=duration,
            input=input_kind,
        )
        return str(request_id)
    url = (data.get("url") or (data.get("data") or [{}])[0].get("url") if data.get("data") else None)
    if url:
        log_grok_api("submit_sync", route=route, duration=duration, input=input_kind)
        return f"sync:{url}"
    log_grok_api("submit_empty", level=logging.ERROR, route=route, duration=duration, input=input_kind)
    raise ValueError("Grok Imagine API did not return a request_id or url")


def source_clip_sec(payload: dict[str, Any]) -> int:
    """Mezzanine slice or extract duration in whole seconds."""
    return clip_duration_sec(payload, default=5, cap=int(GROK_EDIT_MAX_SEC))


def _trim_sec_from_payload(payload: dict[str, Any]) -> int:
    return source_clip_sec(payload)


def _is_scene_video_payload(payload: dict[str, Any]) -> bool:
    return bool(payload.get("input_video_url")) or (
        payload.get("source_type") in {"scene", "trailer", "film"}
        and payload.get("start_tc")
        and payload.get("end_tc")
    )


def plan_grok_video_chain(payload: dict[str, Any]) -> dict[str, Any]:
    """Pre-flight: how many xAI video API submits this job will need."""
    output_mode = payload.get("output_mode", "animated")
    trim_sec = _trim_sec_from_payload(payload)
    planned_calls = 1

    if output_mode == "animated" and (
        _is_scene_video_payload(payload)
        or payload.get("source_type") in {"scene", "trailer", "film"}
    ):
        target = payload.get("gen_target_sec")
        try:
            target_int = int(target) if target not in (None, 0) else 0
        except (TypeError, ValueError):
            target_int = 0
        if target_int > trim_sec:
            planned_calls += math.ceil((target_int - trim_sec) / GROK_EXTEND_MAX_SEC)
    elif output_mode == "long_remix":
        try:
            add_sec = int(payload.get("gen_extend_sec") or 0)
        except (TypeError, ValueError):
            add_sec = 0
        if add_sec > 0:
            planned_calls += math.ceil(add_sec / GROK_EXTEND_MAX_SEC)

    return {"planned_calls": planned_calls, "trim_sec": trim_sec}


def _grok_video_job_payload(payload: dict[str, Any]) -> bool:
    if payload.get("gen_adapter") not in {None, "grok_imagine"}:
        return False
    output_mode = payload.get("output_mode") or "static"
    if output_mode not in {"animated", "long_remix"}:
        return False
    source_type = payload.get("source_type") or ""
    if output_mode in {"animated", "long_remix"} and source_type in {"scene", "trailer", "film"}:
        return True
    return output_mode == "animated" and source_type in {"still", "onesheet"}


def grok_chain_step_labels(planned_calls: int) -> list[dict[str, str]]:
    extend_hops = max(0, int(planned_calls) - 1)
    steps: list[dict[str, str]] = [{"key": "reimagine", "label": "Reimagine"}]
    for hop in range(1, extend_hops + 1):
        label = f"Extend ({hop}/{extend_hops})" if extend_hops > 1 else "Extend"
        steps.append({"key": "extend", "label": label})
    steps.append({"key": "finalize", "label": "Finalize"})
    return steps


def _grok_plan_summary(payload: dict[str, Any], *, planned_calls: int, trim_sec: int) -> str:
    parts = [f"{planned_calls} Grok step{'s' if planned_calls != 1 else ''}", f"{trim_sec}s trim"]
    output_mode = payload.get("output_mode") or "animated"
    if output_mode == "long_remix":
        add_sec = int(payload.get("gen_extend_sec") or 0)
        if add_sec > 0:
            parts.append(f"+{add_sec}s extend")
    else:
        target = payload.get("gen_target_sec")
        try:
            target_int = int(target) if target not in (None, 0) else 0
        except (TypeError, ValueError):
            target_int = 0
        if target_int > trim_sec:
            parts.append(f"→{target_int}s output")
    return " · ".join(parts)


def describe_grok_video_plan(payload: dict[str, Any]) -> dict[str, Any]:
    if not _grok_video_job_payload(payload):
        return {"applicable": False}
    plan = plan_grok_video_chain(payload)
    planned_calls = int(plan["planned_calls"])
    trim_sec = int(plan["trim_sec"])
    steps = grok_chain_step_labels(planned_calls)
    return {
        "applicable": True,
        "planned_calls": planned_calls,
        "trim_sec": trim_sec,
        "steps": steps,
        "step_count": len(steps),
        "summary": _grok_plan_summary(payload, planned_calls=planned_calls, trim_sec=trim_sec),
        "current_step": None,
        "current_label": None,
        "phase": None,
        "api_calls_used": None,
    }


def grok_progress_from_item(item: dict[str, Any]) -> dict[str, Any] | None:
    if not _grok_video_job_payload(item):
        return None

    status = str(item.get("status") or "")
    chain = item.get("grok_chain") or None
    plan = plan_grok_video_chain(item)
    planned_calls = int((chain or {}).get("planned_calls") or plan["planned_calls"])
    steps = grok_chain_step_labels(planned_calls)
    summary = _grok_plan_summary(item, planned_calls=planned_calls, trim_sec=int(plan["trim_sec"]))

    if status == "complete":
        return {
            "applicable": True,
            "planned_calls": planned_calls,
            "trim_sec": int(plan["trim_sec"]),
            "steps": steps,
            "step_count": len(steps),
            "summary": summary,
            "current_step": len(steps),
            "current_label": "Done",
            "phase": "complete",
            "api_calls_used": int((chain or {}).get("api_calls_used") or planned_calls),
        }

    if not chain and status in {"queued", "running"}:
        return {
            "applicable": True,
            "planned_calls": planned_calls,
            "trim_sec": int(plan["trim_sec"]),
            "steps": steps,
            "step_count": len(steps),
            "summary": summary,
            "current_step": 0,
            "current_label": "Preparing clip",
            "phase": "prep",
            "api_calls_used": 0,
        }

    if not chain:
        base = describe_grok_video_plan(item)
        return base if base.get("applicable") else None

    phase = str(chain.get("phase") or "edit")
    extend_hops = max(0, planned_calls - 1)
    extend_used = int(chain.get("extend_hops_used") or 0)
    api_used = int(chain.get("api_calls_used") or 0)

    if phase == "edit":
        current_step = 1
        current_label = "Reimagine"
    elif phase == "extend":
        current_step = min(len(steps) - 1, 2 + extend_used)
        current_label = (
            f"Extend ({extend_used + 1}/{extend_hops})" if extend_hops > 1 else "Extend"
        )
    else:
        current_step = len(steps)
        current_label = "Finalize"

    return {
        "applicable": True,
        "planned_calls": planned_calls,
        "trim_sec": int(plan["trim_sec"]),
        "steps": steps,
        "step_count": len(steps),
        "summary": summary,
        "current_step": current_step,
        "current_label": current_label,
        "phase": phase,
        "api_calls_used": api_used,
    }


def validate_grok_job_fields(item: dict[str, Any]) -> None:
    """Fail-friendly validation before any xAI spend."""
    if item.get("gen_adapter") not in {None, "grok_imagine"}:
        return

    output_mode = item.get("output_mode") or "static"
    source_type = item.get("source_type") or ""

    if output_mode == "static" and source_type in {"still", "onesheet"}:
        return

    if output_mode in {"animated", "long_remix"} and source_type in {"scene", "trailer", "film"}:
        trim_sec = float(item.get("duration_sec") or 0)
        if trim_sec <= 0 and item.get("start_tc") and item.get("end_tc"):
            trim_sec = float(_trim_sec_from_payload(item))
        if trim_sec > GROK_EDIT_MAX_SEC + 0.05:
            raise ValueError(GROK_FAIL_TRIM)

    if output_mode == "animated" and source_type in {"scene", "trailer", "film"}:
        target = item.get("gen_target_sec")
        if target not in (None, 0):
            try:
                target_int = int(target)
            except (TypeError, ValueError):
                raise ValueError(GROK_FAIL_TOO_LONG) from None
            if target_int > GROK_SHORT_MAX_OUTPUT_SEC:
                raise ValueError(GROK_FAIL_TOO_LONG)

    if output_mode == "long_remix":
        try:
            add_sec = int(item.get("gen_extend_sec") or 0)
        except (TypeError, ValueError):
            raise ValueError(GROK_FAIL_TOO_LONG) from None
        if add_sec > GROK_EXTENDER_MAX_ADD_SEC:
            raise ValueError(GROK_FAIL_TOO_LONG)

    if output_mode in {"animated", "long_remix"} and source_type in {"scene", "trailer", "film"}:
        plan = plan_grok_video_chain(item)
        if plan["planned_calls"] > GROK_VIDEO_MAX_API_CALLS:
            raise ValueError(GROK_FAIL_TOO_LONG)

    if output_mode in {"animated", "long_remix"}:
        prompt = build_prompt(item)
        if len(prompt) > GROK_VIDEO_PROMPT_MAX:
            raise ValueError(
                "Grok Imagine prompt is too long — shorten your text or pick a simpler style."
            )


def grok_still_animated_duration(payload: dict[str, Any]) -> int:
    raw = payload.get("gen_target_sec")
    if raw is not None:
        try:
            target = int(raw)
        except (TypeError, ValueError):
            target = 0
        else:
            return max(GROK_ANIMATED_MIN_SEC, min(target, GROK_ANIMATED_MAX_SEC))
    return GROK_ANIMATED_DEFAULT_SEC


def build_grok_video_chain(payload: dict[str, Any]) -> dict[str, Any]:
    output_mode = payload.get("output_mode", "animated")
    plan = plan_grok_video_chain(payload)
    chain: dict[str, Any] = {
        "mode": "extender" if output_mode == "long_remix" else "short",
        "phase": "edit",
        "api_calls_used": 0,
        "extend_hops_used": 0,
        "extend_added_sec": 0,
        "current_sec": 0,
        "edit_sec": 0,
        "prompt": build_prompt(payload),
        "planned_calls": plan["planned_calls"],
        "last_request_id": None,
        "staged_edit_key": None,
        "staged_edit_file_id": None,
        "last_grok_video_url": None,
    }
    if output_mode == "long_remix":
        chain["extend_add_sec"] = int(payload.get("gen_extend_sec") or 0)
    else:
        raw_target = payload.get("gen_target_sec")
        if raw_target in (None, 0):
            chain["target_output_sec"] = None
        else:
            chain["target_output_sec"] = int(raw_target)
    return chain


def chain_input_sec(chain: dict[str, Any]) -> int:
    """Length of the staged clip fed into the next /videos/extensions hop (≤15s)."""
    staged = chain.get("staged_input_sec")
    if staged is not None:
        return int(math.ceil(float(staged)))
    return int(chain.get("current_sec") or chain.get("edit_sec") or 0)


def next_chain_extend_seconds(chain: dict[str, Any]) -> int:
    """Seconds to request on the next /videos/extensions hop (one API call per hop)."""
    current = chain_input_sec(chain)
    if current > GROK_EXTEND_MAX_INPUT_SEC:
        return 0

    if chain.get("mode") == "extender":
        add_target = int(chain.get("extend_add_sec") or 0)
        added = int(chain.get("extend_added_sec") or 0)
        remaining = add_target - added
    else:
        target = chain.get("target_output_sec")
        if target in (None, 0):
            return 0
        remaining = int(target) - current

    if remaining < GROK_EXTEND_MIN_SEC:
        return 0

    hop = min(int(remaining), GROK_EXTEND_MAX_SEC)
    # xAI extend is additive — output becomes next input and must stay ≤15s for another hop.
    if remaining > hop:
        chainable = GROK_EXTEND_MAX_INPUT_SEC - current
        if chainable >= GROK_EXTEND_MIN_SEC:
            hop = min(hop, chainable)
    if hop < GROK_EXTEND_MIN_SEC:
        return 0
    return hop


def chain_extend_complete(chain: dict[str, Any]) -> bool:
    if chain.get("phase") == "edit":
        return False
    if chain.get("mode") == "extender":
        add_target = int(chain.get("extend_add_sec") or 0)
        if add_target <= 0:
            return True
        return int(chain.get("extend_added_sec") or 0) >= add_target
    target = chain.get("target_output_sec")
    if target in (None, 0):
        return True
    return int(chain.get("current_sec") or 0) >= int(target) - 0.5


def submit_grok_video_edit(*, video_url: str, prompt: str) -> str:
    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "video": {"url": video_url},
    }
    return _post_json_endpoint(f"{XAI_BASE}/videos/edits", body)


def _grok_video_input(*, video_url: str | None = None, video_file_id: str | None = None) -> dict[str, str]:
    if video_file_id:
        return {"file_id": video_file_id}
    if video_url:
        return {"url": video_url}
    raise ValueError("Grok video extension requires a video URL or file_id")


def upload_grok_video_file(*, video_bytes: bytes, filename: str = "remix-edit.mp4") -> str:
    """Stage edit output in xAI Files API for reliable /videos/extensions chaining."""
    if not video_bytes:
        raise ValueError("Grok video upload was empty")
    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            f"{XAI_BASE}/files",
            headers={"Authorization": f"Bearer {_api_key()}"},
            files=[
                ("expires_after", (None, "86400")),
                ("purpose", (None, "assistants")),
                ("file", (filename, video_bytes, "video/mp4")),
            ],
        )
        if response.status_code >= 400:
            detail = response.text[:500]
            log_grok_api(
                "upload_error",
                level=logging.ERROR,
                bytes=len(video_bytes),
                status=response.status_code,
                detail=detail,
            )
            raise ValueError(f"Grok Imagine file upload error ({response.status_code}): {detail}")
        data = response.json()
    file_id = data.get("id")
    if not file_id:
        log_grok_api("upload_empty", level=logging.ERROR, bytes=len(video_bytes))
        raise ValueError("Grok Imagine file upload did not return an id")
    log_grok_api("upload_ok", bytes=len(video_bytes), file_id=str(file_id))
    return str(file_id)


def submit_grok_video_extension(
    *,
    prompt: str,
    duration: int,
    video_url: str | None = None,
    video_file_id: str | None = None,
) -> str:
    extend_sec = min(int(duration), GROK_EXTEND_MAX_SEC)
    if extend_sec < GROK_EXTEND_MIN_SEC:
        raise ValueError(
            f"Grok Imagine extension hop must add {GROK_EXTEND_MIN_SEC}–{GROK_EXTEND_MAX_SEC} seconds"
        )
    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "duration": extend_sec,
        "video": _grok_video_input(video_url=video_url, video_file_id=video_file_id),
    }
    return _post_json_endpoint(f"{XAI_BASE}/videos/extensions", body)


def submit_grok_image_edit(*, image_url: str, prompt: str) -> str:
    body = {
        "model": IMAGE_MODEL,
        "prompt": prompt,
        "image": {"url": image_url, "type": "image_url"},
    }
    return _post_json_endpoint(f"{XAI_BASE}/images/edits", body)


def submit_grok_imagine_job(
    *,
    fan_job_id: str,
    payload: dict[str, Any],
) -> str:
    del fan_job_id
    output_mode = payload.get("output_mode", "animated")
    prompt = build_prompt(payload)

    if output_mode == "static":
        image_url = payload.get("input_image_url")
        if not image_url:
            raise ValueError("Grok static image requires a source image URL")
        return submit_grok_image_edit(image_url=image_url, prompt=prompt)

    if output_mode in {"long_remix", "animated"}:
        video_url = payload.get("input_video_url")
        if video_url:
            return submit_grok_video_edit(video_url=video_url, prompt=prompt)

    if output_mode == "animated":
        image_url = payload.get("input_image_url")
        if not image_url:
            raise ValueError("Grok Imagine animated generation requires an image or video URL")
        duration = grok_still_animated_duration(payload)
        body = {
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "image": {"url": image_url},
            "duration": duration,
            "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
            "resolution": map_grok_resolution(payload.get("gen_resolution")),
        }
        return _post_json_endpoint(f"{XAI_BASE}/videos/generations", body)

    body = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "duration": grok_still_animated_duration(payload),
        "aspect_ratio": map_aspect(payload.get("aspect", "9:16")),
        "resolution": map_grok_resolution(payload.get("gen_resolution")),
    }
    return _post_json_endpoint(f"{XAI_BASE}/videos/generations", body)


def fetch_grok_video(request_id: str) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{XAI_BASE}/videos/{request_id}",
            headers=_headers(json_body=False),
        )
        if response.status_code >= 400:
            raise ValueError(f"Grok Imagine status error ({response.status_code})")
        return response.json()


def fetch_grok_image(request_id: str) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{XAI_BASE}/images/{request_id}",
            headers=_headers(json_body=False),
        )
        if response.status_code >= 400:
            raise ValueError(f"Grok Imagine image status error ({response.status_code})")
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


def parse_grok_image_result(data: dict[str, Any]) -> str | None:
    if data.get("url"):
        return str(data["url"])
    items = data.get("data") or []
    if items and isinstance(items[0], dict) and items[0].get("url"):
        return str(items[0]["url"])
    image = data.get("image") or {}
    if image.get("url"):
        return str(image["url"])
    return None


def grok_fan_error_message(err: dict[str, Any] | None) -> str:
    err = err or {}
    code = str(err.get("code") or "")
    if code == "service_unavailable":
        return "Grok Imagine is busy — wait a moment and try again."
    if code == "invalid_argument":
        detail = str(err.get("message") or "").lower()
        if "duration" in detail or "exceed" in detail:
            return GROK_EXTEND_STALLED_MESSAGE
        return (
            "Grok Imagine couldn't process this clip — try shortening your duration "
            "or simplifying your prompt."
        )
    message = err.get("message")
    if message:
        return str(message)
    return "Grok Imagine generation failed"


# Back-compat aliases for tests migrating gradually
def build_remix_chain(payload: dict[str, Any]) -> dict[str, Any]:
    return build_grok_video_chain(payload)


def next_extension_seconds(chain: dict[str, Any]) -> int:
    return next_chain_extend_seconds(chain)


def extension_add_seconds(*, source_sec: int, target_total_sec: int) -> int:
    remaining = int(target_total_sec) - int(source_sec)
    if remaining <= 0:
        return 0
    if remaining < GROK_EXTEND_MIN_SEC:
        return 0
    return min(remaining, GROK_EXTEND_MAX_SEC)


def grok_target_sec(payload: dict[str, Any], *, output_mode: str) -> int:
    if output_mode == "animated" and not _is_scene_video_payload(payload):
        return grok_still_animated_duration(payload)
    raw = payload.get("gen_target_sec")
    if raw not in (None, 0):
        try:
            return int(raw)
        except (TypeError, ValueError):
            pass
    return int(_trim_sec_from_payload(payload))


def remix_target_sec(payload: dict[str, Any]) -> int:
    return int(payload.get("gen_extend_sec") or 0)