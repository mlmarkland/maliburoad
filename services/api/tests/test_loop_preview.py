from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/loop.webm")
def test_fan_asset_loop_preview(mock_url):
    response = client.get("/fan/assets/scene-001/loop-preview")
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "scene-001"
    assert data["url"] == "https://example.com/loop.webm"
    assert data["expires_in"] == 3600
    assert "start_tc" in data
    assert "end_tc" in data


def test_fan_asset_loop_preview_missing_key():
    with patch("app.fan.catalog_api.get_asset", return_value={"id": "scene-x", "thumb_key": "fan/thumbs/x.webp"}):
        response = client.get("/fan/assets/scene-x/loop-preview")
    assert response.status_code == 404
    assert "loop_preview_key" in response.json()["detail"]


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/loop.webm")
def test_fan_asset_loop_previews_batch(mock_url):
    response = client.get("/fan/assets/loop-previews?ids=scene-001,scene-002,missing-id")
    assert response.status_code == 200
    data = response.json()
    assert len(data["loops"]) == 2
    assert len(data["errors"]) == 1
    assert data["errors"][0]["asset_id"] == "missing-id"


def test_fan_asset_loop_previews_batch_limit():
    ids = ",".join(f"scene-{i:03d}" for i in range(1, 26))
    response = client.get(f"/fan/assets/loop-previews?ids={ids}")
    assert response.status_code == 400
    assert "24" in response.json()["detail"]