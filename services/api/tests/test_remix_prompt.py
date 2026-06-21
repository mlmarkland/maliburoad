from unittest.mock import patch

from app.fan.remix_prompt import (
    build_remix_system_prompt,
    enrich_custom_remix_prompt,
    needs_remix_llm,
)
from app.gen.clients.common import build_prompt


def test_needs_remix_llm_for_empty_advanced_scene():
    fields = {
        "gen_adapter": "grok_imagine",
        "output_mode": "animated",
        "source_type": "scene",
        "user_text": "",
    }
    assert needs_remix_llm(fields) is True
    fields["user_text"] = "x" * 40
    assert needs_remix_llm(fields) is False


def test_build_prompt_fidelity_envelope_for_advanced_user_text():
    payload = {
        "workflow": "custom",
        "output_mode": "animated",
        "source_type": "scene",
        "start_tc": "00:01:00",
        "end_tc": "00:01:06",
        "style_id": "neo_noir",
        "user_text": "slow push-in with harsher shadows",
    }
    prompt = build_prompt(payload)
    assert "keep subjects, framing, blocking, and motion recognizable" in prompt
    assert "neo-noir" in prompt.lower() or "neo_noir" in prompt


@patch("app.fan.remix_prompt._call_xai_remix_prompt", return_value="Neon Malibu coast with preserved blocking and slow drift.")
def test_enrich_custom_remix_prompt_sets_remix_fields(mock_xai):
    fields = {
        "template_id": "scene_clip",
        "style_id": "raw",
        "output_mode": "long_remix",
        "source_type": "scene",
        "duration_sec": 8,
        "user_text": "",
    }
    enrich_custom_remix_prompt(fields)
    assert fields["remix_prompt"].startswith("Neon Malibu")
    assert fields["user_text"] == fields["remix_prompt"]
    assert fields["remix_prompt_source"] == "xai"
    mock_xai.assert_called_once()


def test_build_remix_system_prompt_includes_source_fidelity():
    prompt = build_remix_system_prompt(
        bucket_modifier="Focus heavily on color palette.",
        has_steer=False,
    )
    assert "EXISTING trimmed scene clip" in prompt
    assert "PRESERVE recognizable subjects" in prompt