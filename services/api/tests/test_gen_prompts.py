from app.gen.clients.common import build_prompt, map_aspect, map_grok_resolution, style_prompt_fragment


def test_style_prompt_fragment_known():
    assert "neo-noir" in style_prompt_fragment("neo_noir")


def test_build_prompt_weaves_style_with_user_text():
    prompt = build_prompt(
        {
            "user_text": "slow zoom on neon sign",
            "style_id": "psychedelic",
            "output_mode": "animated",
        }
    )
    assert "psychedelic" in prompt
    assert "slow zoom on neon sign" in prompt


def test_build_prompt_style_only():
    prompt = build_prompt({"style_id": "raw", "output_mode": "long_remix"})
    assert "raw film still" in prompt or "raw" in prompt


def test_map_cinemascope_to_grok_16_9():
    assert map_aspect("2.39:1") == "16:9"
    assert map_aspect("21:9") == "16:9"


def test_map_grok_resolution():
    assert map_grok_resolution("480p") == "480p"
    assert map_grok_resolution(None) == "720p"