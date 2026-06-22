from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from tests.conftest import finish_fan_job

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


def test_fan_short_link_serves_landing():
    response = client.get("/s/abc123")
    assert response.status_code == 200
    assert "Malibu Road" in response.text
    assert "/s/abc123" in response.text
    assert "og:url" in response.text
    assert "api.montgomerymarkland.com" not in response.text


def test_fan_share_card_not_found():
    response = client.get("/fan/share/missing-id/card")
    assert response.status_code == 404


@patch("app.fan.share.stream_derived_download")
@patch("app.fan.share.get_fan_job_record")
def test_fan_share_card_streams_media(mock_record, mock_stream):
    mock_record.return_value = {
        "fan_job_id": "job-card-1",
        "share_id": "sharecard1",
        "status": "complete",
        "outputs": ["fan/jobs/job-card-1/out.png"],
        "output_type": "image",
    }
    mock_stream.return_value = (lambda: iter([b"card-bytes"]), "image/png", "malibu-road-job-card-1.png")

    response = client.get("/fan/share/sharecard1/card")
    assert response.status_code == 200
    assert response.content == b"card-bytes"
    assert response.headers.get("content-type") == "image/png"
    assert response.headers.get("cache-control", "").startswith("public")
    assert response.headers.get("content-disposition") == "inline"


@patch("app.fan.share.stream_derived_download")
@patch("app.fan.share.get_fan_job_record")
def test_fan_share_page_uses_stable_card_url(mock_record, mock_stream):
    mock_record.return_value = {
        "fan_job_id": "job-card-2",
        "share_id": "sharecard2",
        "status": "complete",
        "outputs": ["fan/jobs/job-card-2/out.png"],
        "output_type": "image",
        "message": "Test fan creation",
    }
    mock_stream.return_value = (lambda: iter([b"x"]), "image/png", "out.png")

    with patch.object(settings, "api_public_url", "https://api.montgomerymarkland.com"):
        response = client.get("/fan/share/sharecard2")
        assert response.status_code == 200
        assert "og:image" in response.text
        assert "https://api.montgomerymarkland.com/fan/share/sharecard2/card" in response.text
        assert "amazonaws.com" not in response.text
        assert "example.com/preview" not in response.text


@patch("app.fan.worker._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_share_url_uses_canonical_not_api(mock_load, mock_presign, mock_put):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "canonical_url", "https://www.montgomerymarkland.com"):
        with patch.object(settings, "api_public_url", "https://api.montgomerymarkland.com"):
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
                share_url = created.json()["share_url"]
                assert share_url.startswith("https://www.montgomerymarkland.com/s/")
                assert "api.montgomerymarkland.com" not in share_url


def test_fan_event_logged():
    response = client.post(
        "/fan/events",
        json={"event_type": "fan_studio_visit", "template_id": "poster_style"},
    )
    assert response.status_code == 200
    assert response.json()["event_type"] == "fan_studio_visit"
    assert "maliburoad_visitor=" in response.headers.get("set-cookie", "")


def test_fan_job_history_requires_visitor_cookie(monkeypatch):
    from app.fan.visitor import parse_visitor_id

    def strict_require(cookie_header):
        visitor_id = parse_visitor_id(cookie_header)
        if not visitor_id:
            raise PermissionError("Visitor cookie required")
        return visitor_id

    monkeypatch.setattr("app.fan.visitor.require_visitor_id", strict_require)
    isolated = TestClient(app)
    response = isolated.get("/fan/jobs/history")
    assert response.status_code == 401


def test_fan_job_history_uses_gsi_when_available(monkeypatch):
    from app.fan import jobs as fan_jobs
    from tests.conftest import TEST_VISITOR_ID

    gsi_jobs = [
        {
            "fan_job_id": "gsi-job-1",
            "visitor_id": TEST_VISITOR_ID,
            "status": "complete",
            "created_at": "2026-06-22T10:00:00Z",
            "template_id": "poster_style",
            "style_id": "neo_noir",
        }
    ]
    from app.fan import fan_job_store

    monkeypatch.setattr(fan_job_store, "query_by_visitor", lambda visitor_id: gsi_jobs)
    from tests.conftest import visitor_headers

    history = client.get("/fan/jobs/history", headers=visitor_headers())
    assert history.status_code == 200
    ids = [row["fan_job_id"] for row in history.json()["jobs"]]
    assert "gsi-job-1" in ids


def test_fan_catalog_hero_pages_lists_seo_published():
    from unittest.mock import patch

    sample = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-seo-1",
                    "title": "Dawn Coast",
                    "thumb_key": "fan/thumbs/scene-seo-1.webp",
                    "ops": {
                        "seo_published": True,
                        "seo_slug": "dawn-coast",
                        "needs_review": False,
                    },
                    "metadata": {"marketing_blurb": "Sun-bleached opener"},
                },
                {
                    "id": "scene-draft",
                    "title": "Draft",
                    "ops": {"seo_published": False, "needs_review": True},
                },
            ]
        }
    }
    with patch("app.fan.catalog_api.load_fan_catalog", return_value=sample):
        response = client.get("/fan/catalog/hero-pages")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    assert data["pages"][0]["seo_slug"] == "dawn-coast"
    assert data["pages"][0]["path"] == "/scene/dawn-coast.html"


