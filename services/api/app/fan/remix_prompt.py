"""Shared LLM prompt engineering for Guided and Advanced Grok video remix."""

from __future__ import annotations

import re
import uuid
from typing import Any

import httpx

from app.fan.catalog import get_template
from app.fan.guided_remix import (
    build_guided_job_plan,
    get_guided_remix_bucket,
    get_guided_remix_preset,
    resolve_guided_scope,
)
from app.gen.adapters import get_api_key
from app.gen.clients.common import style_prompt_fragment

XAI_BASE = "https://api.x.ai/v1"
PROMPT_MODEL = "grok-4-fast"
PROMPT_MAX_LEN = 360
PROMPT_TARGET_LEN = 320
REMIX_LLM_MIN_USER_CHARS = 30

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_VARIATION_SUFFIX_RE = re.compile(r"\s*Variation\s+[a-zA-Z0-9]{6,}\.?\s*$", re.IGNORECASE)

_DEFAULT_BUCKET_MODIFIER = (
    "Emphasize cinematic visual cohesion, lighting, and mood appropriate to the chosen style."
)

_STYLE_BUCKET_MODIFIERS: dict[str, str] = {
    "psychedelic": "Lean into dreamlike, distorted, or hallucinatory visual logic while staying coherent.",
    "neo_noir": "Strongly emphasize emotional atmosphere and psychological tone.",
    "meme": "Allow more unconventional or bold visual approaches.",
    "classic": "Emphasize strong visual style, texture, and aesthetic cohesion.",
    "noir": "Strongly emphasize emotional atmosphere and psychological tone.",
    "neon": "Focus heavily on color palette, lighting quality, and mood through light.",
    "typewriter": "Shape the prompt around a specific storytelling viewpoint or camera voice.",
    "raw": "Prioritize deliberate camera framing, composition, and spatial storytelling.",
    "captioned": "Prioritize deliberate camera framing, composition, and spatial storytelling.",
    "vertical": "Emphasize strong visual style, texture, and aesthetic cohesion.",
}


def needs_remix_llm(fields: dict[str, Any]) -> bool:
    if fields.get("gen_adapter") not in {None, "grok_imagine"}:
        return False
    if fields.get("output_mode") not in {"animated", "long_remix"}:
        return False
    if fields.get("source_type") not in {"scene", "trailer", "film"}:
        return False
    user = (fields.get("user_text") or "").strip()
    return len(user) < REMIX_LLM_MIN_USER_CHARS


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


def sanitize_remix_prompt(text: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^['\"]+|['\"]+$", "", cleaned)
    cleaned = _UUID_RE.sub("", cleaned)
    cleaned = _VARIATION_SUFFIX_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"[.\s,;:]+$", "", cleaned).strip()
    if len(cleaned) > PROMPT_MAX_LEN:
        cleaned = cleaned[:PROMPT_MAX_LEN].rsplit(" ", 1)[0].strip()
    return cleaned


def bucket_modifier_for_preset(preset: dict[str, Any]) -> str:
    bucket_id = preset.get("bucket_id")
    if not bucket_id:
        return _DEFAULT_BUCKET_MODIFIER
    bucket = get_guided_remix_bucket(bucket_id)
    if not bucket:
        return _DEFAULT_BUCKET_MODIFIER
    return (bucket.get("prompt_modifier") or bucket.get("description") or _DEFAULT_BUCKET_MODIFIER).strip()


def bucket_modifier_for_style(style_id: str | None) -> str:
    if not style_id:
        return _DEFAULT_BUCKET_MODIFIER
    return _STYLE_BUCKET_MODIFIERS.get(style_id, _DEFAULT_BUCKET_MODIFIER)


