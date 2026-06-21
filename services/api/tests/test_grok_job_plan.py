from app.fan.grok_job_plan import apply_grok_duration_plan, guided_scope_duration


def test_guided_scope_duration_short():
    mode, trim, target, extend = guided_scope_duration("short")
    assert mode == "animated"
    assert trim == 6.0
    assert target == 8
    assert extend is None


def test_guided_scope_duration_longer():
    mode, trim, target, extend = guided_scope_duration("longer")
    assert mode == "long_remix"
    assert trim == 8.0
    assert target is None
    assert extend == 20


def test_apply_grok_duration_plan_match_trim():
    fields = {
        "gen_adapter": "grok_imagine",
        "source_type": "scene",
        "output_mode": "animated",
        "duration_sec": 6,
        "gen_target_sec": 0,
    }
    apply_grok_duration_plan(fields)
    assert fields["gen_target_sec"] is None


def test_apply_grok_duration_plan_caps_extend():
    fields = {
        "gen_adapter": "grok_imagine",
        "source_type": "scene",
        "output_mode": "long_remix",
        "gen_extend_sec": 99,
    }
    apply_grok_duration_plan(fields)
    assert fields["gen_extend_sec"] == 20