from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.fan.jobs import FanJobStatus
from app.main import app

client = TestClient(app)


def _seed_complete_fan_job(
    *,
    fan_job_id: str = "fan-job-gallery-1",
    created_at: str | None = None,
    output_type: str = "image",
    with_preview: bool = True,
):
    from app.fan import jobs as fan_jobs

    created_at = created_at or datetime.now(timezone.utc).isoformat()
    fan_jobs._memory_jobs[fan_job_id] = {
        "fan_job_id": fan_job_id,
        "template_id": "poster_style",
        "style_id": "neo_noir",
        "status": FanJobStatus.COMPLETE.value,
        "created_at": created_at,
        "outputs": [f"fan/{fan_job_id}/poster-neo_noir.png"],
        "output_type": output_type,
        "preview_url": "https://example.com/preview.png" if with_preview else None,
        "share_url": "https://www.montgomerymarkland.com/s/abc123",
        "aspect": "1:1",
        "duration_sec": 5.0 if output_type == "video" else None,
        "audio_mode": "retain_if_supported" if output_type == "video" else None,
    }


@patch("app.ops.fan_gallery.presigned_preview_url", return_value="https://example.com/presigned.png")
def test_ops_fan_jobs_lists_complete_integrity_passing(mock_presign):
    _seed_complete_fan_job()
    old = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    _seed_complete_fan_job(fan_job_id="fan-job-old", created_at=old)
    _seed_complete_fan_job(fan_job_id="fan-job-bad", with_preview=False)
    from app.fan import jobs as fan_jobs

    fan_jobs._memory_jobs["fan-job-bad"]["outputs"] = []

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch(
        "app.ops.fan_gallery.s3_object_exists", return_value=True
    ):
        response = client.get("/ops/fan-jobs", params={"days": 30, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert data["days"] == 30
    ids = [job["fan_job_id"] for job in data["jobs"]]
    assert "fan-job-gallery-1" in ids
    assert "fan-job-old" not in ids
    assert "fan-job-bad" not in ids
    assert data["jobs"][0]["preview_url"] == "https://example.com/presigned.png"
    assert data["jobs"][0]["thumb_url"] == "https://example.com/presigned.png"
    assert data["jobs"][0]["has_audio"] is False
    mock_presign.assert_called()


@patch("app.ops.fan_gallery.presigned_preview_url", return_value="https://example.com/clip.mp4")
def test_ops_fan_job_preview_video_metadata(mock_presign):
    _seed_complete_fan_job(fan_job_id="fan-video-1", output_type="video", with_preview=False)
    from app.fan import jobs as fan_jobs

    fan_jobs._memory_jobs["fan-video-1"]["outputs"] = ["fan/fan-video-1/clip.mp4"]
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch(
        "app.ops.fan_gallery.s3_object_exists", return_value=True
    ):
        response = client.get("/ops/fan-jobs/fan-video-1/preview")
    assert response.status_code == 200
    data = response.json()
    assert data["output_type"] == "video"
    assert data["has_audio"] is True
    assert data["duration_sec"] == 5.0
    assert data["media_url"] == "https://example.com/clip.mp4"


@patch("app.ops.fan_gallery.presigned_preview_url", return_value="https://example.com/presigned.png")
def test_create_bundle_from_fan_job(mock_presign):
    _seed_complete_fan_job(fan_job_id="fan-feature-1")
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch(
        "app.ops.fan_gallery.s3_object_exists", return_value=True
    ):
        response = client.post(
            "/place/bundles/from-fan-job",
            json={"fan_job_id": "fan-feature-1"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pending_review"
    assert data["provenance"] == "fan_curated"
    assert data["actor_cohort"] == "malibu_ops_team"
    assert data["source_ref"]["fan_job_id"] == "fan-feature-1"
    assert len(data["assets"]) == 1
    assert data["assets"][0]["kind"] == "image"
    assert data["attribution"]["display_enabled"] is True
    assert data["channel_payloads"]["x"]["media_asset_id"] == data["assets"][0]["asset_id"]
    assert data["captions"]["x"]
    assert "montgomerymarkland.com/s/" not in data["channel_payloads"]["x"]["text"]
    assert data["assets"][0]["preview_url"] == "https://example.com/presigned.png"
    assert "telegram" in data["private_channels"]


@patch("app.ops.fan_gallery.presigned_preview_url", return_value="https://example.com/presigned.png")
def test_ops_fan_jobs_filters_by_workflow(mock_presign):
    _seed_complete_fan_job(fan_job_id="fan-guided-1")
    _seed_complete_fan_job(fan_job_id="fan-quick-1")
    from app.fan import jobs as fan_jobs

    fan_jobs._memory_jobs["fan-guided-1"]["workflow"] = "guided"
    fan_jobs._memory_jobs["fan-quick-1"]["workflow"] = "quick"

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch(
        "app.ops.fan_gallery.s3_object_exists", return_value=True
    ):
        response = client.get(
            "/ops/fan-jobs",
            params={"days": 30, "limit": 10, "workflow": "guided"},
        )
    assert response.status_code == 200
    ids = [job["fan_job_id"] for job in response.json()["jobs"]]
    assert ids == ["fan-guided-1"]


def test_ops_fan_jobs_rejects_invalid_workflow():
    response = client.get("/ops/fan-jobs", params={"workflow": "invalid"})
    assert response.status_code == 400


def test_ops_fan_jobs_video_thumb_uses_poster():
    _seed_complete_fan_job(
        fan_job_id="fan-video-thumb",
        output_type="video",
        with_preview=True,
    )
    from app.fan import jobs as fan_jobs

    fan_jobs._memory_jobs["fan-video-thumb"]["outputs"] = ["fan/fan-video-thumb/clip.mp4"]
    fan_jobs._memory_jobs["fan-video-thumb"]["preview_url"] = "https://example.com/stale-expired.mp4"

    def _presign(key: str, *, expires_in: int = 3600) -> str:
        if key.endswith(".png"):
            return "https://example.com/poster.png"
        return "https://example.com/clip.mp4"

    def _exists(bucket: str, key: str) -> bool:
        return key.endswith(".png") or key.endswith(".mp4")

    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"), patch(
        "app.ops.fan_gallery.presigned_preview_url", side_effect=_presign
    ), patch("app.ops.fan_gallery.s3_object_exists", side_effect=_exists):
        response = client.get("/ops/fan-jobs", params={"days": 30, "limit": 10})
    assert response.status_code == 200
    job = next(j for j in response.json()["jobs"] if j["fan_job_id"] == "fan-video-thumb")
    assert job["preview_url"] == "https://example.com/clip.mp4"
    assert job["thumb_url"] == "https://example.com/poster.png"
    assert job["thumb_api_path"] == "/ops/fan-jobs/fan-video-thumb/thumb"


@patch("app.place.assets.download_placement_asset", return_value=(b"png-bytes", "image/png"))
@patch("app.ops.fan_gallery.s3_object_exists", return_value=True)
def test_ops_fan_job_thumb_endpoint(mock_exists, mock_download):
    _seed_complete_fan_job(fan_job_id="fan-thumb-endpoint", output_type="image")
    with patch.object(settings, "fan_derived_bucket", "maliburoad-fan-derived-test"):
        response = client.get("/ops/fan-jobs/fan-thumb-endpoint/thumb")
    assert response.status_code == 200
    assert response.content == b"png-bytes"
    assert "image/png" in response.headers.get("content-type", "")


@patch("app.place.hitl._dynamodb_table")
def test_bundle_schema_persists_extended_fields(mock_table_factory):
    table = MagicMock()
    mock_table_factory.return_value = table

    with patch.object(settings, "use_dynamodb", True), patch.object(
        settings, "fan_derived_bucket", "maliburoad-fan-derived-test"
    ):
        create = client.post(
            "/place/bundles",
            json={
                "social_channels": ["x"],
                "private_channels": ["email"],
                "provenance": "fan_curated",
                "actor_cohort": "malibu_ops_team",
                "source_ref": {"fan_job_id": "job-1"},
                "assets": [
                    {
                        "asset_id": "asset-1",
                        "kind": "image",
                        "s3_bucket": "maliburoad-fan-derived-test",
                        "s3_key": "fan/job-1/out.png",
                        "mime": "image/png",
                    }
                ],
                "attribution": {"display_enabled": True},
                "channel_payloads": {
                    "x": {"text": "Fan pick on X", "media_asset_id": "asset-1"},
                    "email": {
                        "subject": "Fan creation",
                        "body_text": "Plain body",
                        "body_html": "<p>HTML body</p>",
                        "format": "enriched",
                    },
                },
            },
        )
        assert create.status_code == 200
        item = table.put_item.call_args.kwargs["Item"]
        assert item["provenance"] == "fan_curated"
        assert item["channel_payloads"]["x"]["text"] == "Fan pick on X"
        assert item["captions"]["x"] == "Fan pick on X"
        assert item["captions"]["email"] == "Plain body"

        table.get_item.return_value = {"Item": item}
        with patch(
            "app.ops.fan_gallery.presigned_preview_url",
            return_value="https://example.com/fresh.png",
        ):
            fetched = client.get(f"/place/bundles/{create.json()['bundle_id']}")
        assert fetched.status_code == 200
        assert fetched.json()["channel_payloads"]["email"]["body_html"] == "<p>HTML body</p>"