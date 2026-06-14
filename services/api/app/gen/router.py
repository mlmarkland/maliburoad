"""Gen adapter routing, fallback chain, and external job dispatch (PR-11h)."""

from __future__ import annotations

import uuid
from typing import Any

from app.gen.adapters import (
    ADAPTER_IDS,
    _load_capabilities,
    audio_retain_supported,
    gen_mode,
    secret_configured,
)

EXTERNAL_OUTPUT_MODES = frozenset({"animated", "short_video", "long_remix"})


def needs_external_gen(output_mode: str | None) -> bool:
    return (output_mode or "static") in EXTERNAL_OUTPUT_MODES


def pick_adapter(preferred: str | None = None) -> str:
    caps = _load_capabilities()
    chain = caps.get("fallback_chain") or list(ADAPTER_IDS)
    mode = gen_mode()

    if preferred and preferred in ADAPTER_IDS:
        if mode == "stub" or secret_configured(preferred):
            return preferred

    for adapter_id in chain:
        if adapter_id in ADAPTER_IDS and (mode == "stub" or secret_configured(adapter_id)):
            return adapter_id

    if mode == "stub" and chain:
        return chain[0]

    raise ValueError("No generative adapter configured — add API keys in ops Integrations")


def audio_retain_warning(adapter_id: str, audio_mode: str | None) -> str | None:
    if (audio_mode or "retain_if_supported") != "retain_if_supported":
        return None
    if audio_retain_supported(adapter_id):
        return None
    caps = _load_capabilities()
    label = caps.get("adapters", {}).get(adapter_id, {}).get("label", adapter_id)
    return f"{label} cannot retain original audio — using adapter default."


def public_capabilities() -> dict[str, Any]:
    caps = _load_capabilities()
    adapters = []
    for adapter_id in ADAPTER_IDS:
        info = caps.get("adapters", {}).get(adapter_id, {})
        retain = info.get("audio_retain", False)
        adapters.append(
            {
                "id": adapter_id,
                "label": info.get("label", adapter_id),
                "audio_retain": retain,
                "audio_retain_supported": audio_retain_supported(adapter_id),
                "max_duration_sec": info.get("max_duration_sec"),
            }
        )
    return {
        "gen_mode": gen_mode(),
        "fallback_chain": caps.get("fallback_chain", []),
        "adapters": adapters,
        "external_output_modes": sorted(EXTERNAL_OUTPUT_MODES),
    }


def dispatch_external_job(item: dict[str, Any]) -> dict[str, Any]:
    from app.gen.webhooks import build_stub_output, complete_external_job

    adapter_id = pick_adapter(item.get("gen_adapter"))
    item["gen_adapter"] = adapter_id
    item["external_job_id"] = f"{adapter_id}-{uuid.uuid4().hex[:12]}"

    warning = audio_retain_warning(adapter_id, item.get("audio_mode"))

    if gen_mode() == "stub":
        output_bytes, content_type, ext, output_type = build_stub_output(item, adapter_id)
        item = complete_external_job(
            item,
            output_bytes,
            content_type=content_type,
            ext=ext,
            output_type=output_type,
        )
        base_msg = item.get("message") or "Fan output ready — watermarked and shareable."
        if warning:
            item["message"] = f"{base_msg} {warning}".strip()
        return item

    item["status"] = "queued_external"
    item["message"] = (
        f"Queued on {adapter_id} — webhook will deliver the watermarked output."
    )
    if warning:
        item["message"] = f"{item['message']} {warning}"
    return item