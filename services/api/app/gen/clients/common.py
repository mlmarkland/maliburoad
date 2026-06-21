"""Shared helpers for gen adapter HTTP clients."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.worker import presigned_preview_url


def webhook_url(adapter_id: str, fan_job_id: str) -> str:
    base = (settings.api_public_url or settings.canonical_url).rstrip("/")
    return f"{base}/gen/webhook/{adapter_id}?fan_job_id={fan_job_id}"


@lru_cache
def _load_style_prompts() -> dict[str, str]:
    path = Path(__file__).resolve().parents[3] / "data" / "gen_style_prompts.json"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    styles = data.get("styles") or {}
    return {str(key): str(value) for key, value in styles.items()}


def style_prompt_fragment(style_id: str | None) -> str | None:
    if not style_id:
        return None
    return _load_style_prompts().get(style_id)


GROK_VIDEO_PROMPT_MAX = 380


def cap_grok_prompt(text: str, *, max_len: int = GROK_VIDEO_PROMPT_MAX) -> str:
    cleaned = " ".join((text or "").split()).strip()
    if len(cleaned) <= max_len:
        return cleaned
    truncated = cleaned[:max_len].rsplit(" ", 1)[0].strip()
    return truncated or cleaned[:max_len].strip()


def _is_grok_video_edit(payload: dict[str, Any]) -> bool:
    return (
        payload.get("output_mode") in {"animated", "long_remix"}
        and payload.get("source_type") in {"scene", "trailer", "film"}
        and bool(payload.get("start_tc") or payload.get("input_video_url"))
    )


def _fidelity_remix_prompt(core: str) -> str:
    prefix = (
        "Reimagine this existing Malibu Road clip — keep subjects, framing, blocking, "
        "and motion recognizable. Apply: "
    )
    return cap_grok_prompt(f"{prefix}{core}")


def build_character_consistency_block(refs: list[dict[str, Any]] | None) -> str:
    from app.fan.character_refs import build_character_consistency_block as _block

    return _block(refs or [])


def _with_character_block(base: str, payload: dict[str, Any]) -> str:
    char_block = build_character_consistency_block(payload.get("character_refs"))
    if char_block:
        return cap_grok_prompt(f"{base} {char_block}")
    return cap_grok_prompt(base)


def build_prompt(payload: dict[str, Any]) -> str:
    """Compose adapter prompt text. style_id is always woven in when known (not a Grok API field)."""
    workflow = (payload.get("workflow") or "").strip()
    guided_prompt = (payload.get("guided_prompt") or "").strip()
    remix_prompt = (payload.get("remix_prompt") or "").strip()
    user_text = (payload.get("user_text") or "").strip()
    output_mode = (payload.get("output_mode") or "static").replace("_", " ")

    if workflow == "guided" or guided_prompt or remix_prompt:
        prompt = user_text or guided_prompt or remix_prompt
        return cap_grok_prompt(prompt)

    style_id = (payload.get("style_id") or "").strip()
    style_frag = style_prompt_fragment(style_id)

    if _is_grok_video_edit(payload) and user_text:
        core = f"{style_frag}. {user_text}" if style_frag else user_text
        return _with_character_block(_fidelity_remix_prompt(core), payload)

    if user_text and style_frag:
        return _with_character_block(
            f"Malibu Road independent film — {style_frag}. {user_text}",
            payload,
        )
    if user_text and style_id:
        return _with_character_block(f"Malibu Road · {style_id} style — {user_text}", payload)
    if user_text:
        return _with_character_block(user_text, payload)
    if style_frag:
        return _with_character_block(f"Malibu Road · {style_frag} · {output_mode}", payload)
    if style_id:
        return _with_character_block(f"Malibu Road · {style_id} · {output_mode}", payload)
    return _with_character_block(f"Malibu Road · {output_mode}", payload)


GROK_ASPECT_RATIOS = frozenset({"1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"})


def map_aspect(aspect: str) -> str:
    """Map Studio aspect to xAI Grok /videos/generations aspect_ratio.

    Grok accepts only 1:1, 16:9, 9:16, 4:3, 3:4, 3:2, 2:3 — not 21:9 or 2.39:1.
    Cinemascope (2.39:1) maps to 16:9 (widest supported landscape). Edits/extensions
    inherit aspect from the input mezzanine slice.
    """
    if aspect in GROK_ASPECT_RATIOS:
        return aspect
    if aspect in {"2.39:1", "2.35:1", "cinemascope", "21:9"}:
        return "16:9"
    if aspect == "4:5":
        return "3:4"
    return "9:16"


def map_grok_resolution(resolution: str | None) -> str:
    allowed = {"720p", "480p"}
    if resolution in allowed:
        return resolution
    return "720p"


def map_kling_aspect(aspect: str) -> str:
    allowed = {"16:9", "9:16", "1:1"}
    if aspect in allowed:
        return aspect
    if aspect in {"2.39:1", "2.35:1", "21:9", "4:5", "4:3", "3:4"}:
        return "16:9"
    return "16:9"


def map_runway_ratio(aspect: str) -> str:
    mapping = {
        "9:16": "720:1280",
        "16:9": "1280:720",
        "1:1": "960:960",
        "4:5": "1080:1350",
        "4:3": "1280:960",
    }
    return mapping.get(aspect, "720:1280")


def presign_creative_source(source_key: str, *, expires_in: int = 86_400) -> str:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.creative_source_bucket, "Key": source_key},
        ExpiresIn=expires_in,
    )


def resolve_image_url(payload: dict[str, Any]) -> str:
    if payload.get("preview_url"):
        return payload["preview_url"]
    key = payload.get("preview_source_key")
    if key:
        return presign_creative_source(key)
    raise ValueError("No image source URL available for animated generation")


def clip_duration_sec(payload: dict[str, Any], *, default: int = 5, cap: int | None = 10) -> int:
    raw = payload.get("duration_sec")
    try:
        duration = int(float(raw)) if raw is not None else default
    except (TypeError, ValueError):
        duration = default
    duration = max(3, duration)
    if cap is not None:
        duration = min(duration, cap)
    return duration