def test_fan_job_history_lists_visitor_jobs():
    from tests.conftest import TEST_VISITOR_ID, visitor_headers

    created = client.post(
        "/fan/jobs",
        headers=visitor_headers(),
        json={
            "template_id": "poster_style",
            "style_id": "neo_noir",
            "source_id": "onesheet",
            "aspect": "1:1",
        },
    )
    assert created.status_code == 200
    job_id = created.json()["fan_job_id"]

    history = client.get("/fan/jobs/history", headers=visitor_headers())
    assert history.status_code == 200
    data = history.json()
    assert any(row["fan_job_id"] == job_id for row in data["jobs"])


def test_fan_share_click_requires_fan_job_id():
    response = client.post(
        "/fan/events",
        json={"event_type": "fan_share_click", "channel": "x"},
    )
    assert response.status_code == 400

    ok = client.post(
        "/fan/events",
        json={
            "event_type": "fan_share_click",
            "channel": "x",
            "fan_job_id": "job-share-1",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["event_type"] == "fan_share_click"


@patch("app.fan.jobs.stream_derived_download")
@patch("app.fan.jobs._load_item")
def test_fan_job_download(mock_load, mock_stream):
    mock_load.return_value = {
        "fan_job_id": "job-dl-1",
        "status": "complete",
        "outputs": ["fan/jobs/job-dl-1/out.png"],
        "output_type": "image",
    }
    mock_stream.return_value = (lambda: iter([b"png-bytes"]), "image/png", "malibu-road-job-dl-1.png")

    response = client.get("/fan/jobs/job-dl-1/download")
    assert response.status_code == 200
    assert response.content == b"png-bytes"
    assert "attachment" in response.headers.get("content-disposition", "").lower()
    assert "malibu-road-job-dl-1.png" in response.headers.get("content-disposition", "")


def test_fan_studio_watch_event_logged():
    response = client.post(
        "/fan/events",
        json={
            "event_type": "fan_studio_watch_click",
            "channel": "tubi",
            "template_id": "meme_card",
            "fan_job_id": "job-test-watch",
        },
    )
    assert response.status_code == 200
    assert response.json()["event_type"] == "fan_studio_watch_click"


def test_fan_download_event_logged():
    response = client.post(
        "/fan/events",
        json={
            "event_type": "fan_download_click",
            "template_id": "meme_card",
            "fan_job_id": "job-test-download",
        },
    )
    assert response.status_code == 200
    assert response.json()["event_type"] == "fan_download_click"


def test_fan_catalog():
    response = client.get("/fan/catalog")
    assert response.status_code == 200
    data = response.json()
    assert data["assets"]["stills"]
    assert data["assets"]["scenes"]
    assert data["presets"]
    scene = data["assets"]["scenes"][0]
    assert "source_key" not in scene
    assert "mezzanine_playlist" not in scene
    assert "browse" in scene
    film = data["assets"]["film"]
    assert film["acts_mode"] == "placeholder_thirds"
    assert len(film["acts"]) == 3
    assert film["acts"][0]["era_label"] == "1960"


def test_browse_summary_counts_nine_cells():
    response = client.get("/fan/browse/summary")
    assert response.status_code == 200
    data = response.json()
    assert "counts" in data
    assert "A1.1" in data["counts"]
    assert sum(data["counts"].values()) > 0


def test_fan_presets():
    response = client.get("/fan/presets")
    assert response.status_code == 200
    presets = response.json()["presets"]
    assert len(presets) >= 1
    assert presets[0]["id"].startswith("preset-")


def test_fan_assets_decoder_header():
    base = client.get("/fan/assets?type=scene")
    unlocked = client.get("/fan/assets?type=scene", headers={"X-Decoder": "1"})
    assert base.status_code == 200
    assert unlocked.status_code == 200
    assert len(unlocked.json()["assets"]) >= len(base.json()["assets"])


def test_fan_assets_decoder_cookie():
    response = client.get(
        "/fan/assets?type=scene",
        headers={"Cookie": "maliburoad_decoder=1"},
    )
    assert response.status_code == 200
    assert response.json()["type"] == "scene"


def test_fan_assets_by_type():
    response = client.get("/fan/assets?type=still")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "still"
    assert len(data["assets"]) >= 1


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/thumb.webp")
def test_fan_asset_thumb(mock_thumb):
    response = client.get("/fan/assets/malibu-road-filmhub-4x3/thumb")
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "malibu-road-filmhub-4x3"
    assert data["url"] == "https://example.com/thumb.webp"


@patch("app.fan.worker._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_fan_job_preset_flow(mock_load, mock_presign, mock_put):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={"preset_id": "preset-onesheet-neo-noir-9x16"},
        )
        assert created.status_code == 200
        data = created.json()
        assert data["preset_id"] == "preset-onesheet-neo-noir-9x16"
        assert data["template_id"] == "poster_style"

        fetched = client.get(f"/fan/jobs/{data['fan_job_id']}")
        assert fetched.status_code == 200
        assert fetched.json()["status"] == "complete"


@patch("app.fan.worker._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_fan_job_custom_workflow(mock_load, mock_presign, mock_put):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "onesheet",
                "asset_id": "malibu-road-filmhub-4x3",
                "template_id": "poster_style",
                "style_id": "neo_noir",
                "aspect": "1:1",
            },
        )
        assert created.status_code == 200
        assert created.json()["workflow"] == "custom"


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=99)
def test_fan_job_rate_limit_cors_origin(mock_count):
    response = client.post(
        "/fan/jobs",
        json={"preset_id": "preset-onesheet-neo-noir-9x16"},
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 429
    assert response.headers.get("access-control-allow-origin") == "https://www.montgomerymarkland.com"


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_rate_limit_status_empty(mock_count):
    response = client.get(
        "/fan/rate-limit",
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["limit"] == settings.fan_rate_limit_per_hour
    assert data["used"] == 0
    assert data["remaining"] == settings.fan_rate_limit_per_hour
    assert data["window_hours"] == 1
    assert data["resets_at"] is None
    assert response.headers.get("access-control-allow-origin") == "https://www.montgomerymarkland.com"


@patch("app.fan.rate_limit._recent_job_timestamps_for_ip")
def test_fan_rate_limit_status_partial(mock_timestamps):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    mock_timestamps.return_value = [now - timedelta(minutes=12), now - timedelta(minutes=5)]
    response = client.get("/fan/rate-limit")
    assert response.status_code == 200
    data = response.json()
    assert data["used"] == 2
    assert data["remaining"] == settings.fan_rate_limit_per_hour - 2
    assert data["resets_at"] is not None


def test_sort_scenes_reviewed_heroes_first():
    from app.fan.catalog_api import _sort_scenes

    scenes = [
        {"id": "regular", "ops": {}},
        {"id": "hero-draft", "ops": {"hero_scene": True, "hero_rank": 1, "needs_review": True}},
        {"id": "hero-live", "ops": {"hero_scene": True, "hero_rank": 2, "needs_review": False}},
    ]
    ordered = _sort_scenes(scenes)
    assert [s["id"] for s in ordered] == ["hero-live", "hero-draft", "regular"]


def test_fan_job_plan_resolved_prompt_advanced():
    response = client.post(
        "/fan/jobs/plan",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "long_remix",
            "gen_adapter": "grok_imagine",
            "user_text": "Neon rain on the coast highway",
        },
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["resolved_prompt"]
    assert "Neon rain" in data["resolved_prompt"]
    assert data["prompt_source"] in {"user_text", "template", "default"}
    assert data["prompt_max_length"] == 380


def test_fan_job_plan_short_video_no_resolved_prompt():
    response = client.post(
        "/fan/jobs/plan",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "short_video",
            "start_tc": "00:00:06",
            "end_tc": "00:00:11",
        },
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 200
    assert response.json()["resolved_prompt"] is None


def test_fan_job_plan_grok_scene_extender():
    response = client.post(
        "/fan/jobs/plan",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "long_remix",
            "gen_adapter": "grok_imagine",
            "gen_extend_sec": 10,
        },
        headers={"Origin": "https://www.montgomerymarkland.com"},
    )
    assert response.status_code == 200
    progress = response.json()["grok_progress"]
    assert progress["applicable"] is True
    assert progress["planned_calls"] == 2
    assert len(progress["steps"]) == 3
    assert "extend" in progress["summary"].lower() or "+10s extend" in progress["summary"]


def test_fan_job_plan_static_not_applicable():
    response = client.post(
        "/fan/jobs/plan",
        json={
            "workflow": "custom",
            "source_type": "still",
            "asset_id": "313f4e9a-6e2d-44d6-a1e3-7b547d2223d2",
            "template_id": "meme_card",
            "style_id": "classic",
            "aspect": "1:1",
            "output_mode": "static",
        },
    )
    assert response.status_code == 200
    progress = response.json()["grok_progress"]
    assert progress["applicable"] is False


def test_fan_job_poll_includes_grok_progress():
    with patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "2.39:1",
                "output_mode": "long_remix",
                "gen_adapter": "grok_imagine",
                "gen_extend_sec": 10,
            },
        )
    assert created.status_code == 200
    job_id = created.json()["fan_job_id"]
    polled = client.get(f"/fan/jobs/{job_id}")
    assert polled.status_code == 200
    progress = polled.json().get("grok_progress")
    assert progress is not None
    assert progress["applicable"] is True
    assert progress["planned_calls"] == 2


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
@patch("app.fan.mezzanine_extract.resolve_ffmpeg", return_value=None)
@patch("app.fan.mezzanine_extract._load_source_bytes")
@patch("app.fan.mezzanine_extract._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
def test_fan_job_scene_short_video(mock_presign, mock_put, mock_load, mock_ff, mock_count):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch.object(
        settings, "fan_extract_mode", "stub"
    ):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "output_mode": "short_video",
                "audio_mode": "retain_if_supported",
            },
        )
        data = finish_fan_job(client, created)
        assert data["status"] == "complete"
        assert data["output_mode"] == "short_video"
        assert data["preview_url"]


