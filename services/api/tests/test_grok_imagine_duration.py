from decimal import Decimal

import pytest

from app.fan.jobs import _serialize
from app.gen.clients.grok_imagine import (
    GROK_EXTEND_MAX_INPUT_SEC,
    build_grok_video_chain,
    describe_grok_video_plan,
    extension_add_seconds,
    grok_chain_step_labels,
    grok_progress_from_item,
    grok_still_animated_duration,
    grok_target_sec,
    next_chain_extend_seconds,
    normalize_grok_target_for_edit_only,
    plan_grok_video_chain,
    validate_grok_job_fields,
)


def test_plan_short_remix_match_trim_one_call():
    plan = plan_grok_video_chain(
        {"output_mode": "animated", "duration_sec": 5, "source_type": "scene"}
    )
    assert plan["planned_calls"] == 1


def test_plan_short_remix_longer_output_two_calls():
    plan = plan_grok_video_chain(
        {
            "output_mode": "animated",
            "duration_sec": 3,
            "gen_target_sec": 8,
            "source_type": "scene",
        }
    )
    assert plan["planned_calls"] == 2


def test_plan_extender_add_zero_one_call():
    plan = plan_grok_video_chain(
        {"output_mode": "long_remix", "duration_sec": 5, "gen_extend_sec": 0}
    )
    assert plan["planned_calls"] == 1


def test_plan_extender_add_ten_two_calls():
    plan = plan_grok_video_chain(
        {"output_mode": "long_remix", "duration_sec": 5, "gen_extend_sec": 10}
    )
    assert plan["planned_calls"] == 2


def test_grok_chain_step_labels_three_calls():
    steps = grok_chain_step_labels(3)
    assert [step["label"] for step in steps] == [
        "Reimagine",
        "Extend (1/2)",
        "Extend (2/2)",
        "Finalize",
    ]


def test_describe_grok_video_plan_extender_summary():
    plan = describe_grok_video_plan(
        {
            "gen_adapter": "grok_imagine",
            "output_mode": "long_remix",
            "source_type": "scene",
            "duration_sec": 5,
            "gen_extend_sec": 10,
        }
    )
    assert plan["applicable"] is True
    assert plan["planned_calls"] == 2
    assert "2 Grok steps" in plan["summary"]
    assert "+10s extend" in plan["summary"]


def test_grok_progress_from_item_extend_phase():
    progress = grok_progress_from_item(
        {
            "gen_adapter": "grok_imagine",
            "output_mode": "long_remix",
            "source_type": "scene",
            "duration_sec": 5,
            "gen_extend_sec": 10,
            "status": "queued_external",
            "grok_chain": {
                "phase": "extend",
                "planned_calls": 2,
                "api_calls_used": 1,
                "extend_hops_used": 0,
            },
        }
    )
    assert progress is not None
    assert progress["current_label"] == "Extend"
    assert progress["current_step"] == 2


def test_validate_rejects_extend_over_cap():
    with pytest.raises(ValueError, match="too long for Grok Imagine"):
        validate_grok_job_fields(
            {
                "gen_adapter": "grok_imagine",
                "output_mode": "long_remix",
                "source_type": "scene",
                "duration_sec": 5,
                "gen_extend_sec": 50,
            }
        )


def test_animated_still_duration_defaults():
    assert grok_still_animated_duration({}) == 8


def test_extension_add_seconds_is_additive():
    assert extension_add_seconds(source_sec=3, target_total_sec=8) == 5
    assert extension_add_seconds(source_sec=10, target_total_sec=8) == 0


def test_build_grok_video_chain_short_mode():
    chain = build_grok_video_chain(
        {"output_mode": "animated", "duration_sec": 5, "gen_target_sec": 8, "style_id": "psychedelic"}
    )
    assert chain["mode"] == "short"
    assert chain["phase"] == "edit"
    assert chain["current_sec"] == 0
    assert chain["target_output_sec"] == 8


def test_serialize_grok_chain_converts_floats_for_dynamodb():
    item = {
        "fan_job_id": "job-1",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": "queued_external",
        "created_at": "2026-06-20T00:00:00Z",
        "grok_chain": {"phase": "edit", "current_sec": 0.0, "extend_add_sec": 10.0},
    }
    serialized = _serialize(item)
    assert isinstance(serialized["grok_chain"]["current_sec"], Decimal)
    assert isinstance(serialized["grok_chain"]["extend_add_sec"], Decimal)


def test_grok_target_sec_scene_uses_gen_target():
    payload = {"duration_sec": 5, "gen_target_sec": 8, "source_type": "scene", "start_tc": "00:00:00", "end_tc": "00:00:05"}
    assert grok_target_sec(payload, output_mode="animated") == 8


def test_normalize_grok_target_clears_edit_only_target():
    fields = {
        "output_mode": "animated",
        "duration_sec": 6,
        "gen_target_sec": 6,
        "source_type": "scene",
    }
    normalize_grok_target_for_edit_only(fields)
    assert fields["gen_target_sec"] is None
    assert plan_grok_video_chain(fields)["planned_calls"] == 1


def test_next_chain_extend_paces_first_hop_for_follow_on():
    chain = {
        "mode": "extender",
        "extend_add_sec": 20,
        "extend_added_sec": 0,
        "current_sec": 8,
        "edit_sec": 8,
    }
    assert next_chain_extend_seconds(chain) == GROK_EXTEND_MAX_INPUT_SEC - 8


def test_next_chain_extend_blocks_when_input_over_cap():
    chain = {
        "mode": "extender",
        "extend_add_sec": 20,
        "extend_added_sec": 9,
        "current_sec": 17,
        "edit_sec": 8,
    }
    assert next_chain_extend_seconds(chain) == 0


def test_next_chain_extend_allows_hop_from_fifteen_second_input():
    chain = {
        "mode": "extender",
        "extend_add_sec": 20,
        "extend_added_sec": 7,
        "current_sec": 17,
        "staged_input_sec": 15,
        "edit_sec": 8,
    }
    assert next_chain_extend_seconds(chain) == 10


def test_next_chain_extend_final_hop_when_chainable_cap_zero():
    """At 15s staged input, one more +10s hop is allowed even if budget remains."""
    chain = {
        "mode": "extender",
        "extend_add_sec": 20,
        "extend_added_sec": 7,
        "staged_input_sec": 15,
        "current_sec": 17,
        "edit_sec": 8,
    }
    assert next_chain_extend_seconds(chain) == 10


def test_normalize_grok_target_keeps_longer_output_request():
    fields = {
        "output_mode": "animated",
        "duration_sec": 6,
        "gen_target_sec": 10,
        "source_type": "scene",
    }
    normalize_grok_target_for_edit_only(fields)
    assert fields["gen_target_sec"] == 10
    assert plan_grok_video_chain(fields)["planned_calls"] == 2