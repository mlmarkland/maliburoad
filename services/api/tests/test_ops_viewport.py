"""Director viewport — playback, hero mark, character frame capture."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.catalog import invalidate_fan_catalog_cache
from app.fan.mezzanine_pointer import invalidate_mezzanine_pointer_cache
from app.main import app
from app.ops.catalog import _write_overlay
from app.ops.characters import bootstrap_characters_from_enrichment

client = TestClient(app)

POINTER = {
    "status": "active",
    "active_profile": "v1-hls-standard",
    "active_prefix": "fan/film/mezzanine/v1-hls-standard/20260620T025757Z/",
    "master_playlist_key": "fan/film/mezzanine/v1-hls-standard/20260620T025757Z/master.m3u8",
    "source_key": "fan/film/source/MalibuRoad_MotionPicture.mp4",
}


def _persist_catalog(catalog):
    _write_overlay(catalog)
    invalidate_fan_catalog_cache()
    return catalog


@patch("app.ops.viewport._presign_get", return_value="https://example.com/film.mp4")
@patch("app.ops.viewport._mezzanine_source_key", return_value=POINTER["source_key"])
@patch("app.ops.viewport.load_active_mezzanine_pointer", return_value=POINTER)
def test_viewport_playback(mock_ptr, mock_source, mock_url):
    response = client.get("/ops/catalog/viewport")
    assert response.status_code == 200
    data = response.json()
    assert data["playback_url"] == "https://example.com/film.mp4"
    assert data["source_key"] == POINTER["source_key"]
    assert data["playlist_key"] == POINTER["master_playlist_key"]
    assert data["duration_sec"] > 0
    assert isinstance(data["hero_markers"], list)
    assert isinstance(data["scene_markers"], list)
    assert data["scene_count"] == len(data["scene_markers"])
    assert data["scene_count"] >= 1
    first = data["scene_markers"][0]
    assert "start_sec" in first and "end_sec" in first
    assert isinstance(data["tier_a_slots"], list)


@patch("app.ops.viewport.publish_catalog")
@patch("app.ops.viewport.load_active_mezzanine_pointer", return_value=POINTER)
def test_viewport_mark_hero_existing_scene(mock_ptr, mock_publish):
    mock_publish.side_effect = _persist_catalog
    response = client.post(
        "/ops/catalog/viewport/mark-hero",
        json={"timecode": "00:00:03", "title": "Opening beat"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["asset"]["ops"]["hero_scene"] is True
    assert data["asset"]["title"] == "Opening beat"
    assert data["summary"]["hero_count"] >= 1


@patch("app.ops.viewport.publish_catalog")
@patch("app.ops.viewport.load_active_mezzanine_pointer", return_value=POINTER)
def test_viewport_mark_hero_custom_slice(mock_ptr, mock_publish):
    mock_publish.side_effect = _persist_catalog
    response = client.post(
        "/ops/catalog/viewport/mark-hero",
        json={
            "timecode": "00:01:00",
            "start_tc": "00:00:58",
            "end_tc": "00:01:08",
        },
    )
    assert response.status_code == 200
    asset = response.json()["asset"]
    assert asset["start_tc"] == "00:00:58"
    assert asset["end_tc"] == "00:01:08"
    assert asset["ops"]["hero_scene"] is True


@patch("app.ops.viewport._put_creative_object")
@patch("app.ops.viewport._presign_get", return_value="https://example.com/anchor.jpg")
@patch("app.ops.viewport._presigned_source_url", return_value="https://example.com/source.mp4")
@patch("app.ops.viewport.resolve_ffmpeg", return_value=None)
@patch("app.ops.viewport._mezzanine_source_key", return_value=POINTER["source_key"])
@patch("app.ops.catalog.publish_catalog")
def test_viewport_capture_frame_assigns_anchor(mock_publish, mock_source, mock_ff, mock_presign, mock_url, mock_put):
    mock_publish.side_effect = _persist_catalog
    bootstrap_characters_from_enrichment()
    invalidate_fan_catalog_cache()
    chars = client.get("/ops/catalog/characters").json()["characters"]
    char_id = chars[0]["id"] if chars else "alex"

    response = client.post(
        "/ops/catalog/viewport/capture-frame",
        json={
            "timecode": "00:00:10",
            "character_id": char_id,
            "slot_id": "front",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["source_key"] == f"fan/characters/{char_id}/anchors/front.jpg"
    assert data["preview_url"] == "https://example.com/anchor.jpg"
    assert data["sheet"]["anchors_approved_count"] >= 1
    mock_put.assert_called_once()