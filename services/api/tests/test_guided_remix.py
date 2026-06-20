from app.fan.guided_remix import (
    build_guided_job_plan,
    list_guided_remix_presets,
    resolve_guided_job,
)


def test_list_guided_presets_hides_decoder_only_by_default():
    data = list_guided_remix_presets(decoder_unlocked=False)
    ids = {p["id"] for p in data["presets"]}
    assert "dream-logic" in ids
    assert "mkultra-fever" not in ids
    assert any(s["id"] == "short" for s in data["scopes"])
    whole_film = next(s for s in data["scopes"] if s["id"] == "whole_film")
    assert whole_film["enabled"] is False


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
    assert plan["gen_extend_sec"] == 10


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
    assert "dream logic" in (fields.get("user_text") or "")


def test_resolve_guided_job_longer_scope():
    fields = resolve_guided_job("slow-burn-dread", scope_id="longer")
    assert fields["output_mode"] == "long_remix"
    assert fields["gen_extend_sec"] == 10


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