from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from tests.conftest import finish_fan_job

client = TestClient(app)


@patch("app.gen.adapters.save_gen_settings", return_value={"gen_mode": "live", "updatedAt": "2026-06-14T00:00:00Z"})
def test_ops_put_gen_settings(mock_save):
    response = client.put("/ops/integrations/settings", json={"gen_mode": "live"})
    assert response.status_code == 200
    assert response.json()["gen_mode"] == "live"
    mock_save.assert_called_once_with(gen_mode_value="live")


@patch("app.gen.live_dispatch.submit_live_job", return_value="luma-gen-123")
@patch("app.gen.router.gen_mode", return_value="live")
@patch("app.gen.adapters.gen_mode", return_value="live")
@patch("app.gen.router.secret_configured", return_value=True)
@patch("app.gen.adapters.secret_configured", return_value=True)
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_long_remix_live_queues_luma(
    mock_count, mock_adapters_secret, mock_router_secret, mock_adapters_mode, mock_router_mode, mock_submit
):
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        response = client.post(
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
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    data = finish_fan_job(client, response)
    assert data["status"] == "queued_external"
    assert data["external_job_id"] == "luma-gen-123"
    assert data["gen_adapter"] == "luma"
    mock_submit.assert_called_once()


@patch("app.gen.webhooks.complete_from_remote_url")
def test_grok_webhook_completes(mock_complete):
    mock_complete.return_value = {"fan_job_id": "job-grok", "status": "complete"}

    with patch("app.gen.webhooks._get_job_record") as mock_get:
        mock_get.return_value = {
            "fan_job_id": "job-grok",
            "status": "queued_external",
            "gen_adapter": "grok_imagine",
        }
        response = client.post(
            "/gen/webhook/grok_imagine?fan_job_id=job-grok",
            json={
                "status": "done",
                "video": {"url": "https://example.com/grok.mp4", "duration": 6},
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "complete"
    mock_complete.assert_called_once()


@patch("app.gen.webhooks.complete_from_remote_url")
def test_kling_webhook_completes(mock_complete):
    mock_complete.return_value = {"fan_job_id": "job-kling", "status": "complete"}

    with patch("app.gen.webhooks._get_job_record") as mock_get:
        mock_get.return_value = {
            "fan_job_id": "job-kling",
            "status": "queued_external",
            "gen_adapter": "kling",
        }
        response = client.post(
            "/gen/webhook/kling?fan_job_id=job-kling",
            json={
                "task_status": "succeed",
                "data": {
                    "task_status": "succeed",
                    "task_result": {
                        "videos": [{"url": "https://example.com/kling.mp4", "duration": 5}],
                    },
                },
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "complete"
    mock_complete.assert_called_once()


@patch("app.gen.webhooks.complete_from_remote_url")
def test_luma_webhook_completes(mock_complete):
    mock_complete.return_value = {"fan_job_id": "job-1", "status": "complete"}

    with patch("app.gen.webhooks._get_job_record") as mock_get:
        mock_get.return_value = {
            "fan_job_id": "job-1",
            "status": "queued_external",
            "gen_adapter": "luma",
        }
        response = client.post(
            "/gen/webhook/luma?fan_job_id=job-1",
            json={
                "id": "luma-gen-123",
                "state": "completed",
                "assets": {"video": "https://example.com/out.mp4"},
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "complete"
    mock_complete.assert_called_once()


@patch("app.gen.clients.luma.get_api_key", return_value="test-luma-key")
def test_submit_luma_modify_video(mock_key):
    from app.gen.clients.luma import submit_luma_job

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"id": "gen-uuid-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.luma.httpx.Client", return_value=mock_client):
        job_id = submit_luma_job(
            fan_job_id="fan-1",
            payload={
                "output_mode": "long_remix",
                "input_video_url": "https://example.com/clip.mp4",
                "user_text": "psychedelic remix",
            },
        )

    assert job_id == "gen-uuid-1"
    posted = mock_client.post.call_args
    body = posted.kwargs["json"]
    assert body["generation_type"] == "modify_video"
    assert "callback_url" in body


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_video_edit(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_video_edit

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-edit-req-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_video_edit(
            video_url="https://example.com/clip.mp4",
            prompt="psychedelic neo-noir remix",
        )

    assert job_id == "xai-edit-req-1"
    posted = mock_client.post.call_args
    assert posted.args[0].endswith("/videos/edits")
    body = posted.kwargs["json"]
    assert body["model"] == "grok-imagine-video"
    assert body["video"]["url"] == "https://example.com/clip.mp4"


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_image_edit_uses_quality_model(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_image_edit

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-img-edit-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_image_edit(
            image_url="https://example.com/still.png",
            prompt="neo-noir poster restyle",
        )

    assert job_id == "xai-img-edit-1"
    body = mock_client.post.call_args.kwargs["json"]
    assert body["model"] == "grok-imagine-image-quality"
    assert body["image"]["url"] == "https://example.com/still.png"
    assert body["image"]["type"] == "image_url"


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_video_extension_with_file_id(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_video_extension

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-extend-file-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_video_extension(
            video_file_id="file_abc123",
            prompt="continue the trip",
            duration=8,
        )

    assert job_id == "xai-extend-file-1"
    body = mock_client.post.call_args.kwargs["json"]
    assert body["video"] == {"file_id": "file_abc123"}
    assert body["duration"] == 8


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_video_extension(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_video_extension

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-extend-req-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_video_extension(
            video_url="https://example.com/styled.mp4",
            prompt="continue the trip",
            duration=12,
        )

    assert job_id == "xai-extend-req-1"
    posted = mock_client.post.call_args
    assert posted.args[0].endswith("/videos/extensions")
    body = posted.kwargs["json"]
    assert body["model"] == "grok-imagine-video"
    assert body["duration"] == 10


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_video_extension_clamps_duration_to_ten(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_video_extension

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-extend-clamp"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        submit_grok_video_extension(
            video_url="https://example.com/styled.mp4",
            prompt="continue",
            duration=20,
        )

    assert mock_client.post.call_args.kwargs["json"]["duration"] == 10


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_scene_short_uses_edit(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_imagine_job

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-edit-scene-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_imagine_job(
            fan_job_id="fan-1",
            payload={
                "output_mode": "animated",
                "input_video_url": "https://example.com/slice.mp4",
                "user_text": "psychedelic remix",
                "duration_sec": 3,
                "gen_target_sec": 8,
            },
        )

    assert job_id == "xai-edit-scene-1"
    assert mock_client.post.call_args.args[0].endswith("/videos/edits")


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_long_remix_uses_edit(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_imagine_job

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-edit-req-2"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_imagine_job(
            fan_job_id="fan-1",
            payload={
                "output_mode": "long_remix",
                "input_video_url": "https://example.com/slice.mp4",
                "user_text": "psychedelic remix",
                "duration_sec": 30,
            },
        )

    assert job_id == "xai-edit-req-2"
    assert mock_client.post.call_args.args[0].endswith("/videos/edits")


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_imagine_image_to_video(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_imagine_job

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-vid-req-1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        job_id = submit_grok_imagine_job(
            fan_job_id="fan-1",
            payload={
                "output_mode": "animated",
                "input_image_url": "https://example.com/still.png",
                "user_text": "psychedelic neon pulse",
                "aspect": "9:16",
            },
        )

    assert job_id == "xai-vid-req-1"
    body = mock_client.post.call_args.kwargs["json"]
    assert body["model"] == "grok-imagine-video"
    assert body["image"]["url"] == "https://example.com/still.png"
    assert body["aspect_ratio"] == "9:16"
    assert body["resolution"] == "720p"


@patch("app.gen.clients.grok_imagine.get_api_key", return_value="test-xai-key")
def test_submit_grok_cinemascope_maps_16_9(mock_key):
    from app.gen.clients.grok_imagine import submit_grok_imagine_job

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"request_id": "xai-vid-req-2"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with patch("app.gen.clients.grok_imagine.httpx.Client", return_value=mock_client):
        submit_grok_imagine_job(
            fan_job_id="fan-1",
            payload={
                "output_mode": "animated",
                "input_image_url": "https://example.com/still.png",
                "aspect": "2.39:1",
                "gen_resolution": "480p",
                "style_id": "neo_noir",
            },
        )

    body = mock_client.post.call_args.kwargs["json"]
    assert body["aspect_ratio"] == "16:9"
    assert body["resolution"] == "480p"
    assert "neo-noir" in body["prompt"] or "neo_noir" in body["prompt"]


@patch("app.gen.live_dispatch.submit_live_job", return_value="xai-vid-req-99")
@patch("app.gen.router.gen_mode", return_value="live")
@patch("app.gen.adapters.gen_mode", return_value="live")
@patch("app.gen.router.secret_configured", return_value=True)
@patch("app.gen.adapters.secret_configured", return_value=True)
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_animated_live_queues_grok(
    mock_count, mock_adapters_secret, mock_router_secret, mock_adapters_mode, mock_router_mode, mock_submit
):
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch.object(
        settings, "creative_source_bucket", "maliburoad-creatives-source-test"
    ), patch(
        "app.gen.clients.common.presign_creative_source",
        return_value="https://example.com/source.png",
    ):
        response = client.post(
            "/fan/jobs",
            json={
                "workflow": "custom",
                "source_type": "still",
                "asset_id": "313f4e9a-6e2d-44d6-a1e3-7b547d2223d2",
                "template_id": "poster_style",
                "style_id": "neo_noir",
                "aspect": "9:16",
                "output_mode": "animated",
                "gen_adapter": "grok_imagine",
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    data = finish_fan_job(client, response)
    assert data["status"] == "queued_external"
    assert data["gen_adapter"] == "grok_imagine"
    mock_submit.assert_called_once()


@patch("app.gen.live_dispatch.submit_live_job", return_value="xai-remix-req-1")
@patch("app.gen.router.gen_mode", return_value="live")
@patch("app.gen.adapters.gen_mode", return_value="live")
@patch("app.gen.router.secret_configured", return_value=True)
@patch("app.gen.adapters.secret_configured", return_value=True)
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_long_remix_live_queues_grok(
    mock_count, mock_adapters_secret, mock_router_secret, mock_adapters_mode, mock_router_mode, mock_submit
):
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        response = client.post(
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
                "start_tc": "00:00:06.000",
                "end_tc": "00:00:11.000",
            },
        )
    assert response.status_code == 200
    data = finish_fan_job(client, response)
    assert data["status"] == "queued_external"
    assert data["gen_adapter"] == "grok_imagine"
    mock_submit.assert_called_once()


@patch("app.gen.live_dispatch._complete_from_staged_edit")
@patch("app.gen.live_dispatch.submit_grok_video_extension", side_effect=ValueError("Grok Imagine API error (400): bad video url"))
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_extend_submit_400_delivers_edit(mock_fetch, mock_extend, mock_complete_staged):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "done",
        "video": {"url": "https://example.com/edited.mp4", "duration": 8},
    }
    mock_complete_staged.return_value = {"fan_job_id": "fan-400", "status": FanJobStatus.COMPLETE.value}
    item = {
        "fan_job_id": "fan-400",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "edit",
            "extend_add_sec": 5,
            "extend_added_sec": 0,
            "planned_calls": 2,
            "prompt": "psychedelic remix",
            "current_sec": 0,
            "api_calls_used": 1,
            "extend_hops_used": 0,
            "last_request_id": "xai-edit-req-1",
            "staged_edit_key": "fan/fan-400/remix-edit.mp4",
            "staged_edit_file_id": "file_edit",
        },
    }

    with patch("app.gen.live_dispatch._stage_edit_for_extend"):
        result = _poll_grok_imagine(item, "xai-edit-req-1")
    assert result["status"] == FanJobStatus.COMPLETE.value
    mock_complete_staged.assert_called_once()


@patch("app.gen.live_dispatch.complete_from_remote_url")
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_extend_stall_completes_with_partial(mock_fetch, mock_complete):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "done",
        "video": {"url": "https://example.com/extended.mp4", "duration": 6},
    }
    mock_complete.return_value = {"fan_job_id": "fan-stall", "status": FanJobStatus.COMPLETE.value}
    item = {
        "fan_job_id": "fan-stall",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "extend",
            "extend_add_sec": 10,
            "extend_added_sec": 4,
            "planned_calls": 2,
            "prompt": "psychedelic remix",
            "current_sec": 10,
            "api_calls_used": 2,
            "extend_hops_used": 1,
            "last_request_id": "xai-extend-req-2",
        },
    }

    result = _poll_grok_imagine(item, "xai-extend-req-2")
    assert "grok_chain" not in result
    mock_complete.assert_called_once()
    assert mock_complete.call_args[0][1] == "https://example.com/extended.mp4"


@patch("app.gen.live_dispatch.complete_from_remote_url")
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_extend_poll_failed_delivers_last_combined(mock_fetch, mock_complete_remote):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "failed",
        "error": {
            "code": "invalid_argument",
            "message": "Input video must not exceed 15 seconds, got 17.7s",
        },
    }
    mock_complete_remote.return_value = {"fan_job_id": "fan-ext-fail", "status": FanJobStatus.COMPLETE.value}
    item = {
        "fan_job_id": "fan-ext-fail",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "extend",
            "extend_add_sec": 20,
            "extend_added_sec": 9,
            "edit_sec": 8,
            "current_sec": 17,
            "api_calls_used": 3,
            "extend_hops_used": 2,
            "last_request_id": "xai-extend-bad",
            "last_grok_video_url": "https://example.com/combined-17s.mp4",
            "staged_edit_key": "fan/fan-ext-fail/remix-edit.mp4",
            "staged_edit_file_id": "file_edit",
        },
    }

    result = _poll_grok_imagine(item, "xai-extend-bad")
    assert result["status"] == FanJobStatus.COMPLETE.value
    mock_complete_remote.assert_called_once()
    assert mock_complete_remote.call_args[0][1] == "https://example.com/combined-17s.mp4"


@patch("app.gen.live_dispatch._complete_from_staged_edit")
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_extend_poll_failed_delivers_edit_when_no_extend_growth(mock_fetch, mock_complete_staged):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "failed",
        "error": {"code": "invalid_argument", "message": "Duration must be between 2 and 10 seconds"},
    }
    mock_complete_staged.return_value = {"fan_job_id": "fan-ext-fail", "status": FanJobStatus.COMPLETE.value}
    item = {
        "fan_job_id": "fan-ext-fail",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "extend",
            "extend_add_sec": 20,
            "extend_added_sec": 0,
            "edit_sec": 8,
            "current_sec": 8,
            "api_calls_used": 2,
            "extend_hops_used": 1,
            "last_request_id": "xai-extend-bad",
            "staged_edit_key": "fan/fan-ext-fail/remix-edit.mp4",
            "staged_edit_file_id": "file_edit",
        },
    }

    result = _poll_grok_imagine(item, "xai-extend-bad")
    assert result["status"] == FanJobStatus.COMPLETE.value
    mock_complete_staged.assert_called_once()


@patch("app.gen.live_dispatch._stage_edit_for_extend")
@patch("app.gen.live_dispatch.submit_grok_video_extension", return_value="xai-extend-req-2")
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_extend_chains_second_hop_after_overshoot(mock_fetch, mock_extend, mock_stage):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "done",
        "video": {"url": "https://example.com/combined-17s.mp4", "duration": 17},
    }

    def _fake_stage(chain, _item, _url, **kwargs):
        chain["staged_input_sec"] = 15
        chain["staged_edit_file_id"] = "file_trimmed_15"

    mock_stage.side_effect = _fake_stage
    item = {
        "fan_job_id": "fan-cap",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "extend",
            "extend_add_sec": 20,
            "extend_added_sec": 0,
            "planned_calls": 3,
            "prompt": "psychedelic remix",
            "edit_sec": 8,
            "current_sec": 8,
            "api_calls_used": 2,
            "extend_hops_used": 1,
            "last_request_id": "xai-extend-req-1",
            "last_grok_video_url": "https://example.com/combined-15s.mp4",
            "staged_edit_file_id": "file_edit",
        },
    }

    result = _poll_grok_imagine(item, "xai-extend-req-1")

    assert result["status"] == FanJobStatus.QUEUED_EXTERNAL.value
    assert result["external_job_id"] == "xai-extend-req-2"
    mock_extend.assert_called_once()
    assert mock_extend.call_args.kwargs["duration"] == 10
    assert mock_extend.call_args.kwargs["video_file_id"] == "file_trimmed_15"


@patch("app.gen.live_dispatch._stage_edit_for_extend")
@patch("app.gen.live_dispatch.submit_grok_video_extension", return_value="xai-extend-req-9")
@patch("app.gen.live_dispatch.fetch_grok_video")
def test_poll_grok_remix_chains_extension(mock_fetch, mock_extend, mock_stage_edit):
    from app.fan.jobs import FanJobStatus
    from app.gen.live_dispatch import _poll_grok_imagine

    mock_fetch.return_value = {
        "status": "done",
        "video": {"url": "https://example.com/edited.mp4", "duration": 8},
    }
    item = {
        "fan_job_id": "fan-3",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "output_mode": "long_remix",
        "created_at": "2026-06-14T00:00:00Z",
        "grok_chain": {
            "mode": "extender",
            "phase": "edit",
            "extend_add_sec": 20,
            "extend_added_sec": 0,
            "planned_calls": 2,
            "prompt": "psychedelic remix",
            "current_sec": 0,
            "api_calls_used": 1,
            "extend_hops_used": 0,
            "last_request_id": "xai-edit-req-1",
        },
    }

    def _fake_stage(chain, _item, _url, **kwargs):
        chain["staged_edit_key"] = "fan/fan-3/remix-edit.mp4"
        chain["staged_edit_file_id"] = "file_test_edit"
        chain["staged_input_sec"] = 8

    mock_stage_edit.side_effect = _fake_stage
    result = _poll_grok_imagine(item, "xai-edit-req-1")
    assert result["status"] == FanJobStatus.QUEUED_EXTERNAL.value
    assert result["external_job_id"] == "xai-extend-req-9"
    assert result["grok_chain"]["phase"] == "extend"
    mock_extend.assert_called_once()
    assert mock_extend.call_args.kwargs["video_file_id"] == "file_test_edit"


@patch("app.gen.clients.runway.get_api_key", return_value="test-runway-key")
def test_poll_runway_completes(mock_key):
    from app.gen.live_dispatch import _poll_runway

    item = {
        "fan_job_id": "fan-2",
        "status": "queued_external",
        "gen_adapter": "runway",
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "status": "SUCCEEDED",
        "output": ["https://example.com/runway.mp4"],
    }
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = mock_response

    with patch("app.gen.clients.runway.httpx.Client", return_value=mock_client):
        with patch("app.gen.live_dispatch.complete_from_remote_url") as mock_complete:
            mock_complete.return_value = {**item, "status": "complete"}
            result = _poll_runway(item, "task-99")

    assert result["status"] == "complete"
    mock_complete.assert_called_once()