def build_remix_system_prompt(*, bucket_modifier: str, has_steer: bool) -> str:
    steer_rules = (
        "Prioritize the user's creative text input as the core narrative or visual idea. "
        "Weave the chosen style preset and bucket modifier in naturally and elegantly — "
        "never force preset labels or bucket names into the output."
        if has_steer
        else "The chosen style preset and bucket modifier lead the creative direction. "
        "Use the seed fragment as inspiration, not a script to copy. "
        "No user creative direction was provided."
    )
    return (
        "You are an expert cinematic prompt engineer for Grok Imagine video remix generation.\n\n"
        "Film context: *Malibu Road* — independent psychedelic neo-noir thriller (2021, R, ~95 min). "
        "You are writing a remix prompt for an EXISTING trimmed scene clip (video edit API), "
        "not a text-to-video shot from scratch.\n\n"
        f"Bucket emphasis: {bucket_modifier}\n\n"
        f"Creative priority: {steer_rules}\n\n"
        "Rules:\n"
        "- Output ONLY the final video remix prompt — no preamble, labels, or explanation\n"
        "- Never mention preset names, bucket names, style IDs, or template names\n"
        "- PRESERVE recognizable subjects, composition, blocking, and motion from the source clip\n"
        "- Describe stylistic changes to APPLY (lighting, color, texture, mood, camera treatment) — "
        "do not replace the scene with unrelated footage\n"
        "- Cinematic, atmospheric, high production value; concrete lighting, color, texture, camera motion\n"
        "- Spoiler-safe — no plot reveals\n"
        "- Add subtle creative variation so every generation feels fresh and unique\n"
        f"- Single dense English paragraph, 90–160 words, max {PROMPT_TARGET_LEN} characters "
        "(hard cap for Grok video edit)\n"
        "- No markdown, quotes, UUIDs, or metadata"
    )


def _build_user_message(
    *,
    label: str,
    description: str,
    bucket_label: str,
    style_id: str,
    style_frag: str,
    prompt_fragment: str,
    scope_label: str,
    trim_sec: float,
    output_mode: str,
    user_text: str | None,
    nonce: str,
) -> str:
    steer = (user_text or "").strip()
    lines = [
        f"Bucket: {bucket_label}",
        f"Preset: {label} — {description}",
        f"Seed fragment: {prompt_fragment}",
        f"Style pack: {style_id} ({style_frag})",
        f"Scope: {scope_label} · trim ~{trim_sec}s · output_mode {output_mode}",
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
    *,
    label: str,
    style_id: str,
    prompt_fragment: str,
    scope_hint: str,
    user_text: str | None,
) -> str:
    style_frag = style_prompt_fragment(style_id) or style_id.replace("_", " ")
    steer = (user_text or "").strip()
    if steer:
        base = (
            f"Reimagine this Malibu Road clip preserving subjects and motion — {steer}. "
            f"Apply {style_frag} styling with {prompt_fragment}. {scope_hint}."
        )
    else:
        base = (
            f"Reimagine this Malibu Road clip preserving subjects and motion — "
            f"apply {style_frag} with {prompt_fragment}. {scope_hint}."
        )
    return sanitize_remix_prompt(base)


def _call_xai_remix_prompt(body: dict[str, Any]) -> str:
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
    prompt = sanitize_remix_prompt(_extract_response_text(response.json()))
    if not prompt or len(prompt) < 24:
        raise ValueError("xAI returned an empty prompt")
    return prompt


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

    return _generate_remix_prompt(
        label=preset.get("label", preset_id),
        description=preset.get("description", ""),
        bucket_label=(get_guided_remix_bucket(preset.get("bucket_id", "")) or {}).get(
            "label", preset.get("bucket_id", "unknown")
        ),
        bucket_modifier=bucket_modifier_for_preset(preset),
        style_id=preset.get("style_id", "psychedelic"),
        prompt_fragment=preset.get("prompt_fragment", ""),
        scope_key=scope_key,
        scope_label=scope.get("label", scope_key),
        trim_sec=float(build_guided_job_plan(preset_id, scope_key, decoder_unlocked=True).get("default_trim_sec", 6)),
        output_mode=build_guided_job_plan(preset_id, scope_key, decoder_unlocked=True).get("output_mode", "animated"),
        user_text=steer,
        nonce=nonce,
        preset_id=preset_id,
    )


