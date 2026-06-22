"""Character reference factory pipeline — backward-compatible re-exports (PR-CR-2)."""

from __future__ import annotations

from app.ops.character_ref_heuristics import (
    anchors_complete,
    angular_distance,
    bucket_frame_to_slots,
    build_synthetic_prompt,
    detect_face_bbox_fallback,
    estimate_azimuth_deg,
    face_metrics_from_bbox,
    infer_lens_class,
    merge_slot_candidates,
    normalize_azimuth,
    pick_derivation_anchor,
    scenes_for_character_name,
    score_slot_match,
    tier_slot_defs,
)
from app.ops.character_ref_manifest import (
    PIPELINE_MANIFEST_VERSION,
    build_pipeline_manifest_stub,
    candidate_source_key,
    dumps_manifest,
    merge_manifest_stub,
    pipeline_manifest_key,
    synthetic_source_key,
)
from app.ops.character_ref_synth_queue import (
    approve_synthetic_tier,
    assign_synthetic_view,
    queue_synthetic_tier,
    synthetic_jobs_for_tier,
    validate_approve_synthetic_tier,
    validate_generate_synthetics,
)
from app.ops.character_ref_types import (
    LENS_CLASSES,
    SYNTHETIC_TIERS,
    TOP_CANDIDATES_PER_SLOT,
    find_view,
    upsert_view,
)

# Legacy private aliases
_find_view = find_view
_upsert_view = upsert_view

__all__ = [
    "PIPELINE_MANIFEST_VERSION",
    "LENS_CLASSES",
    "SYNTHETIC_TIERS",
    "TOP_CANDIDATES_PER_SLOT",
    "anchors_complete",
    "angular_distance",
    "approve_synthetic_tier",
    "assign_synthetic_view",
    "bucket_frame_to_slots",
    "build_pipeline_manifest_stub",
    "build_synthetic_prompt",
    "candidate_source_key",
    "detect_face_bbox_fallback",
    "dumps_manifest",
    "estimate_azimuth_deg",
    "face_metrics_from_bbox",
    "find_view",
    "infer_lens_class",
    "merge_manifest_stub",
    "merge_slot_candidates",
    "normalize_azimuth",
    "pick_derivation_anchor",
    "pipeline_manifest_key",
    "queue_synthetic_tier",
    "scenes_for_character_name",
    "score_slot_match",
    "synthetic_jobs_for_tier",
    "synthetic_source_key",
    "tier_slot_defs",
    "upsert_view",
    "validate_approve_synthetic_tier",
    "validate_generate_synthetics",
]