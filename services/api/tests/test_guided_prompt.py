from unittest.mock import MagicMock, patch

from app.fan.guided_prompt import generate_guided_remix_prompt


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
                        "text": "Surreal Malibu coastline at dusk, dream-logic jump cuts, neon fog.",
                    }
                ],
            }
        ]
    }
    mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_response

    result = generate_guided_remix_prompt("dream-logic", scope_id="short", nonce="abc123")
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
    assert result["prompt_length"] <= 500
    assert result["style_id"] == "vertical"