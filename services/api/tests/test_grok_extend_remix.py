from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.fan.jobs import (
    MAX_CHAIN_DEPTH,
    FanJobStatus,
    _build_extend_fields,
    _save,
    _validate_extend_parent,
    enqueue_fan_job,
)
from app.fan.jobs import FanJobIn
from app.main import app
from tests.conftest import TEST_VISITOR_ID, finish_fan_job, visitor_headers

client = TestClient(app)


def _parent_job(
    *,
    fan_job_id: str = "parent-job-1",
    visitor_id: str = TEST_VISITOR_ID,
    status: str = FanJobStatus.COMPLETE.value,
    output_mode: str = "long_remix",
    chain_depth: int = 0,
    output_key: str | None = None,
) -> dict:
    key = output_key or f"fan/{fan_job_id}/grok_imagine-derived.mp4"
    return {
        "fan_job_id": fan_job_id,
        "share_id": "share-parent",
        "share_url": "https://example.com/s/share-parent",
        "template_id": "scene_clip",
        "style_id": "raw",
        "status": status,
        "created_at": "2026-06-21T12:00:00Z",
        "visitor_id": visitor_id,
        "workflow": "custom",
        "source_type": "scene",
        "catalog_asset_id": "scene-002",
        "scene_id": "scene-002",
        "aspect": "9:16",
        "output_mode": output_mode,
        "audio_mode": "retain_if_supported",
        "gen_adapter": "grok_imagine",
        "start_tc": "00:01:00",
        "end_tc": "00:01:08",
        "outputs": [key],
        "output_type": "video",
        "preview_url": "https://example.com/preview.mp4",
        "chain_depth": chain_depth,
        "client_ip": "127.0.0.1",
    }


def test_validate_extend_parent_success():
    parent = _parent_job()
    key = _validate_extend_parent(parent, TEST_VISITOR_ID)
    assert key == f"fan/{parent['fan_job_id']}/grok_imagine-derived.mp4"


def test_validate_extend_parent_wrong_visitor():
    parent = _parent_job(visitor_id="22222222-2222-4222-8222-222222222222")
    with pytest.raises(PermissionError, match="Not your remix"):
        _validate_extend_parent(parent, TEST_VISITOR_ID)


def test_validate_extend_parent_not_complete():
    parent = _parent_job(status=FanJobStatus.QUEUED.value)
    with pytest.raises(ValueError, match="Parent job not complete"):
        _validate_extend_parent(parent, TEST_VISITOR_ID)


def test_validate_extend_parent_invalid_output_key():
    parent = _parent_job(output_key="fan/other-job/out.mp4")
    with pytest.raises(ValueError, match="Invalid parent output"):
        _validate_extend_parent(parent, TEST_VISITOR_ID)


def test_validate_extend_parent_static_rejected():
    parent = _parent_job(output_mode="static", output_key="fan/parent-job-1/out.png")
    with pytest.raises(ValueError, match="Extend only supported"):
        _validate_extend_parent(parent, TEST_VISITOR_ID)


def test_build_extend_fields_inherits_parent_and_forces_grok():
    parent = _parent_job()
    output_key = parent["outputs"][0]
    fields = _build_extend_fields(FanJobIn(source_job_id=parent["fan_job_id"]), parent, output_key)
    assert fields["template_id"] == "scene_clip"
    assert fields["scene_id"] == "scene-002"
    assert fields["output_mode"] == "long_remix"
    assert fields["gen_adapter"] == "grok_imagine"
    assert fields["extend_parent_output_key"] == output_key
    assert "start_tc" not in fields
    assert "end_tc" not in fields


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_enqueue_extend_sets_lineage_fields(mock_count):
    parent = _parent_job()
    _save(parent)

    created = client.post(
        "/fan/jobs",
        headers=visitor_headers(),
        json={"source_job_id": parent["fan_job_id"]},
    )
    assert created.status_code == 200
    child_id = created.json()["fan_job_id"]

    from app.fan import jobs as fan_jobs

    stored = fan_jobs._load_item(child_id)
    assert stored["source_job_id"] == parent["fan_job_id"]
    assert stored["root_job_id"] == parent["fan_job_id"]
    assert stored["chain_depth"] == 1
    assert stored["extend_parent_output_key"] == parent["outputs"][0]
    assert stored["gen_adapter"] == "grok_imagine"
    assert stored.get("start_tc") is None
    assert stored.get("end_tc") is None


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_enqueue_extend_rejects_chain_depth_limit(mock_count):
    parent = _parent_job(chain_depth=MAX_CHAIN_DEPTH)
    _save(parent)

    created = client.post(
        "/fan/jobs",
        headers=visitor_headers(),
        json={"source_job_id": parent["fan_job_id"]},
    )
    assert created.status_code == 400
    assert "chain depth" in created.json()["detail"].lower()


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_enqueue_extend_rejects_foreign_parent(mock_count):
    parent = _parent_job(visitor_id="22222222-2222-4222-8222-222222222222")
    _save(parent)

    created = client.post(
        "/fan/jobs",
        headers=visitor_headers(),
        json={"source_job_id": parent["fan_job_id"]},
    )
    assert created.status_code == 403
    assert created.json()["detail"] == "Not your remix"


