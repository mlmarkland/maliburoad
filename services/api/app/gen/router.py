"""Gen adapter routing, fallback chain, and external job dispatch (PR-11h)."""

from __future__ import annotations

import uuid
from typing import Any

from app.fan.jobs import FanJobStatus
from app.gen.adapters import (
    ADAPTER_IDS,
    _load_capabilities,
    audio_retain_supported,
    gen_mode,
    secret_configured,
)

EXTERNAL_OUTPUT_MODES = frozenset({"animated", "long_remix"})


def needs_external_gen(item_or_mode: str | dict | None) -> bool:
    if isinstance(item_or_mode, dict):
        output_mode = item_or_mode.get("output_mode")
        return (output_mode or "static") in EXTERNAL_OUTPUT_MODES or bool(
            output_mode == "static"
            and item_or_mode.get("gen_adapter")
            and (item_or_mode.get("source_type") or "") in {"still", "onesheet"}
        )
    output_mode = item_or_mode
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


def build_external_job_payload(item: dict[str, Any], adapter_id: str) -> dict[str, Any]:
    """Normalized adapter request — slice, source keys, prompt, and audio prefs."""
    from app.fan.catalog import catalog_source_for_job
    from app.fan.mezzanine_extract import _presigned_source_url, resolve_extract_source

    output_mode = item.get("output_mode", "static")
    payload: dict[str, Any] = {
        "adapter_id": adapter_id,
        "output_mode": output_mode,
        "audio_mode": item.get("audio_mode", "retain_if_supported"),
        "template_id": item.get("template_id"),
        "style_id": item.get("style_id"),
        "aspect": item.get("aspect", "9:16"),
        "user_text": item.get("user_text"),
        "workflow": item.get("workflow"),
        "guided_prompt": item.get("guided_prompt"),
        "remix_prompt": item.get("remix_prompt"),
        "gen_resolution": item.get("gen_resolution"),
        "gen_target_sec": item.get("gen_target_sec"),
        "gen_extend_sec": item.get("gen_extend_sec"),
        "source_type": item.get("source_type"),
        "catalog_asset_id": item.get("catalog_asset_id"),
        "scene_id": item.get("scene_id"),
    }

    if item.get("start_tc") and item.get("end_tc"):
        payload["start_tc"] = item["start_tc"]
        payload["end_tc"] = item["end_tc"]
        payload["duration_sec"] = item.get("duration_sec")
        try:
            extract = resolve_extract_source(item)
            payload["mezzanine_source_key"] = extract["source_key"]
            payload["extract_start_tc"] = extract["start_tc"]
            payload["extract_end_tc"] = extract["end_tc"]
            if settings_include_presigned():
                payload["mezzanine_source_url"] = _presigned_source_url(extract["source_key"])
        except ValueError:
            pass

    preview = catalog_source_for_job(item)
    if preview.get("source_key"):
        payload["preview_source_key"] = preview["source_key"]
    if preview.get("preview_url"):
        payload["preview_url"] = preview["preview_url"]

    caps = _load_capabilities()
    adapter_info = caps.get("adapters", {}).get(adapter_id, {})
    payload["max_duration_sec"] = adapter_info.get("max_duration_sec")
    payload["audio_retain_supported"] = audio_retain_supported(adapter_id)
    return payload


def settings_include_presigned() -> bool:
    return gen_mode() != "stub"


def stub_completion_message(output_mode: str, adapter_id: str) -> str:
    caps = _load_capabilities()
    label = caps.get("adapters", {}).get(adapter_id, {}).get("label", adapter_id)
    if output_mode == "long_remix":
        return (
            f"Stub preview from {label} — not the final remix. "
            "Set GEN_MODE=live and add API keys in ops Integrations for full generative video."
        )
    if output_mode == "animated":
        return (
            f"Stub preview from {label} — live adapter + webhook delivers animated video."
        )
    return "Fan output ready — shareable."


def public_capabilities() -> dict[str, Any]:
    caps = _load_capabilities()
    mode = gen_mode()
    adapters = []
    for adapter_id in ADAPTER_IDS:
        info = caps.get("adapters", {}).get(adapter_id, {})
        retain = info.get("audio_retain", False)
        output_modes = info.get("output_modes", ["animated", "long_remix"])
        configured = mode == "stub" or secret_configured(adapter_id)
        adapters.append(
            {
                "id": adapter_id,
                "label": info.get("label", adapter_id),
                "audio_retain": retain,
                "audio_retain_supported": audio_retain_supported(adapter_id),
                "max_duration_sec": info.get("max_duration_sec"),
                "auth": info.get("auth", "api_key"),
                "prompt_supported": bool(info.get("prompt_supported")),
                "prompt_max_length": info.get("prompt_max_length", 500),
                "resolutions": info.get("resolutions", []),
                "generations_aspect_note": info.get("generations_aspect_note"),
                "output_modes": output_modes,
                "aspects": info.get("aspects", ["9:16", "16:9", "1:1", "4:5"]),
                "configured": configured,
                "webhook_path": f"/gen/webhook/{adapter_id}",
            }
        )
    usable = [a for a in adapters if a["output_modes"]]
    return {
        "gen_mode": mode,
        "fallback_chain": caps.get("fallback_chain", []),
        "adapters": usable,
        "external_output_modes": sorted(EXTERNAL_OUTPUT_MODES),
    }


def dispatch_external_job(item: dict[str, Any]) -> dict[str, Any]:
    from app.gen.webhooks import build_stub_output, complete_external_job

    adapter_id = pick_adapter(item.get("gen_adapter"))
    item["gen_adapter"] = adapter_id
    item["external_job_id"] = f"{adapter_id}-{uuid.uuid4().hex[:12]}"

    warning = audio_retain_warning(adapter_id, item.get("audio_mode"))
    item["external_payload"] = build_external_job_payload(item, adapter_id)

    if gen_mode() == "stub":
        output_bytes, content_type, ext, output_type = build_stub_output(item, adapter_id)
        item = complete_external_job(
            item,
            output_bytes,
            content_type=content_type,
            ext=ext,
            output_type=output_type,
        )
        base_msg = stub_completion_message(item.get("output_mode", "static"), adapter_id)
        if warning:
            item["message"] = f"{base_msg} {warning}".strip()
        else:
            item["message"] = base_msg
        return item

    from app.gen.live_dispatch import submit_live_job

    try:
        provider_job_id = submit_live_job(item, adapter_id, item["external_payload"])
        item["external_job_id"] = provider_job_id
        item["status"] = FanJobStatus.QUEUED_EXTERNAL.value
        from app.gen.gc import apply_external_gc_deadline

        apply_external_gc_deadline(item)
        timeout_sec = item.get("external_timeout_sec")
        if adapter_id == "grok_imagine" and item.get("message"):
            pass
        elif adapter_id == "grok_imagine" and (item.get("output_mode") or "") == "static":
            item["message"] = "Grok is restyling your image…"
        else:
            item["message"] = (
                f"Queued on {adapter_id} ({provider_job_id}) — poll timeout {timeout_sec}s."
            )
        if warning:
            item["message"] = f"{item['message']} {warning}"
    except Exception as exc:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = str(exc)
    return item