from unittest.mock import patch

from app.fan.guided_remix import (
    _pick_guided_scene,
    build_guided_job_plan,
    list_guided_remix_presets,
    resolve_guided_job,
    resolve_guided_scene_preview,
)
from app.gen.clients.grok_imagine import (
    GROK_EDIT_MAX_SEC,
    GROK_EXTENDER_MAX_ADD_SEC,
    plan_grok_video_chain,
    validate_grok_job_fields,
)


def test_list_guided_presets_hides_decoder_only_by_default():
    data = list_guided_remix_presets(decoder_unlocked=False)
    ids = {p["id"] for p in data["presets"]}
    assert "dream-logic" in ids
    assert "mkultra-fever" not in ids
    assert len(data["buckets"]) == 9
    assert len(data["layers"]) == 3
    assert data["version"] == "2"
    assert any(s["id"] == "short" for s in data["scopes"])
    whole_film = next(s for s in data["scopes"] if s["id"] == "whole_film")
    assert whole_film["enabled"] is False


def test_list_guided_presets_bucket_grid_metadata():
    data = list_guided_remix_presets(decoder_unlocked=True)
    visual = next(b for b in data["buckets"] if b["id"] == "visual-aesthetic")
    assert visual["layer_id"] == "visual"
    assert visual["grid_row"] == 1
    assert visual["grid_col"] == 1
    assert visual["preset_count"] >= 5
    assert all(p.get("bucket_id") for p in data["presets"])


def test_list_guided_presets_includes_decoder_presets_when_unlocked():
    data = list_guided_remix_presets(decoder_unlocked=True)
    ids = {p["id"] for p in data["presets"]}
    assert "mkultra-fever" in ids


def test_build_guided_job_plan_short_scope():
    plan = build_guided_job_plan("dream-logic", "short")
    assert plan["workflow"] == "guided"
    assert plan["guided_preset_id"] == "dream-logic"
    assert plan["output_mode"] == "animated"
    assert plan["gen_target_sec"] == 8
    assert "dream logic" in plan["prompt_fragment"]


def test_build_guided_job_plan_longer_uses_extender():
    plan = build_guided_job_plan("slow-burn-dread", "longer")
    assert plan["output_mode"] == "long_remix"
    assert plan["gen_extend_sec"] == GROK_EXTENDER_MAX_ADD_SEC
    assert plan["default_trim_sec"] == 8


def test_short_scope_same_grok_path_for_all_presets():
    """Style affects prompt only — scope drives output mode and duration."""
    for preset_id in ("dream-logic", "mkultra-fever", "slow-burn-dread", "neo-noir-glitch"):
        plan = build_guided_job_plan(preset_id, "short", decoder_unlocked=True)
        assert plan["output_mode"] == "animated", preset_id
        assert plan["default_trim_sec"] == 6, preset_id
        assert plan["gen_target_sec"] == 8, preset_id
        assert "gen_extend_sec" not in plan, preset_id


def test_mkultra_short_scope_is_animated_not_long_remix():
    fields = resolve_guided_job(
        "mkultra-fever",
        scope_id="short",
        decoder_unlocked=True,
        guided_prompt="MK-Ultra psychedelic paranoia, period lab mood, conspiracy noir.",
    )
    assert fields["output_mode"] == "animated"
    assert fields["gen_extend_sec"] is None
    assert fields["duration_sec"] <= 8
    assert fields["gen_target_sec"] is None
    validate_grok_job_fields(fields)


def test_build_guided_job_plan_rejects_whole_film():
    try:
        build_guided_job_plan("dream-logic", "whole_film")
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "not available" in str(exc).lower()


def test_resolve_guided_job_short_scope_trims_scene():
    fields = resolve_guided_job("dream-logic", scope_id="short")
    assert fields["workflow"] == "guided"
    assert fields["guided_preset_id"] == "dream-logic"
    assert fields["guided_scope"] == "short"
    assert fields["template_id"] == "scene_clip"
    assert fields["output_mode"] == "animated"
    assert fields["scene_id"]
    assert fields["duration_sec"] <= 8
    assert fields["duration_sec"] >= 4
    assert fields["gen_target_sec"] is None
    assert "dream logic" in (fields.get("user_text") or "")


def test_resolve_guided_job_short_scope_clamps_target_to_trim():
    fields = resolve_guided_job("remix-anime", scope_id="short", scene_id="scene-231")
    assert fields["duration_sec"] <= 4
    assert fields["gen_target_sec"] is None
    validate_grok_job_fields(fields)
    assert plan_grok_video_chain(fields)["planned_calls"] == 1


def test_resolve_guided_job_longer_scope():
    fields = resolve_guided_job("slow-burn-dread", scope_id="longer")
    assert fields["output_mode"] == "long_remix"
    assert fields["gen_extend_sec"] == GROK_EXTENDER_MAX_ADD_SEC
    assert fields["duration_sec"] <= GROK_EDIT_MAX_SEC + 0.05
    assert plan_grok_video_chain(fields)["planned_calls"] == 4


def test_resolve_guided_job_longer_scope_caps_trim_not_full_scene():
    fields = resolve_guided_job("dream-logic", scope_id="longer", decoder_unlocked=True)
    assert fields["output_mode"] == "long_remix"
    assert fields["duration_sec"] <= GROK_EDIT_MAX_SEC + 0.05
    validate_grok_job_fields(fields)


def test_all_guided_preset_scope_combos_pass_grok_validation():
    presets = list_guided_remix_presets(decoder_unlocked=True)["presets"]
    for preset in presets:
        for scope in ("short", "longer"):
            fields = resolve_guided_job(
                preset["id"],
                scope_id=scope,
                decoder_unlocked=True,
                guided_prompt="Guided remix test prompt for Grok validation.",
            )
            validate_grok_job_fields(fields)


def test_resolve_guided_job_honors_explicit_scene():
    fields = resolve_guided_job("dream-logic", scope_id="short", scene_id="scene-002")
    assert fields["scene_id"] == "scene-002"


def test_resolve_guided_job_uses_generated_prompt():
    custom = "Fresh neon Malibu dreamscape with symbolic doubles and slow drift."
    fields = resolve_guided_job(
        "dream-logic",
        scope_id="short",
        guided_prompt=custom,
        user_text="extra beat",
    )
    assert custom in fields["user_text"]
    assert "extra beat" in fields["user_text"]
    assert fields["guided_prompt"] == custom


@patch(
    "app.fan.catalog_api.presigned_thumb_url",
    return_value="https://example.test/fan/thumbs/scene-016.webp",
)
def test_resolve_guided_scene_preview_returns_trim_and_thumb(_mock_thumb):
    preview = resolve_guided_scene_preview("dream-logic", scope_id="short")
    assert preview["scene_id"]
    assert preview["guided_scope"] == "short"
    assert preview["thumb_url"]
    assert preview["start_tc"]
    assert preview["end_tc"]
    assert preview["duration_sec"] <= 8
    assert preview["preview_tc"]
    assert preview["trim_sec"] == 6


def test_pick_guided_scene_refresh_excludes_current():
    first = _pick_guided_scene("short", "dream-logic", decoder_unlocked=False, random_pick=True)
    second = _pick_guided_scene(
        "short",
        "dream-logic",
        decoder_unlocked=False,
        exclude_ids=[first["id"]],
        random_pick=True,
    )
    assert second["id"] != first["id"]