def generate_advanced_remix_prompt(
    *,
    template_id: str,
    style_id: str,
    output_mode: str,
    trim_sec: float,
    user_text: str | None = None,
    nonce: str | None = None,
) -> dict[str, Any]:
    template = get_template(template_id)
    if not template:
        raise ValueError(f"Unknown template: {template_id}")
    styles = {s["id"]: s for s in template.get("styles", [])}
    style = styles.get(style_id)
    if not style:
        raise ValueError(f"Invalid style_id for template {template_id}")

    style_frag = style_prompt_fragment(style_id) or style_id
    scope_label = "Advanced scene remix"
    return _generate_remix_prompt(
        label=style.get("name", style_id),
        description=template.get("description", ""),
        bucket_label=style.get("name", style_id),
        bucket_modifier=bucket_modifier_for_style(style_id),
        style_id=style_id,
        prompt_fragment=style_frag,
        scope_key="advanced",
        scope_label=scope_label,
        trim_sec=trim_sec,
        output_mode=output_mode,
        user_text=(user_text or "").strip() or None,
        nonce=nonce,
        template_id=template_id,
    )


def _generate_remix_prompt(
    *,
    label: str,
    description: str,
    bucket_label: str,
    bucket_modifier: str,
    style_id: str,
    prompt_fragment: str,
    scope_key: str,
    scope_label: str,
    trim_sec: float,
    output_mode: str,
    user_text: str | None,
    nonce: str | None,
    preset_id: str | None = None,
    template_id: str | None = None,
) -> dict[str, Any]:
    session_nonce = (nonce or "").strip() or uuid.uuid4().hex
    steer = (user_text or "").strip() or None
    style_frag = style_prompt_fragment(style_id) or style_id
    body = {
        "model": PROMPT_MODEL,
        "instructions": build_remix_system_prompt(
            bucket_modifier=bucket_modifier,
            has_steer=bool(steer),
        ),
        "input": [
            {
                "role": "user",
                "content": _build_user_message(
                    label=label,
                    description=description,
                    bucket_label=bucket_label,
                    style_id=style_id,
                    style_frag=style_frag,
                    prompt_fragment=prompt_fragment,
                    scope_label=scope_label,
                    trim_sec=trim_sec,
                    output_mode=output_mode,
                    user_text=steer,
                    nonce=session_nonce,
                ),
            }
        ],
        "tools": [{"type": "web_search"}, {"type": "x_search"}],
        "temperature": 0.95,
    }

    try:
        prompt = _call_xai_remix_prompt(body)
        source = "xai"
    except Exception:
        prompt = _fallback_prompt(
            label=label,
            style_id=style_id,
            prompt_fragment=prompt_fragment,
            scope_hint=scope_label,
            user_text=steer,
        )
        source = "fallback"

    result: dict[str, Any] = {
        "prompt": prompt,
        "prompt_length": len(prompt),
        "max_length": PROMPT_MAX_LEN,
        "nonce": session_nonce,
        "source": source,
        "style_id": style_id,
        "guided_scope": scope_key,
        "user_text": steer,
    }
    if preset_id:
        result["preset_id"] = preset_id
    if template_id:
        result["template_id"] = template_id
    return result


def enrich_custom_remix_prompt(fields: dict[str, Any]) -> dict[str, Any]:
    """Generate LLM remix prompt for Advanced jobs with empty/minimal user text."""
    trim_sec = float(fields.get("duration_sec") or 6)
    result = generate_advanced_remix_prompt(
        template_id=str(fields.get("template_id") or ""),
        style_id=str(fields.get("style_id") or ""),
        output_mode=str(fields.get("output_mode") or "animated"),
        trim_sec=trim_sec,
        user_text=fields.get("user_text"),
    )
    remix_prompt = result["prompt"]
    steer = (fields.get("user_text") or "").strip()
    if steer:
        combined = f"{remix_prompt}. {steer}"
        if len(combined) > 380:
            combined = remix_prompt
        fields["user_text"] = combined
    else:
        fields["user_text"] = remix_prompt
    fields["remix_prompt"] = remix_prompt
    fields["remix_prompt_source"] = result["source"]
    return fields