def test_fan_asset_timeline():
    response = client.get("/fan/assets/scene-002/timeline")
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "scene-002"
    assert data["default"]["start_tc"] == "00:00:06"
    assert data["default"]["end_tc"] == "00:00:11"
    assert data["max_slice_sec"] == 60
    assert data["grok_short_video_max_sec"] == 8.7
    assert "mezzanine_playlist" not in data


def test_custom_animated_clamps_scene_slice_to_grok_max():
    from app.fan.catalog_api import resolve_custom_job
    from app.gen.clients.grok_imagine import GROK_EDIT_MAX_SEC, plan_grok_video_chain, validate_grok_job_fields

    fields = resolve_custom_job(
        source_type="scene",
        asset_id="scene-115",
        template_id="scene_clip",
        style_id="raw",
        aspect="16:9",
        output_mode="animated",
        gen_adapter="grok_imagine",
        gen_target_sec=10,
        decoder_unlocked=False,
    )
    assert fields["duration_sec"] <= GROK_EDIT_MAX_SEC + 0.05
    assert fields["gen_target_sec"] is None
    validate_grok_job_fields(fields)
    assert plan_grok_video_chain(fields)["planned_calls"] == 1


def test_custom_long_remix_keeps_full_scene_slice():
    from app.fan.catalog_api import resolve_custom_job

    fields = resolve_custom_job(
        source_type="scene",
        asset_id="scene-115",
        template_id="scene_clip",
        style_id="raw",
        aspect="16:9",
        output_mode="long_remix",
        gen_adapter="grok_imagine",
        gen_extend_sec=10,
        decoder_unlocked=False,
    )
    assert float(fields["duration_sec"]) > 8.7


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/thumb.webp")
def test_fan_asset_thumbs_batch(mock_thumb):
    response = client.get("/fan/assets/thumbs?ids=scene-001,scene-002,missing-id")
    assert response.status_code == 200
    data = response.json()
    assert len(data["thumbs"]) == 2
    assert len(data["errors"]) == 1
    assert data["errors"][0]["asset_id"] == "missing-id"


