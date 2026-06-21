from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import settings
from app.fan import preview_clip as preview_clip_module
from app.fan.preview_clip import _cache_key, _preview_stub_mp4, resolve_preview_slice
from app.fan import rate_limit as rate_limit_module
from app.main import app

client = TestClient(app)


def test_resolve_preview_slice_scene_default():
    slice_info = resolve_preview_slice(
        "scene-002",
        "00:00:06",
        "00:00:11",
    )
    assert slice_info["start_tc"] == "00:00:06"
    assert slice_info["end_tc"] == "00:00:11"
    assert slice_info["duration_sec"] == 5.0


def test_resolve_preview_slice_rejects_out_of_bounds():
    try:
        resolve_preview_slice("scene-002", "00:00:00", "00:00:05")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "within scene bounds" in str(exc)


def test_preview_clip_endpoint_validation():
    response = client.get(
        "/fan/assets/scene-002/preview-clip",
        params={"start_tc": "00:00:00", "end_tc": "00:00:05"},
    )
    assert response.status_code == 400
    assert "within scene bounds" in response.json()["detail"]


@patch("app.fan.preview_clip._preview_cache_valid", return_value=True)
@patch("app.fan.preview_clip.presigned_preview_url", return_value="https://example.com/preview.mp4")
def test_preview_clip_endpoint_cache_hit(mock_url, mock_valid):
    response = client.get(
        "/fan/assets/scene-002/preview-clip",
        params={"start_tc": "00:00:06", "end_tc": "00:00:11"},
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["cached"] is True
    assert data["url"] == "https://example.com/preview.mp4"
    assert data["duration_sec"] == 5.0
    assert data["asset_id"] == "scene-002"
    assert response.headers.get("access-control-allow-origin") == "https://www.montgomerymarkland.com"


@patch("app.fan.preview_clip._preview_cache_valid", return_value=False)
@patch("app.fan.preview_clip._invoke_preview_lambda")
@patch("app.fan.preview_clip.presigned_preview_url", return_value="https://example.com/new-preview.mp4")
def test_preview_clip_endpoint_uses_lambda_on_miss(mock_url, mock_invoke, mock_valid):
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch.object(
        settings, "fan_extract_mode", "lambda"
    ), patch.object(settings, "fan_extract_lambda", "maliburoad-fan-extract"):
        response = client.get(
            "/fan/assets/scene-002/preview-clip",
            params={"start_tc": "00:00:06", "end_tc": "00:00:11"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["cached"] is False
    mock_invoke.assert_called_once()


@patch("app.fan.preview_clip.resolve_ffmpeg", return_value="/usr/bin/ffmpeg")
@patch("app.fan.preview_clip._put_preview_cache")
@patch("app.fan.preview_clip._generate_preview_mp4", return_value=b"fake-mp4-bytes")
@patch("app.fan.preview_clip._preview_cache_valid", return_value=False)
@patch("app.fan.preview_clip.presigned_preview_url", return_value="https://example.com/new-preview.mp4")
def test_preview_clip_endpoint_generates_on_miss(mock_url, mock_valid, mock_gen, mock_put, mock_ffmpeg):
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        response = client.get(
            "/fan/assets/scene-002/preview-clip",
            params={"start_tc": "00:00:06", "end_tc": "00:00:09"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["cached"] is False
    assert data["url"] == "https://example.com/new-preview.mp4"
    assert data["duration_sec"] == 3.0
    mock_gen.assert_called_once()
    mock_put.assert_called_once()


@patch("app.fan.preview_clip._preview_cache_valid", return_value=True)
@patch("app.fan.preview_clip.presigned_preview_url", return_value="https://example.com/preview.mp4")
def test_preview_clip_rate_limit(mock_url, mock_valid):
    rate_limit_module._preview_clip_hits.clear()
    params = {"start_tc": "00:00:06", "end_tc": "00:00:11"}
    headers = {"X-Forwarded-For": "203.0.113.50"}
    with patch.object(rate_limit_module, "_PREVIEW_CLIP_LIMIT", 2):
        assert (
            client.get("/fan/assets/scene-002/preview-clip", params=params, headers=headers).status_code
            == 200
        )
        assert (
            client.get("/fan/assets/scene-002/preview-clip", params=params, headers=headers).status_code
            == 200
        )
        blocked = client.get("/fan/assets/scene-002/preview-clip", params=params, headers=headers)
    assert blocked.status_code == 429


def test_preview_cache_rejects_stub_sized_object():
    with patch("app.fan.preview_clip._s3_client") as mock_client:
        mock_client.return_value.head_object.return_value = {"ContentLength": 44}
        assert not preview_clip_module._preview_cache_valid("fan/preview-cache/deadbeef.mp4")


def test_preview_stub_mp4_valid():
    stub = _preview_stub_mp4()
    assert stub.startswith(b"\x00\x00\x00\x20ftyp")
    assert len(stub) > 0


def test_cache_key_stable():
    key_a = _cache_key("scene-002", "00:00:06", "00:00:11")
    key_b = _cache_key("scene-002", "00:00:06", "00:00:11")
    key_c = _cache_key("scene-002", "00:00:06", "00:00:10")
    assert key_a == key_b
    assert key_a != key_c
    assert key_a.startswith("fan/preview-cache/")