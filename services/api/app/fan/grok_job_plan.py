"""Shared Grok Imagine duration planning for Guided and Advanced Studio."""

from __future__ import annotations

from typing import Any

from app.gen.clients.grok_imagine import (
    GROK_EXTENDER_MAX_ADD_SEC,
    GROK_SHORT_MAX_OUTPUT_SEC,
    normalize_grok_target_for_edit_only,
)

GUIDED_SHORT_TRIM_SEC = 6.0
GUIDED_LONGER_TRIM_SEC = 8.0
GUIDED_SHORT_TARGET_SEC = 8
GUIDED_LONGER_EXTEND_SEC = GROK_EXTENDER_MAX_ADD_SEC


def _scene_video_fields(fields: dict[str, Any]) -> bool:
    if fields.get("gen_adapter") not in {None, "grok_imagine"}:
        return False
    return fields.get("source_type") in {"scene", "trailer", "film"}


def apply_grok_duration_plan(fields: dict[str, Any]) -> None:
    """Normalize gen_target_sec / gen_extend_sec in-place for Grok scene video jobs."""
    if not _scene_video_fields(fields):
        return

    output_mode = fields.get("output_mode")
    if output_mode == "animated":
        target = fields.get("gen_target_sec")
        if target in (None, 0):
            fields["gen_target_sec"] = None
        else:
            target_int = int(target)
            trim = fields.get("duration_sec")
            if trim is not None:
                trim_dur = int(float(trim))
                if target_int > trim_dur:
                    target_int = trim_dur
            fields["gen_target_sec"] = min(target_int, GROK_SHORT_MAX_OUTPUT_SEC)
        normalize_grok_target_for_edit_only(fields)
    elif output_mode == "long_remix":
        extend = fields.get("gen_extend_sec")
        if extend in (None, 0):
            fields["gen_extend_sec"] = 0
        else:
            fields["gen_extend_sec"] = min(int(extend), GROK_EXTENDER_MAX_ADD_SEC)


def guided_scope_duration(
    scope_key: str,
) -> tuple[str, float, int | None, int | None]:
    """Return (output_mode, trim_sec, gen_target_sec, gen_extend_sec) for a guided scope."""
    if scope_key == "short":
        return ("animated", GUIDED_SHORT_TRIM_SEC, GUIDED_SHORT_TARGET_SEC, None)
    if scope_key == "longer":
        return ("long_remix", GUIDED_LONGER_TRIM_SEC, None, GUIDED_LONGER_EXTEND_SEC)
    return ("animated", GUIDED_SHORT_TRIM_SEC, GUIDED_SHORT_TARGET_SEC, None)