"""Character reference pipeline — synthetic tier queue, approve, and job planning."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.ops.character_ref_heuristics import (
    anchors_complete,
    build_synthetic_prompt,
    pick_derivation_anchor,
    tier_slot_defs,
)
from app.ops.character_ref_manifest import synthetic_source_key
from app.ops.character_ref_types import LENS_CLASSES, SYNTHETIC_TIERS, find_view, upsert_view


def _load_taxonomy() -> dict[str, Any]:
    from app.ops.characters import load_character_taxonomy

    return load_character_taxonomy()


def validate_generate_synthetics(character: dict[str, Any], tier: str) -> None:
    if tier not in SYNTHETIC_TIERS:
        raise ValueError(f"Unsupported synthetic tier: {tier}")
    taxonomy = _load_taxonomy()
    if not anchors_complete(character, taxonomy):
        raise ValueError("Tier A anchors must be complete before generating synthetics")
    slots = tier_slot_defs(taxonomy, tier)
    if not slots:
        raise ValueError(f"No taxonomy slots for tier {tier}")


def queue_synthetic_tier(character: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    """Create/update views as synthetic_pending for a tier."""
    validate_generate_synthetics(character, tier)
    taxonomy = _load_taxonomy()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    queued: list[dict[str, Any]] = []
    views = character.setdefault("views", [])

    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = find_view(character, slot_id, lens) or {
                    "slot_id": slot_id,
                    "tier": tier,
                    "azimuth_deg": slot.get("azimuth_deg"),
                    "elevation_deg": slot.get("elevation_deg"),
                    "framing": slot.get("framing"),
                    "lens_class": lens,
                    "source": "synthetic",
                }
                view.update(
                    {
                        "status": "synthetic_pending",
                        "derived_from_slot_id": pick_derivation_anchor(slot, character),
                        "queued_at": now,
                    }
                )
                upsert_view(views, view)
                queued.append(view)
        else:
            view = find_view(character, slot_id) or {
                "slot_id": slot_id,
                "tier": tier,
                "azimuth_deg": slot.get("azimuth_deg"),
                "elevation_deg": slot.get("elevation_deg"),
                "framing": slot.get("framing"),
                "lens_class": None,
                "source": "synthetic",
            }
            view.update(
                {
                    "status": "synthetic_pending",
                    "derived_from_slot_id": pick_derivation_anchor(slot, character),
                    "queued_at": now,
                }
            )
            upsert_view(views, view)
            queued.append(view)
    return queued


def validate_approve_synthetic_tier(character: dict[str, Any], tier: str) -> None:
    if tier not in SYNTHETIC_TIERS:
        raise ValueError(f"Unsupported synthetic tier: {tier}")
    taxonomy = _load_taxonomy()
    if not anchors_complete(character, taxonomy):
        raise ValueError("Tier A anchors must be complete before approving synthetics")
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = find_view(character, slot_id, lens)
                if not view or view.get("status") != "synthetic_pending" or not view.get("source_key"):
                    raise ValueError(f"Tier {tier} synthetic incomplete for {slot_id}:{lens}")
        else:
            view = find_view(character, slot_id)
            if not view or view.get("status") != "synthetic_pending" or not view.get("source_key"):
                raise ValueError(f"Tier {tier} synthetic incomplete for {slot_id}")


def approve_synthetic_tier(character: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    validate_approve_synthetic_tier(character, tier)
    taxonomy = _load_taxonomy()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    approved: list[dict[str, Any]] = []
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        targets = [(slot_id, lens) for lens in allowed] if allowed else [(slot_id, None)]
        for sid, lens in targets:
            view = find_view(character, sid, lens)
            if not view:
                continue
            view["status"] = "synthetic_approved"
            view["approved_at"] = now
            approved.append(view)
    return approved


def assign_synthetic_view(
    character: dict[str, Any],
    *,
    slot_id: str,
    source_key: str,
    lens_class: str | None = None,
    derived_from_slot_id: str | None = None,
) -> dict[str, Any]:
    if lens_class and lens_class not in LENS_CLASSES:
        raise ValueError(f"Invalid lens_class: {lens_class}")
    taxonomy = _load_taxonomy()
    slot = next((s for s in taxonomy.get("slots") or [] if s.get("slot_id") == slot_id), None)
    if not slot:
        raise ValueError(f"Unknown slot_id: {slot_id}")
    slot_tier = slot.get("tier")
    if slot_tier not in SYNTHETIC_TIERS:
        raise ValueError("assign_synthetic only applies to tier B/C/D slots")
    allowed = slot.get("allowed_lens_classes") or []
    if slot_tier == "D" and allowed:
        if not lens_class or lens_class not in LENS_CLASSES:
            raise ValueError("lens_class required for Tier D closeup assign_synthetic")
        if lens_class not in allowed:
            raise ValueError(f"lens_class {lens_class} not allowed for {slot_id}")

    view = find_view(character, slot_id, lens_class) or {
        "slot_id": slot_id,
        "tier": slot_tier,
        "azimuth_deg": slot.get("azimuth_deg"),
        "elevation_deg": slot.get("elevation_deg"),
        "framing": slot.get("framing"),
        "lens_class": lens_class,
        "source": "synthetic",
    }
    view.update(
        {
            "source_key": source_key,
            "status": "synthetic_pending",
            "derived_from_slot_id": derived_from_slot_id or pick_derivation_anchor(slot, character),
        }
    )
    views = character.setdefault("views", [])
    upsert_view(views, view)
    return view


def synthetic_jobs_for_tier(
    character: dict[str, Any],
    tier: str,
    *,
    presign_fn: Any | None = None,
) -> list[dict[str, Any]]:
    """Build dry-run / execution plan for tier synthetics (no live Grok unless executed)."""
    taxonomy = _load_taxonomy()
    jobs: list[dict[str, Any]] = []
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = find_view(character, slot_id, lens)
                if view and view.get("status") == "synthetic_approved":
                    continue
                anchor_id = pick_derivation_anchor(slot, character)
                anchor = find_view(character, anchor_id)
                jobs.append(_synthetic_job_row(character, slot, anchor, lens, presign_fn))
        else:
            view = find_view(character, slot_id)
            if view and view.get("status") == "synthetic_approved":
                continue
            anchor_id = pick_derivation_anchor(slot, character)
            anchor = find_view(character, anchor_id)
            jobs.append(_synthetic_job_row(character, slot, anchor, None, presign_fn))
    return jobs


def _synthetic_job_row(
    character: dict[str, Any],
    slot: dict[str, Any],
    anchor: dict[str, Any] | None,
    lens_class: str | None,
    presign_fn: Any | None,
) -> dict[str, Any]:
    slot_id = slot["slot_id"]
    anchor_key = (anchor or {}).get("source_key")
    image_url = presign_fn(anchor_key) if presign_fn and anchor_key else None
    return {
        "slot_id": slot_id,
        "lens_class": lens_class,
        "tier": slot.get("tier"),
        "prompt": build_synthetic_prompt(slot, display_name=character.get("display_name")),
        "derived_from_slot_id": (anchor or {}).get("slot_id") or "front",
        "anchor_source_key": anchor_key,
        "anchor_image_url": image_url,
        "output_source_key": synthetic_source_key(character["id"], slot_id, lens_class),
    }