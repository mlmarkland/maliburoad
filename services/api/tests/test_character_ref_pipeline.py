"""Unit tests for character-ref mining heuristics and synthetic gates (PR-CR-2)."""

from __future__ import annotations

import pytest

from app.ops.character_ref_pipeline import (
    angular_distance,
    approve_synthetic_tier,
    assign_synthetic_view,
    bucket_frame_to_slots,
    build_synthetic_prompt,
    infer_lens_class,
    merge_slot_candidates,
    pick_derivation_anchor,
    queue_synthetic_tier,
    score_slot_match,
    scenes_for_character_name,
    synthetic_jobs_for_tier,
    validate_approve_synthetic_tier,
    validate_generate_synthetics,
)
from app.ops.character_ref_synth import run_synthetic_tier
from app.ops.characters import load_character_taxonomy


def _taxonomy():
    return load_character_taxonomy()


def _character_with_anchors(char_id: str = "test-char") -> dict:
    taxonomy = _taxonomy()
    views = []
    for slot_id in taxonomy["prove_required_slots"]:
        slot = next(s for s in taxonomy["slots"] if s["slot_id"] == slot_id)
        views.append(
            {
                "slot_id": slot_id,
                "tier": "A",
                "azimuth_deg": slot.get("azimuth_deg"),
                "status": "anchor_approved",
                "source_key": f"fan/characters/{char_id}/anchors/{slot_id}.jpg",
            }
        )
    return {
        "id": char_id,
        "display_name": "Test Character",
        "status": "draft",
        "source_scenes": ["scene-001"],
        "views": views,
    }


def test_infer_lens_class_thresholds():
    assert infer_lens_class(0.15) == "long"
    assert infer_lens_class(0.08) == "medium"
    assert infer_lens_class(0.02) == "wide"


def test_score_slot_match_prefers_matching_azimuth():
    taxonomy = _taxonomy()
    front = next(s for s in taxonomy["slots"] if s["slot_id"] == "front")
    profile = next(s for s in taxonomy["slots"] if s["slot_id"] == "profile_left")
    front_score = score_slot_match(front, azimuth_deg=0, face_area_ratio=0.04)
    profile_score = score_slot_match(profile, azimuth_deg=0, face_area_ratio=0.04)
    assert front_score > profile_score


def test_bucket_frame_to_slots_assigns_front_for_centered_face():
    taxonomy = _taxonomy()
    frame = {
        "scene_id": "scene-001",
        "timecode": "00:01:00",
        "frame_w": 1920,
        "frame_h": 1080,
        "face_bbox": {"x": 0.39, "y": 0.25, "w": 0.22, "h": 0.30},
    }
    buckets = bucket_frame_to_slots(frame, taxonomy, tier="A", top_n=1)
    assert "front" in buckets
    assert buckets["front"][0]["score"] > 0.5


def test_merge_slot_candidates_keeps_top_three():
    taxonomy = _taxonomy()
    frames = [
        {
            "scene_id": "scene-001",
            "timecode": f"00:0{i}:00",
            "frame_w": 1920,
            "frame_h": 1080,
            "face_bbox": {"x": 0.39, "y": 0.25, "w": 0.22, "h": 0.30},
        }
        for i in range(1, 6)
    ]
    merged = merge_slot_candidates({}, frames, taxonomy, tier="A", top_n=3)
    for candidates in merged.values():
        assert len(candidates) <= 3


def test_scenes_for_character_name_matches_metadata():
    catalog = {
        "assets": {
            "scenes": [
                {"id": "scene-a", "metadata": {"characters": ["Alex Mercer"]}},
                {"id": "scene-b", "metadata": {"characters": ["Other"]}},
            ]
        }
    }
    assert scenes_for_character_name(catalog, "Alex Mercer") == ["scene-a"]


def test_pick_derivation_anchor_chooses_nearest():
    taxonomy = _taxonomy()
    character = _character_with_anchors()
    slight_left = next(s for s in taxonomy["slots"] if s["slot_id"] == "slight_left")
    anchor = pick_derivation_anchor(slight_left, character)
    assert anchor in {"front", "three_quarter_left"}