@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_extend_history_includes_lineage(mock_count):
    parent = _parent_job()
    _save(parent)

    created = client.post(
        "/fan/jobs",
        headers=visitor_headers(),
        json={"source_job_id": parent["fan_job_id"]},
    )
    assert created.status_code == 200
    child_id = created.json()["fan_job_id"]

    history = client.get("/fan/jobs/history", headers=visitor_headers())
    assert history.status_code == 200
    row = next(item for item in history.json()["jobs"] if item["fan_job_id"] == child_id)
    assert row["source_job_id"] == parent["fan_job_id"]
    assert row["root_job_id"] == parent["fan_job_id"]
    assert row["chain_depth"] == 1


@patch("app.gen.live_dispatch.submit_grok_imagine_job", return_value="xai-extend-parent-1")
@patch("app.gen.live_dispatch.extend_from_parent_output", return_value="https://example.com/parent-input.mp4")
@patch("app.gen.router.gen_mode", return_value="live")
@patch("app.gen.adapters.gen_mode", return_value="live")
@patch("app.gen.router.secret_configured", return_value=True)
@patch("app.gen.adapters.secret_configured", return_value=True)
@patch("app.fan.rate_limit.count_recent_jobs_for_ip", return_value=0)
def test_extend_live_dispatch_uses_parent_output(
    mock_count,
    mock_adapters_secret,
    mock_router_secret,
    mock_adapters_mode,
    mock_router_mode,
    mock_parent_input,
    mock_submit,
):
    parent = _parent_job()
    _save(parent)

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        response = client.post(
            "/fan/jobs",
            headers=visitor_headers(),
            json={"source_job_id": parent["fan_job_id"]},
        )
    assert response.status_code == 200
    data = finish_fan_job(client, response)
    assert data["status"] == "queued_external"
    mock_parent_input.assert_called_once()
    mock_submit.assert_called_once()
    payload = mock_submit.call_args.kwargs["payload"]
    assert payload["input_video_url"] == "https://example.com/parent-input.mp4"


@patch("app.gen.live_dispatch._prepare_extend_stage_bytes", return_value=(b"trimmed", 8.0))
@patch("app.gen.live_dispatch._download_parent_output_bytes", return_value=b"parent-mp4")
@patch("app.gen.live_dispatch.presigned_preview_url", return_value="https://example.com/staged.mp4")
def test_extend_from_parent_output_stages_trimmed_input(mock_presign, mock_download, mock_trim):
    from app.gen.live_dispatch import extend_from_parent_output

    mock_s3 = MagicMock()
    with patch("boto3.client", return_value=mock_s3):
        with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
            url = extend_from_parent_output(
                {
                    "fan_job_id": "child-job-1",
                    "extend_parent_output_key": "fan/parent-job-1/grok_imagine-derived.mp4",
                }
            )

    assert url == "https://example.com/staged.mp4"
    mock_download.assert_called_once_with("fan/parent-job-1/grok_imagine-derived.mp4")
    mock_trim.assert_called_once()
    mock_s3.put_object.assert_called_once()
    put_kwargs = mock_s3.put_object.call_args.kwargs
    assert put_kwargs["Key"] == "fan/child-job-1/extend-parent-input.mp4"
    assert put_kwargs["Body"] == b"trimmed"


def test_enqueue_extend_direct_helper_sets_meta():
    parent = _parent_job()
    _save(parent)

    with patch("app.fan.jobs._schedule_fan_job_processing"):
        with patch("app.fan.rate_limit.check_rate_limit"):
            out = enqueue_fan_job(
                FanJobIn(source_job_id=parent["fan_job_id"]),
                client_ip="127.0.0.1",
                cookie_header=f"maliburoad_visitor={TEST_VISITOR_ID}",
            )

    from app.fan import jobs as fan_jobs

    stored = fan_jobs._load_item(out.fan_job_id)
    assert stored["source_job_id"] == parent["fan_job_id"]
    assert stored["chain_depth"] == 1