@patch("app.fan.worker._put_derived_object")
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_fan_job_custom_slice(mock_load, mock_presign, mock_put):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "start_tc": "00:00:07",
                "end_tc": "00:00:10",
            },
        )
        assert created.status_code == 200
        job_id = created.json()["fan_job_id"]
        fetched = client.get(f"/fan/jobs/{job_id}")
        assert fetched.status_code == 200
        data = fetched.json()
        assert data["start_tc"] == "00:00:07"
        assert data["end_tc"] == "00:00:10"
        assert data["duration_sec"] == 3.0


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_slice_out_of_bounds(mock_count):
    response = client.post(
        "/fan/jobs",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "9:16",
            "start_tc": "00:00:00",
            "end_tc": "00:00:10",
        },
    )
    assert response.status_code == 400


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_slice_pair_required(mock_count):
    response = client.post(
        "/fan/jobs",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "9:16",
            "start_tc": "00:00:07",
        },
    )
    assert response.status_code in {400, 422}


def test_fan_gen_capabilities():
    response = client.get("/fan/gen/capabilities")
    assert response.status_code == 200
    data = response.json()
    assert "grok_imagine" in [a["id"] for a in data["adapters"]]
    assert "midjourney" not in [a["id"] for a in data["adapters"]]
    assert "long_remix" in data["external_output_modes"]
    assert "short_video" not in data["external_output_modes"]
    grok = next(a for a in data["adapters"] if a["id"] == "grok_imagine")
    assert grok["prompt_supported"] is True
    assert grok["prompt_max_length"] == 500
    assert "configured" in grok
    assert "webhook_path" in grok
    assert grok["webhook_path"] == "/gen/webhook/grok_imagine"
    kling = next(a for a in data["adapters"] if a["id"] == "kling")
    assert kling["prompt_supported"] is True


