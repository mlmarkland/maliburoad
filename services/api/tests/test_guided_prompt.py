from unittest.mock import MagicMock, patch

from app.fan.guided_prompt import _sanitize_prompt, generate_guided_remix_prompt


def test_sanitize_prompt_strips_uuid_suffix():
    raw = (
        "Vertical anime remix pulses Malibu neo-noir under neon. "
        "71c6f8fa-ff10-46f2-ab4f-1e2cd9faa551"
    )
    cleaned = _sanitize_prompt(raw)
    assert "71c6f8fa" not in cleaned
    assert cleaned.endswith("neon")


@patch("app.fan.guided_prompt.get_api_key", return_value="test-xai-key")
@patch("app.fan.guided_prompt.httpx.Client")
def test_generate_guided_prompt_from_xai(mock_client_cls, _mock_key):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": (
                            "Surreal Malibu coastline at dusk, dream-logic jump cuts, neon fog. "
                            "71c6f8fa-ff10-46f2-ab4f-1e2cd9faa551"
                        ),
                    }
                ],
            }
        ]
    }
    mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_response

    result = generate_guided_remix_prompt(
        "dream-logic",
        scope_id="short",
        nonce="71c6f8fa-ff10-46f2-ab4f-1e2cd9faa551",
    )
    assert "71c6f8fa" not in result["prompt"]
    assert result["preset_id"] == "dream-logic"
    assert result["guided_scope"] == "short"
    assert "dream" in result["prompt"].lower() or "Malibu" in result["prompt"]
    assert result["source"] == "xai"
    assert result["prompt_length"] <= 500


@patch("app.fan.guided_prompt.get_api_key", return_value="test-xai-key")
@patch("app.fan.guided_prompt.httpx.Client")
def test_generate_guided_prompt_fallback_on_xai_error(mock_client_cls, _mock_key):
    mock_client_cls.return_value.__enter__.return_value.post.side_effect = RuntimeError("network")

    result = generate_guided_remix_prompt("remix-anime", scope_id="short", nonce="xyz999")
    assert result["source"] == "fallback"
    assert "xyz999" not in result["prompt"]
    assert "Variation" not in result["prompt"]
    assert result["prompt_length"] <= 500
    assert result["style_id"] == "vertical"