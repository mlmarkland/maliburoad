"""Generate unique Guided Remix prompts via xAI Responses API (web + X search)."""

from __future__ import annotations

import re
import uuid
from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import style_prompt_fragment
from app.fan.guided_remix import build_guided_job_plan, get_guided_remix_preset, resolve_guided_scope

XAI_BASE = "https://api.x.ai/v1"
PROMPT_MODEL = "grok-4-fast"
PROMPT_MAX_LEN = 360
PROMPT_TARGET_LEN = 320
_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_VARIATION_SUFFIX_RE = re.compile(r"\s*Variation\s+[a-zA-Z0-9]{6,}\.?\s*$", re.IGNORECASE)


def _api_key() -> str:
    api_key = get_api_key("grok_imagine")
    if not api_key:
        raise ValueError(
            "Grok API key is not configured — add maliburoad-imagine in Secrets Manager"
        )
    return api_key


def _extract_response_text(data: dict[str, Any]) -> str:
    chunks: list[str] = []
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "message":
            for part in item.get("content") or []:
                if isinstance(part, dict) and part.get("type") in {"output_text", "text"}:
                    text = (part.get("text") or "").strip()
                    if text:
                        chunks.append(text)
        elif item.get("type") in {"output_text", "text"}:
            text = (item.get("text") or "").strip()
            if text:
                chunks.append(text)
    if chunks:
        return " ".join(chunks).strip()
    legacy = data.get("output_text")
    if isinstance(legacy, str) and legacy.strip():
        return legacy.strip()
    return ""


def _sanitize_prompt(text: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^['\"]+|['\"]+$", "", cleaned)
    cleaned = _UUID_RE.sub("", cleaned)
    cleaned = _VARIATION_SUFFIX_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"[.\s,;:]+$", "", cleaned).strip()
    if len(cleaned) > PROMPT_MAX_LEN:
        cleaned = cleaned[:PROMPT_MAX_LEN].rsplit(" ", 1)[0].strip()
    return cleaned


def _fallback_prompt(
    preset: dict[str, Any],
    *,
    scope_id: str,
    nonce: str,
) -> str:
    style_id = preset.get("style_id", "")
    style_frag = style_prompt_fragment(style_id) or style_id.replace("_", " ")
    fragment = preset.get("prompt_fragment", "")
    scope = resolve_guided_scope(scope_id)
    scope_hint = (scope or {}).get("label", scope_id)
    del nonce  # uniqueness handled server-side; never surface in fan-facing prompt
    return _sanitize_prompt(f"Malibu Road independent film — {style_frag}. {fragment}. {scope_hint}.")


def _build_instruction(
    preset: dict[str, Any],
    *,
    scope_id: str,
    nonce: str,
    user_text: str | None = None,
) -> str:
    style_id = preset.get("style_id", "")
    style_frag = style_prompt_fragment(style_id) or style_id
    scope = resolve_guided_scope(scope_id) or {}
    plan = build_guided_job_plan(preset["id"], scope_id, decoder_unlocked=True)
    instruction = (
        "Write ONE Grok Imagine video remix prompt for the independent film *Malibu Road* "
        "(2021 psychedelic neo-noir thriller, ~95 min, R-rated, Malibu / MK-Ultra mood).\n\n"
        f"Style card: {preset.get('label')} — {preset.get('description')}\n"
        f"Seed fragment: {preset.get('prompt_fragment')}\n"
        f"Style pack: {style_id} ({style_frag})\n"
        f"Scope: {scope.get('label', scope_id)} · output_mode {plan.get('output_mode')}\n"
        f"Uniqueness nonce (internal only — never include in output): {nonce}\n\n"
        "Use web_search and x_search to gather fresh visual references for this style "
        "(film noir, anime cel shading, VHS, dream logic, etc. as appropriate). "
        "Do not copy prior prompts.\n\n"
        "Output rules:\n"
        f"- Single dense English paragraph, max {PROMPT_TARGET_LEN} characters (hard cap for Grok video edit)\n"
        "- No markdown, quotes, labels, preamble, UUIDs, or metadata\n"
        "- Concrete visuals: lighting, motion, texture, color, camera feel\n"
        "- Spoiler-safe — no plot reveals\n"
        "- Must differ from the seed fragment while staying on-style"
    )
    steer = (user_text or "").strip()
    if steer:
        instruction += (
            f"\n\nUser steer (weave naturally into the prompt — do not quote verbatim as a label): "
            f"{steer}"
        )
    return instruction


def generate_guided_remix_prompt(
    preset_id: str,
    *,
    scope_id: str | None = None,
    nonce: str | None = None,
    user_text: str | None = None,
    decoder_unlocked: bool = False,
) -> dict[str, Any]:
    preset = get_guided_remix_preset(preset_id, decoder_unlocked=decoder_unlocked)
    if not preset:
        raise ValueError(f"Unknown or locked guided remix preset: {preset_id}")

    scope_key = (scope_id or preset.get("default_scope") or "short").strip()
    scope = resolve_guided_scope(scope_key)
    if not scope:
        raise ValueError(f"Unknown guided remix scope: {scope_key}")
    if not scope.get("enabled", True):
        raise ValueError(f"Guided remix scope not available yet: {scope_key}")

    steer = (user_text or "").strip() or None
    if steer and len(steer) > 80:
        raise ValueError("user steer exceeds 80 characters")

    session_nonce = (nonce or "").strip() or uuid.uuid4().hex
    instruction = _build_instruction(
        preset,
        scope_id=scope_key,
        nonce=session_nonce,
        user_text=steer,
    )

    body = {
        "model": PROMPT_MODEL,
        "input": [{"role": "user", "content": instruction}],
        "tools": [{"type": "web_search"}, {"type": "x_search"}],
        "temperature": 0.95,
    }

    try:
        with httpx.Client(timeout=90.0) as client:
            response = client.post(
                f"{XAI_BASE}/responses",
                headers={
                    "Authorization": f"Bearer {_api_key()}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json=body,
            )
        if response.status_code >= 400:
            raise ValueError(f"xAI Responses error ({response.status_code}): {response.text[:300]}")
        data = response.json()
        prompt = _sanitize_prompt(_extract_response_text(data))
        if not prompt or len(prompt) < 24:
            raise ValueError("xAI returned an empty prompt")
        source = "xai"
    except Exception:
        prompt = _fallback_prompt(preset, scope_id=scope_key, nonce=session_nonce)
        if steer:
            prompt = _sanitize_prompt(f"{prompt} {steer}")
        source = "fallback"

    return {
        "preset_id": preset_id,
        "guided_scope": scope_key,
        "user_text": steer,
        "prompt": prompt,
        "prompt_length": len(prompt),
        "max_length": PROMPT_MAX_LEN,
        "nonce": session_nonce,
        "source": source,
        "style_id": preset.get("style_id"),
    }