def test_fan_catalog_lite_omits_scenes():
    response = client.get("/fan/catalog?lite=1")
    assert response.status_code == 200
    data = response.json()
    assert data["assets"]["scenes"] == []
    assert data["assets"]["scene_count"] >= 1
    assert len(data["assets"]["stills"]) >= 1


def test_fan_assets_quick_scenes():
    response = client.get("/fan/assets?type=scene&quick=1")
    assert response.status_code == 200
    data = response.json()
    assert len(data["assets"]) <= 7
    assert all(not asset.get("is_spoiler") for asset in data["assets"])


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_gen_prompt_optional_for_scene_clip(mock_count):
    response = client.post(
        "/fan/jobs",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "animated",
            "gen_adapter": "grok_imagine",
        },
    )
    assert response.status_code == 200


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_gen_prompt_max_length(mock_count):
    response = client.post(
        "/fan/jobs",
        json={
            "workflow": "custom",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "long_remix",
            "gen_adapter": "grok_imagine",
            "user_text": "x" * 501,
        },
    )
    assert response.status_code == 400


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
@patch("app.fan.jobs.presigned_preview_url", return_value="https://example.com/clip.mp4")
@patch("app.fan.mezzanine_extract.process_mezzanine_extract_job")
def test_fan_job_short_video_mezzanine_extract(mock_extract, mock_presign, mock_count):
    def _fake_extract(item):
        item.update(
            {
                "outputs": [f"fan/{item['fan_job_id']}/clip-scene-002.mp4"],
                "output_type": "video",
                "preview_url": "https://example.com/clip.mp4",
                "message": "Scene clip ready — 5s MP4 with original audio.",
            }
        )
        return item

    mock_extract.side_effect = _fake_extract

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "output_mode": "short_video",
                "audio_mode": "retain_if_supported",
            },
        )
        data = finish_fan_job(client, created)
        assert data["status"] == "complete"
        assert data["output_mode"] == "short_video"
        assert data["preview_url"]
        assert "MP4" in (data.get("message") or "")
        mock_extract.assert_called_once()


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
@patch("app.gen.webhooks.complete_from_remote_url")
@patch("app.gen.live_dispatch.submit_live_job", return_value="luma-test-gen-1")
@patch("app.gen.adapters.gen_mode", return_value="live")
@patch("app.gen.router.gen_mode", return_value="live")
@patch("app.fan.worker._put_derived_object")
@patch("app.fan.worker.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._load_source_bytes")
def test_gen_webhook_completes_job(
    mock_load,
    mock_presign,
    mock_put,
    mock_router_gen_mode,
    mock_adapters_gen_mode,
    mock_submit,
    mock_remote,
    mock_count,
):
    mock_load.return_value = _tiny_png()
    def _fake_complete(item, url, **kwargs):
        from app.fan.jobs import _memory_jobs, _save

        item = {
            **item,
            "status": "complete",
            "preview_url": "https://example.com/preview.mp4",
            "output_type": "video",
            "outputs": [f"fan/{item['fan_job_id']}/luma-derived.mp4"],
        }
        _save(item)
        return item

    mock_remote.side_effect = _fake_complete

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        with patch("app.gen.adapters.secret_configured", return_value=True):
            with patch("app.gen.router.secret_configured", return_value=True):
                created = client.post(
                    "/fan/jobs",
                    json={
                        "workflow": "custom",
                        "source_type": "scene",
                        "asset_id": "scene-002",
                        "template_id": "scene_clip",
                        "style_id": "raw",
                        "aspect": "9:16",
                        "output_mode": "long_remix",
                        "gen_adapter": "luma",
                    },
                )
                assert created.status_code == 200
                job_id = created.json()["fan_job_id"]
                assert created.json()["status"] == "queued"
                queued = client.get(f"/fan/jobs/{job_id}")
                assert queued.status_code == 200
                assert queued.json()["status"] == "queued_external"
                assert queued.json()["gen_adapter"] == "luma"

                webhook = client.post(
                    "/gen/webhook/luma?fan_job_id=" + job_id,
                    json={
                        "id": "luma-test-gen-1",
                        "state": "completed",
                        "assets": {"video": "https://example.com/remix.mp4"},
                    },
                )
                assert webhook.status_code == 200
                assert webhook.json()["status"] == "complete"

                fetched = client.get(f"/fan/jobs/{job_id}")
                assert fetched.status_code == 200
                assert fetched.json()["status"] == "complete"
                assert fetched.json()["preview_url"]


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_film_timeline_requires_decoder(mock_count):
    response = client.get("/fan/assets/__film_full__/timeline")
    assert response.status_code == 403


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_film_timeline_unlocked(mock_count):
    response = client.get(
        "/fan/assets/__film_full__/timeline",
        headers={"X-Decoder": "1"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "__film_full__"
    assert data["max_slice_sec"] == 600


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
@patch("app.fan.worker.presigned_preview_url", return_value="https://example.com/preview.png")
@patch("app.fan.worker._put_derived_object")
@patch("app.fan.worker._load_source_bytes")
def test_fan_job_film_long_remix(mock_load, mock_put, mock_presign, mock_count):
    mock_load.return_value = _tiny_png()

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "film",
                "asset_id": "__film_full__",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "output_mode": "long_remix",
            },
            headers={"X-Decoder": "1"},
        )
        data = finish_fan_job(client, created)
        assert data["status"] == "complete"
        assert data["gen_adapter"]


