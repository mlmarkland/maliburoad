"""Grok 4.5 (xAI) client for agent curation — reuses maliburoad-imagine secret."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import httpx

from app.gen.adapters import get_api_key

logger = logging.getLogger(__name__)

XAI_BASE = "https://api.x.ai/v1"
# Grok 4.5 family — env override; fall through known ids if one 404s
DEFAULT_TEXT_MODEL = os.environ.get("AGENT_CURATION_GROK_MODEL", "grok-4")
FALLBACK_TEXT_MODELS = ("grok-4", "grok-4-latest", "grok-4-fast", "grok-3")



def _api_key() -> str | None:
    return get_api_key("grok_imagine") or os.environ.get("XAI_API_KEY") or os.environ.get("GROK_API_KEY")


def grok_available() -> bool:
    return bool(_api_key())


def _extract_text(data: dict[str, Any]) -> str:
    chunks: list[str] = []
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "message":
            for part in item.get("content") or []:
                if isinstance(part, dict) and part.get("type") in {"output_text", "text"}:
                    t = (part.get("text") or "").strip()
                    if t:
                        chunks.append(t)
        elif item.get("type") in {"output_text", "text"}:
            t = (item.get("text") or "").strip()
            if t:
                chunks.append(t)
    if chunks:
        return " ".join(chunks).strip()
    if isinstance(data.get("output_text"), str):
        return data["output_text"].strip()
    # chat completions shape
    try:
        return (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        return ""


def grok_text(
    system: str,
    user: str,
    *,
    model: str | None = None,
    max_tokens: int = 400,
    temperature: float = 0.7,
) -> str | None:
    """Call xAI Grok text. Returns None if unavailable or error (caller falls back)."""
    key = _api_key()
    if not key:
        return None
    models = [model or DEFAULT_TEXT_MODEL, *FALLBACK_TEXT_MODELS]
    seen: set[str] = set()
    for m in models:
        if m in seen:
            continue
        seen.add(m)
        try:
            # Prefer Responses API (same as remix_prompt)
            body = {
                "model": m,
                "input": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }
            with httpx.Client(timeout=90.0) as client:
                r = client.post(
                    f"{XAI_BASE}/responses",
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    json=body,
                )
                if r.status_code >= 400:
                    # try chat completions
                    r2 = client.post(
                        f"{XAI_BASE}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": m,
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": user},
                            ],
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )
                    if r2.status_code >= 400:
                        logger.warning("Grok %s failed: %s %s", m, r.status_code, r.text[:200])
                        continue
                    text = _extract_text(r2.json())
                else:
                    text = _extract_text(r.json())
            if text and len(text) >= 8:
                return text.strip()
        except Exception:
            logger.exception("Grok call failed model=%s", m)
            continue
    return None


def grok_json(
    system: str,
    user: str,
    *,
    model: str | None = None,
) -> dict[str, Any] | list[Any] | None:
    raw = grok_text(
        system + "\nRespond with valid JSON only. No markdown fences.",
        user,
        model=model,
        max_tokens=600,
        temperature=0.4,
    )
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # try extract first { ... }
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None
