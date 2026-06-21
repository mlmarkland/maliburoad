from unittest.mock import patch

from app.gen.clients.common import build_prompt


def test_build_prompt_appends_character_block_for_static():
    fields = {
        "output_mode": "static",
        "style_id": "neo_noir",
        "user_text": "Neon alley",
        "character_refs": [
            {
                "display_name": "Alex",
                "views": [{"slot_label": "Closeup front", "slot_id": "closeup_front", "lens_class": "long"}],
            }
        ],
    }
    prompt = build_prompt(fields)
    assert "Alex" in prompt
    assert "85mm" in prompt