def test_fan_job_preset_custom_exclusive():
    response = client.post(
        "/fan/jobs",
        json={
            "preset_id": "preset-onesheet-neo-noir-9x16",
            "workflow": "custom",
            "source_type": "onesheet",
            "asset_id": "malibu-road-filmhub-4x3",
            "template_id": "poster_style",
            "style_id": "neo_noir",
        },
    )
    assert response.status_code in {400, 422}


@patch("app.fan.jobs._schedule_fan_job_processing")
@patch("app.fan.jobs._save")
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_enqueue_schedules_async_processing(mock_count, mock_save, mock_schedule):
    with patch.object(settings, "use_dynamodb", True):
        created = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "output_mode": "long_remix",
                "gen_adapter": "grok_imagine",
            },
        )
    assert created.status_code == 200
    assert created.json()["status"] == "queued"
    mock_schedule.assert_called_once_with(created.json()["fan_job_id"])


@patch("app.fan.jobs._maybe_process")
@patch("app.fan.jobs._load_item")
@patch("app.fan.jobs._schedule_fan_job_processing")
@patch("app.fan.jobs._save")
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_get_queued_skips_heavy_process_when_dynamodb(
    mock_count, mock_save, mock_schedule, mock_load, mock_maybe
):
    mock_load.return_value = {
        "fan_job_id": "job-queued-1",
        "template_id": "poster_style",
        "style_id": "neo_noir",
        "status": "queued",
        "created_at": "2026-06-15T00:00:00Z",
        "outputs": [],
    }
    with patch.object(settings, "use_dynamodb", True):
        fetched = client.get("/fan/jobs/job-queued-1")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "queued"
    mock_maybe.assert_not_called()


