"""Mezzanine pointer overlay — green S3 authority."""

from unittest.mock import patch

from app.fan.catalog import invalidate_fan_catalog_cache, load_fan_catalog
from app.fan.mezzanine_pointer import apply_mezzanine_pointer


POINTER = {
    "status": "active",
    "active_profile": "v1-hls-standard",
    "active_prefix": "fan/film/mezzanine/v1-hls-standard/20260620T025757Z/",
    "master_playlist_key": "fan/film/mezzanine/v1-hls-standard/20260620T025757Z/master.m3u8",
    "source_key": "fan/film/source/MalibuRoad_MotionPicture.mp4",
}

CATALOG_STUB = {
    "assets": {
        "film": {
            "mezzanine": {
                "id": "mezzanine-feature-v1",
                "playlist_key": "fan/film/mezzanine/master.m3u8",
                "duration_sec": 5914.0,
                "source_key": "fan/film/source/MalibuRoad_MotionPicture.mp4",
            }
        },
        "scenes": [
            {
                "id": "scene-001",
                "slice_mode": "mezzanine",
                "mezzanine_playlist": "fan/film/mezzanine/master.m3u8",
            }
        ],
    }
}


def test_apply_pointer_updates_film_and_scenes():
    with patch("app.fan.mezzanine_pointer.load_active_mezzanine_pointer", return_value=POINTER):
        out = apply_mezzanine_pointer(CATALOG_STUB)
    assert (
        out["assets"]["film"]["mezzanine"]["playlist_key"]
        == POINTER["master_playlist_key"]
    )
    assert out["assets"]["film"]["mezzanine"]["active_profile"] == "v1-hls-standard"
    assert out["assets"]["scenes"][0]["mezzanine_playlist"] == POINTER["master_playlist_key"]


@patch("app.fan.catalog.download_fan_catalog_from_s3", return_value=None)
@patch("app.fan.mezzanine_pointer.load_active_mezzanine_pointer", return_value=POINTER)
def test_load_fan_catalog_applies_pointer_over_bundle(mock_ptr, mock_s3):
    invalidate_fan_catalog_cache()
    catalog = load_fan_catalog()
    mezz = catalog["assets"]["film"]["mezzanine"]
    assert mezz["playlist_key"] == POINTER["master_playlist_key"]
    assert mezz.get("active_profile") == "v1-hls-standard"


@patch("app.fan.catalog.download_fan_catalog_from_s3")
@patch("app.fan.mezzanine_pointer.load_active_mezzanine_pointer", return_value=POINTER)
def test_load_fan_catalog_prefers_s3(mock_ptr, mock_s3):
    remote = {
        "assets": {
            "film": {"mezzanine": {"duration_sec": 6000.0, "playlist_key": "legacy.m3u8"}},
            "scenes": [],
        }
    }
    mock_s3.return_value = remote
    invalidate_fan_catalog_cache()
    catalog = load_fan_catalog()
    assert catalog["assets"]["film"]["mezzanine"]["duration_sec"] == 6000.0
    assert (
        catalog["assets"]["film"]["mezzanine"]["playlist_key"]
        == POINTER["master_playlist_key"]
    )


def test_catalog_api_exposes_active_profile():
    from fastapi.testclient import TestClient
    from app.main import app

    with patch("app.fan.mezzanine_pointer.load_active_mezzanine_pointer", return_value=POINTER):
        with patch("app.fan.catalog.download_fan_catalog_from_s3", return_value=None):
            invalidate_fan_catalog_cache()
            client = TestClient(app)
            response = client.get("/fan/catalog?lite=1")
    assert response.status_code == 200
    mezz = response.json()["assets"]["film"]["mezzanine"]
    assert mezz.get("active_profile") == "v1-hls-standard"