from unittest.mock import MagicMock, patch

from app.gen.adapters import _parse_kling_secret, save_integration_key, secret_configured
from app.gen.clients.common import map_aspect, map_kling_aspect


def test_parse_kling_secret_json():
    raw = '{"access_key":"ak-test","secret_key":"sk-test-secret"}'
    assert _parse_kling_secret(raw) == ("ak-test", "sk-test-secret")


def test_map_cinemascope_aspect():
    assert map_aspect("2.39:1") == "21:9"
    assert map_kling_aspect("2.39:1") == "16:9"


@patch("app.gen.adapters._secrets_client")
def test_save_kling_credentials(mock_client_factory):
    mock_client = mock_client_factory.return_value
    save_integration_key("kling", "ak-test", secret_key="sk-test-secret-key")
    payload = mock_client.put_secret_value.call_args.kwargs["SecretString"]
    assert '"access_key": "ak-test"' in payload
    assert secret_configured("kling") is True


@patch("app.gen.clients.kling.get_kling_credentials", return_value=("ak", "sk-secret-key"))
def test_submit_kling_image2video(mock_creds):
    from app.gen.clients.kling import submit_kling_image2video

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"code": 0, "data": {"task_id": "kling-task-1"}}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.kling.httpx.Client", return_value=mock_client):
        task_id = submit_kling_image2video(
            payload={
                "input_image_url": "https://example.com/still.png",
                "user_text": "neon pulse",
                "aspect": "2.39:1",
            }
        )

    assert task_id == "kling-task-1"
    body = mock_client.post.call_args.kwargs["json"]
    assert body["aspect_ratio"] == "16:9"
    assert body["image"] == "https://example.com/still.png"