"""Generate unique Guided Remix prompts via xAI Responses API (web + X search)."""

from __future__ import annotations

import re
import uuid
from typing import Any

import httpx

from app.gen.adapters import get_api_key
from app.gen.clients.common import style_prompt_fragment
from app.fan.guided_remix import (
    build_guided_job_plan,
    get_guided_remix_bucket,
    get_guided_remix_preset,
    resolve_guided_scope,
)

XAI_BASE = "https://api.x.ai/v1"
PROMPT_MODEL = "grok-4-fast"
PROMPT_MAX_LEN = 360
PROMPT_TARGET_LEN = 320
_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_VARIATION_SUFFIX_RE = re.compile(r"\s*Variation\s+[a-zA-Z0-9]{6,}\.?\s*$", re.IGNORECASE)

_DEFAULT_BUCKET_MODIFIER = (
    "Emphasize cinematic visual cohesion, lighting, and mood appropriate to the chosen style."
)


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


def _bucket_modifier(preset: dict[str, Any]) -> str:
    bucket_id = preset.get("bucket_id")
    if not bucket_id:
        return _DEFAULT_BUCKET_MODIFIER
    bucket = get_guided_remix_bucket(bucket_id)
    if not bucket:
        return _DEFAULT_BUCKET_MODIFIER
    return (bucket.get("prompt_modifier") or bucket.get("description") or _DEFAULT_BUCKET_MODIFIER).strip()


def _build_system_prompt(*, bucket_modifier: str, has_steer: bool) -> str:
    steer_rules = (
        "The user's creative direction is the primary subject and narrative intent. "
        "Weave the chosen style preset and bucket modifier in naturally as a stylistic envelope — "
        "never force preset labels or bucket names into the output."
        if has_steer
        else "The chosen style preset and bucket modifier lead the creative direction. "
        "Use the seed fragment as inspiration, not a script to copy. "
        "No user creative direction was provided."
    )
    return (
        "You are an expert cinematic prompt engineer for Grok Imagine video remix generation.\n\n"
        "Film context: *Malibu Road* — independent psychedelic neo-noir thriller (2021, R, ~95 min), "
        "Malibu / MK-Ultra mood. You are writing a remix prompt for an existing trimmed scene clip, "
        "not a text-to-video shot from scratch.\n\n"
        f"Bucket emphasis: {bucket_modifier}\n\n"
        f"Creative priority: {steer_rules}\n\n"
        "Rules:\n"
        "- Output ONLY the final video remix prompt — no preamble, labels, or explanation\n"
        "- Never mention preset names, bucket names, or style pack IDs in the output\n"
        "- Cinematic, atmospheric, high production value; concrete lighting, color, texture, camera motion\n"
        "- Spoiler-safe — no plot reveals\n"
        "- Add subtle variation so each generation feels fresh\n"
        f"- Single dense English paragraph, max {PROMPT_TARGET_LEN} characters "
        "(hard cap for Grok video edit)\n"
        "- No markdown, quotes, UUIDs, or metadata"
    )


def _build_user_message(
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
    bucket = get_guided_remix_bucket(preset.get("bucket_id", "")) or {}
    steer = (user_text or "").strip()
    trim_sec = plan.get("default_trim_sec", 6)

    lines = [
        f"Bucket: {bucket.get('label') or preset.get('bucket_id', 'unknown')}",
        f"Preset: {preset.get('label')} — {preset.get('description', '')}",
        f"Seed fragment: {preset.get('prompt_fragment', '')}",
        f"Style pack: {style_id} ({style_frag})",
        (
            f"Scope: {scope.get('label', scope_id)} · trim ~{trim_sec}s · "
            f"output_mode {plan.get('output_mode')}"
        ),
        (
            f"User creative direction: {steer}"
            if steer
            else "User creative direction: (none — style preset and bucket lead)"
        ),
        f"Uniqueness nonce (internal only — never include in output): {nonce}",
        "",
        "Use web_search and x_search to gather fresh visual references for this style. "
        "Do not copy prior prompts or repeat the seed fragment verbatim.",
    ]
    return "\n".join(lines)


def _fallback_prompt(
    preset: dict[str, Any],
    *,
    scope_id: str,
    nonce: str,
    user_text: str | None = None,
) -> str:
    style_id = preset.get("style_id", "")
    style_frag = style_prompt_fragment(style_id) or style_id.replace("_", " ")
    fragment = preset.get("prompt_fragment", "")
    scope = resolve_guided_scope(scope_id)
    scope_hint = (scope or {}).get("label", scope_id)
    steer = (user_text or "").strip()
    del nonce
    if steer:
        base = (
            f"Malibu Road independent film — {steer}. "
            f"{style_frag} styling with {fragment}. {scope_hint}."
        )
    else:
        base = f"Malibu Road independent film — {style_frag}. {fragment}. {scope_hint}."
    return _sanitize_prompt(base)


def _build_request_body(
    preset: dict[str, Any],
    *,
    scope_id: str,
    nonce: str,
    user_text: str | None = None,
) -> dict[str, Any]:
    steer = (user_text or "").strip() or None
    bucket_modifier = _bucket_modifier(preset)
    return {
        "model": PROMPT_MODEL,
        "instructions": _build_system_prompt(bucket_modifier=bucket_modifier, has_steer=bool(steer)),
        "input": [
            {
                "role": "user",
                "content": _build_user_message(
                    preset,
                    scope_id=scope_id,
                    nonce=nonce,
                    user_text=steer,
                ),
            }
        ],
        "tools": [{"type": "web_search"}, {"type": "x_search"}],
        "temperature": 0.95,
    }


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
    body = _build_request_body(
        preset,
        scope_id=scope_key,
        nonce=session_nonce,
        user_text=steer,
    )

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
        prompt = _fallback_prompt(
            preset,
            scope_id=scope_key,
            nonce=session_nonce,
            user_text=steer,
        )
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