def test_build_synthetic_prompt_includes_slot_label():
    taxonomy = _taxonomy()
    slot = next(s for s in taxonomy["slots"] if s["slot_id"] == "slight_left")
    prompt = build_synthetic_prompt(slot, display_name="Alex Mercer")
    assert "Slight left" in prompt
    assert "Alex Mercer" in prompt


def test_validate_generate_synthetics_rejects_incomplete_anchors():
    character = {"id": "x", "views": []}
    with pytest.raises(ValueError, match="anchors must be complete"):
        validate_generate_synthetics(character, "B")


def test_queue_synthetic_tier_creates_pending_views():
    character = _character_with_anchors()
    queued = queue_synthetic_tier(character, "B")
    assert len(queued) == 6
    assert all(v["status"] == "synthetic_pending" for v in queued)
    assert all(v.get("derived_from_slot_id") for v in queued)


def test_validate_approve_synthetic_rejects_missing_source_key():
    character = _character_with_anchors()
    queue_synthetic_tier(character, "B")
    with pytest.raises(ValueError, match="incomplete"):
        validate_approve_synthetic_tier(character, "B")


def test_approve_synthetic_tier_flips_pending_with_source_keys():
    character = _character_with_anchors()
    queue_synthetic_tier(character, "B")
    for view in character["views"]:
        if view.get("tier") == "B":
            assign_synthetic_view(
                character,
                slot_id=view["slot_id"],
                source_key=f"fan/characters/test-char/synthetic/{view['slot_id']}.jpg",
            )
    approved = approve_synthetic_tier(character, "B")
    assert len(approved) == 6
    assert all(v["status"] == "synthetic_approved" for v in approved)


def test_angular_distance_wraps():
    assert angular_distance(-170, 170) == 20


def test_synthetic_jobs_tier_c_dry_run():
    character = _character_with_anchors()
    queue_synthetic_tier(character, "C")
    jobs = synthetic_jobs_for_tier(character, "C")
    assert len(jobs) == 4
    assert all(job["tier"] == "C" for job in jobs)
    assert all(job.get("prompt") for job in jobs)


def test_run_synthetic_tier_c_dry_run_no_execute(monkeypatch):
    from unittest.mock import patch

    from app.config import settings
    from app.fan.catalog import invalidate_fan_catalog_cache
    from app.ops.catalog import _write_overlay, load_mutable_catalog
    from app.ops.characters import _find_character

    def _persist_catalog(catalog):
        _write_overlay(catalog)
        invalidate_fan_catalog_cache()
        return catalog

    character = _character_with_anchors()
    catalog = load_mutable_catalog()
    catalog.setdefault("assets", {}).setdefault("characters", []).append(character)
    monkeypatch.setattr(settings, "creative_source_bucket", "")
    _persist_catalog(catalog)
    with patch("app.ops.character_ref_synth.presign_creative_source", return_value="https://example.com/anchor.jpg"):
        with patch("app.ops.characters.publish_catalog", side_effect=_persist_catalog):
            with patch("app.ops.character_ref_synth.publish_catalog", side_effect=_persist_catalog):
                result = run_synthetic_tier(character["id"], tier="C", dry_run=True)
    assert result["tier"] == "C"
    assert result["dry_run"] is True
    assert result["jobs_planned"] == 4
    assert result["jobs_completed"] == 0
    assert len(result["skipped"]) == 4
    refreshed = _find_character(load_mutable_catalog(), character["id"])
    tier_c = [v for v in refreshed.get("views") or [] if v.get("tier") == "C"]
    assert len(tier_c) == 4


def test_assign_synthetic_tier_d_requires_lens_class():
    character = _character_with_anchors()
    with pytest.raises(ValueError, match="lens_class required"):
        assign_synthetic_view(
            character,
            slot_id="closeup_front",
            source_key="fan/characters/test-char/synthetic/closeup_front_long.jpg",
        )
    with pytest.raises(ValueError, match="not allowed"):
        assign_synthetic_view(
            character,
            slot_id="closeup_three_quarter_left",
            source_key="fan/characters/test-char/synthetic/closeup_three_quarter_left_wide.jpg",
            lens_class="wide",
        )
    view = assign_synthetic_view(
        character,
        slot_id="closeup_front",
        source_key="fan/characters/test-char/synthetic/closeup_front_long.jpg",
        lens_class="long",
    )
    assert view["lens_class"] == "long"
    assert view["slot_id"] == "closeup_front"