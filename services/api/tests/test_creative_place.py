from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_creative_job_stub():
    response = client.post(
        "/creative/jobs",
        json={
            "transform_type": "image_variant",
            "source_asset_key": "onesheets/malibu-road.png",
            "segment_id": "cult-indie",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "queued"
    job_id = data["job_id"]
    assert client.get(f"/creative/jobs/{job_id}").status_code == 200


def test_creative_job_rejects_invalid_key():
    response = client.post(
        "/creative/jobs",
        json={
            "transform_type": "image_variant",
            "source_asset_key": "../escape.png",
        },
    )
    assert response.status_code == 400


@patch("app.creative.upload._s3_client")
def test_creative_upload_url(mock_s3_client):
    mock_client = MagicMock()
    mock_client.generate_presigned_url.return_value = "https://example.com/upload"
    mock_s3_client.return_value = mock_client

    with patch.object(settings, "creative_source_bucket", "maliburoad-creatives-source-test"):
        response = client.get("/creative/upload-url", params={"key": "onesheets/test.png"})

    assert response.status_code == 200
    data = response.json()
    assert data["key"] == "onesheets/test.png"
    assert data["upload_url"] == "https://example.com/upload"


@patch("app.creative.jobs._dynamodb_table")
@patch("app.creative.jobs.source_object_exists", return_value=True)
def test_creative_job_persists_to_dynamodb(mock_exists, mock_table_factory):
    table = MagicMock()
    mock_table_factory.return_value = table

    with patch.object(settings, "use_dynamodb", True), patch.object(
        settings, "validate_source_assets", True
    ):
        response = client.post(
            "/creative/jobs",
            json={
                "transform_type": "caption_pack",
                "source_asset_key": "trailers/master.mp4",
            },
        )
        assert response.status_code == 200
        job_id = response.json()["job_id"]
        table.put_item.assert_called_once()
        item = table.put_item.call_args.kwargs["Item"]
        assert item["job_id"] == job_id
        assert item["source_asset_key"] == "trailers/master.mp4"

        table.get_item.return_value = {"Item": item}
        fetched = client.get(f"/creative/jobs/{job_id}")
        assert fetched.status_code == 200
        table.get_item.assert_called_with(Key={"job_id": job_id})


@patch("app.creative.jobs.source_object_exists", return_value=False)
def test_creative_job_rejects_missing_source(mock_exists):
    with patch.object(settings, "validate_source_assets", True):
        response = client.post(
            "/creative/jobs",
            json={
                "transform_type": "image_variant",
                "source_asset_key": "missing/file.png",
            },
        )

    assert response.status_code == 400
    assert "not found" in response.json()["detail"]


def test_place_channels_list():
    response = client.get("/place/channels")
    assert response.status_code == 200
    data = response.json()
    ids = [c["id"] for c in data["social"]]
    assert ids[0] == "x"
    assert "email" in [c["id"] for c in data["private"]]


def test_hitl_approve_and_push():
    create = client.post(
        "/place/bundles",
        json={"social_channels": ["x", "instagram"], "private_channels": ["email", "telegram"]},
    )
    bundle_id = create.json()["bundle_id"]
    approve = client.post(f"/place/bundles/{bundle_id}/approve")
    assert approve.status_code == 200
    assert approve.json()["status"] == "placed"
    assert "x" in approve.json()["placement_results"]