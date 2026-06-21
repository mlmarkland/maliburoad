"""Structured logging helpers for Grok Imagine video chain orchestration."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _chain_input_sec(chain: dict[str, Any]) -> int:
    return int(chain.get("current_sec") or chain.get("edit_sec") or 0)


def _file_id_hint(file_id: str | None) -> str | None:
    if not file_id:
        return None
    text = str(file_id)
    if len(text) <= 12:
        return text
    return f"{text[:8]}…{text[-4:]}"


def chain_snapshot(
    chain: dict[str, Any] | None,
    *,
    fan_job_id: str | None = None,
    request_id: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Redacted chain fields safe for CloudWatch (no prompts, URLs, or secrets)."""
    chain = chain or {}
    snap: dict[str, Any] = {
        "fan_job_id": fan_job_id,
        "request_id": request_id or chain.get("last_request_id"),
        "mode": chain.get("mode"),
        "phase": chain.get("phase"),
        "planned_calls": chain.get("planned_calls"),
        "api_calls_used": chain.get("api_calls_used"),
        "extend_hops_used": chain.get("extend_hops_used"),
        "input_sec": _chain_input_sec(chain) if chain else None,
        "staged_input_sec": chain.get("staged_input_sec"),
        "current_sec": chain.get("current_sec"),
        "edit_sec": chain.get("edit_sec"),
        "extend_add_sec": chain.get("extend_add_sec"),
        "extend_added_sec": chain.get("extend_added_sec"),
        "target_output_sec": chain.get("target_output_sec"),
        "staged_edit_key": chain.get("staged_edit_key"),
        "staged_file_id": _file_id_hint(chain.get("staged_edit_file_id")),
        "prompt_len": len(str(chain.get("prompt") or "")),
    }
    for key, value in extra.items():
        if value is not None:
            snap[key] = value
    return {key: value for key, value in snap.items() if value is not None}


def log_grok_chain(
    event: str,
    *,
    level: int = logging.INFO,
    fan_job_id: str | None = None,
    chain: dict[str, Any] | None = None,
    request_id: str | None = None,
    **extra: Any,
) -> None:
    snap = chain_snapshot(chain, fan_job_id=fan_job_id, request_id=request_id, **extra)
    parts = [f"grok_chain.{event}"] + [f"{key}={value}" for key, value in snap.items()]
    logger.log(level, " ".join(parts))


def log_grok_api(
    event: str,
    *,
    level: int = logging.INFO,
    **extra: Any,
) -> None:
    """Low-level xAI HTTP events (no prompts, URLs, or secrets)."""
    safe: dict[str, Any] = {}
    for key, value in extra.items():
        if value is None:
            continue
        if key == "file_id":
            safe[key] = _file_id_hint(str(value))
        elif key == "request_id":
            text = str(value)
            safe[key] = text if len(text) <= 16 else f"{text[:12]}…"
        elif key in {"error", "detail", "xai_message"}:
            safe[key] = str(value)[:240]
        else:
            safe[key] = value
    parts = [f"grok_api.{event}"] + [f"{key}={value}" for key, value in safe.items()]
    logger.log(level, " ".join(parts))