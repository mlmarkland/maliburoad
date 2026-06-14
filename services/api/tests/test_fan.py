from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_fan_templates():
    response = client.get("/fan/templates")
    assert response.status_code == 200
    data = response.json()
    assert len(data["templates"]) >= 4


def test_fan_scenes():
    response = client.get("/fan/scenes")
    assert response.status_code == 200
    assert len(response.json()["scenes"]) >= 3


def test_fan_job_requires_meme_text():
    response = client.post(
        "/fan/jobs",
        json={
            "template_id": "meme_card",
            "style_id": "classic",
            "source_id": "hotel_still",
            "aspect": "1:1",
        },
    )
    assert response.status_code == 400


@patch("app.fan.worker._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_fan_job_image_flow(mock_load, mock_presign, mock_put):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={
                "template_id": "poster_style",
                "style_id": "neo_noir",
                "source_id": "onesheet",
                "aspect": "1:1",
            },
        )
        assert created.status_code == 200
        job_id = created.json()["fan_job_id"]
        assert created.json()["share_url"]

        fetched = client.get(f"/fan/jobs/{job_id}")
        assert fetched.status_code == 200
        data = fetched.json()
        assert data["status"] == "complete"
        assert data["preview_url"] == "https://example.com/preview.png"
        mock_put.assert_called_once()


def test_fan_share_page():
    response = client.get("/fan/share/missing-id")
    assert response.status_code == 200
    assert "Malibu Road" in response.text


def test_fan_short_redirect():
    response = client.get("/s/abc123", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/fan/share/abc123"


def test_fan_event_logged():
    response = client.post(
        "/fan/events",
        json={"event_type": "fan_studio_visit", "template_id": "poster_style"},
    )
    assert response.status_code == 200
    assert response.json()["event_type"] == "fan_studio_visit"


def _tiny_png() -> bytes:
    from PIL import Image
    import io

    image = Image.new("RGB", (64, 64), color=(20, 10, 30))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()