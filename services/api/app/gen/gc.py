"""Garbage collection / timeouts for external generative adapter polling."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from app.fan.jobs import FanJobStatus, _save
from app.gen.clients.common import build_prompt

INGEST_BASE_SEC: dict[str, int] = {
    "still": 420,
    "onesheet": 480,
    "scene": 720,
    "trailer": 600,
    "film": 1800,
}

MIN_EXTERNAL_TIMEOUT_SEC = 300
MAX_EXTERNAL_TIMEOUT_SEC = 7200


def _prompt_for_item(item: dict[str, Any]) -> str:
    payload = item.get("external_payload") or item
    try:
        return build_prompt(payload)
    except Exception:
        return (item.get("user_text") or "").strip()


def _planned_grok_hops(item: dict[str, Any]) -> int:
    if item.get("gen_adapter") != "grok_imagine":
        return 0
    output_mode = item.get("output_mode") or "animated"
    if output_mode not in {"animated", "long_remix"}:
        return 0
    from app.gen.clients.grok_imagine import plan_grok_video_chain

    payload = dict(item.get("external_payload") or item)
    payload.setdefault("gen_extend_sec", item.get("gen_extend_sec"))
    payload.setdefault("gen_target_sec", item.get("gen_target_sec"))
    payload.setdefault("duration_sec", item.get("duration_sec"))
    return int(plan_grok_video_chain(payload).get("planned_calls") or 1)


def _extension_hops(item: dict[str, Any]) -> int:
    grok_hops = _planned_grok_hops(item)
    if grok_hops:
        return max(0, grok_hops - 1)
    output_mode = item.get("output_mode") or "animated"
    if output_mode != "long_remix":
        return 0
    chain = item.get("grok_chain") or item.get("kling_chain") or {}
    target_sec = float(chain.get("target_sec") or item.get("duration_sec") or 15)
    return max(1, math.ceil(target_sec / 15))


def compute_external_timeout_sec(item: dict[str, Any]) -> int:
    """Timeout window for provider polling (not client HTTP) based on ingest, slice, prompt, and remix chain."""
    source_type = (item.get("source_type") or "still").lower()
    output_mode = item.get("output_mode") or "animated"
    ingest_base = INGEST_BASE_SEC.get(source_type, 600)

    if output_mode == "long_remix":
        mode_factor = 2.0
    elif output_mode == "animated":
        mode_factor = 1.0
    else:
        mode_factor = 1.0

    duration_sec = float(item.get("duration_sec") or 0)
    slice_bonus = min(900, int(duration_sec * 4))

    prompt = _prompt_for_item(item)
    prompt_bonus = min(240, len(prompt) // 2)

    planned = _planned_grok_hops(item) or (_extension_hops(item) + 1)
    chain_bonus = max(0, planned - 1) * 540

    adapter = item.get("gen_adapter") or ""
    adapter_bonus = 0
    if adapter in {"grok_imagine", "kling"} and output_mode in {"animated", "long_remix"}:
        adapter_bonus = 180

    total = int((ingest_base + slice_bonus + prompt_bonus + chain_bonus + adapter_bonus) * mode_factor)
    return max(MIN_EXTERNAL_TIMEOUT_SEC, min(total, MAX_EXTERNAL_TIMEOUT_SEC))


def apply_external_gc_deadline(item: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    timeout_sec = compute_external_timeout_sec(item)
    item["external_timeout_sec"] = timeout_sec
    item["external_started_at"] = now.isoformat()
    item["external_deadline_at"] = (now + timedelta(seconds=timeout_sec)).isoformat()
    return item


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def external_job_timed_out(item: dict[str, Any], *, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    deadline = _parse_iso(item.get("external_deadline_at"))
    if deadline:
        return now >= deadline
    started = _parse_iso(item.get("external_started_at"))
    timeout_sec = int(item.get("external_timeout_sec") or 0)
    if started and timeout_sec > 0:
        return now >= started + timedelta(seconds=timeout_sec)
    return False


def fail_external_job_gc(item: dict[str, Any]) -> dict[str, Any]:
    timeout_sec = int(item.get("external_timeout_sec") or compute_external_timeout_sec(item))
    adapter = item.get("gen_adapter") or "gen adapter"
    if adapter == "grok_imagine":
        item["message"] = "Grok Imagine took too long — try a shorter clip or simpler style."
    else:
        source_type = item.get("source_type") or "still"
        output_mode = item.get("output_mode") or "animated"
        item["message"] = (
            f"{adapter} timed out after {timeout_sec}s "
            f"(ingest: {source_type}, mode: {output_mode}). "
            "Stopped polling — try a shorter slice, simpler prompt, or 480p."
        )
    item["status"] = FanJobStatus.FAILED.value
    item.pop("grok_chain", None)
    item.pop("kling_chain", None)
    _save(item)
    return item