def test_lambda_handler_process_fan_job_event():
    from app.fan import jobs as fan_jobs
    from app.main import handler

    fan_jobs._memory_jobs.clear()
    fan_jobs._save(
        {
            "fan_job_id": "job-async-1",
            "share_id": "share1",
            "share_url": "https://example.com/s/1",
            "template_id": "poster_style",
            "style_id": "neo_noir",
            "status": "queued",
            "created_at": "2026-06-15T00:00:00Z",
            "source_type": "still",
            "catalog_asset_id": "malibu-road-filmhub-4x3",
            "source_key": "fan/onesheets/test.jpg",
            "source_id": "malibu-road-filmhub-4x3",
            "aspect": "9:16",
            "output_mode": "static",
            "audio_mode": "retain_if_supported",
            "outputs": [],
        }
    )
    with patch.object(fan_jobs, "_maybe_process", side_effect=lambda item: item) as mock_process:
        result = handler({"maliburoad_action": "process_fan_job", "fan_job_id": "job-async-1"}, None)
    assert result == {"ok": True}
    mock_process.assert_called_once()


def test_fan_guided_remix_presets():
    response = client.get("/fan/guided-remix/presets")
    assert response.status_code == 200
    data = response.json()
    ids = {preset["id"] for preset in data["presets"]}
    assert "dream-logic" in ids
    assert "mkultra-fever" not in ids
    assert any(scope["id"] == "short" for scope in data["scopes"])
    assert any(scope["id"] == "whole_film" and not scope["enabled"] for scope in data["scopes"])


def test_fan_guided_remix_presets_decoder_unlocked():
    response = client.get("/fan/guided-remix/presets", headers={"x-decoder": "1"})
    assert response.status_code == 200
    ids = {preset["id"] for preset in response.json()["presets"]}
    assert "mkultra-fever" in ids


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_guided_workflow(mock_count):
    created = client.post(
        "/fan/jobs",
        json={
            "workflow": "guided",
            "guided_preset_id": "dream-logic",
            "guided_scope": "short",
            "aspect": "2.39:1",
            "gen_resolution": "720p",
        },
    )
    assert created.status_code == 200
    data = created.json()
    assert data["workflow"] == "guided"
    assert data["guided_preset_id"] == "dream-logic"
    assert data["guided_scope"] == "short"
    assert data["output_mode"] == "animated"
    assert data["status"] == "queued"


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_fan_job_quick_workflow(mock_count):
    created = client.post(
        "/fan/jobs",
        json={
            "workflow": "quick",
            "source_type": "scene",
            "asset_id": "scene-002",
            "template_id": "scene_clip",
            "style_id": "raw",
            "aspect": "2.39:1",
            "output_mode": "animated",
            "gen_adapter": "grok_imagine",
            "gen_resolution": "720p",
            "user_text": "slow drift",
        },
    )
    assert created.status_code == 200
    data = created.json()
    assert data["status"] == "queued"


def _tiny_png() -> bytes:
    from PIL import Image
    import io

    image = Image.new("RGB", (64, 64), color=(20, 10, 30))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()