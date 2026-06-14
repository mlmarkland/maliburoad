from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_bundle_create_and_get():
    response = client.post(
        "/place/bundles",
        json={
            "social_channels": ["x"],
            "private_channels": ["email"],
            "captions": {"x": "Watch Malibu Road free on Tubi"},
            "creative_job_ids": ["job-abc"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pending_review"
    assert data["captions"]["x"] == "Watch Malibu Road free on Tubi"

    bundle_id = data["bundle_id"]
    fetched = client.get(f"/place/bundles/{bundle_id}")
    assert fetched.status_code == 200
    assert fetched.json()["creative_job_ids"] == ["job-abc"]


def test_bundle_patch_before_approve():
    bundle_id = client.post(
        "/place/bundles",
        json={"social_channels": ["x"], "private_channels": []},
    ).json()["bundle_id"]

    patch = client.patch(
        f"/place/bundles/{bundle_id}",
        json={
            "captions": {"x": "Neo-noir on a C-movie budget"},
            "private_channels": ["telegram"],
        },
    )
    assert patch.status_code == 200
    assert patch.json()["captions"]["x"] == "Neo-noir on a C-movie budget"
    assert "telegram" in patch.json()["private_channels"]


def test_bundle_approve_uses_adapters():
    bundle_id = client.post(
        "/place/bundles",
        json={
            "social_channels": ["x", "instagram"],
            "private_channels": ["email", "telegram"],
            "captions": {"x": "Trailer drop"},
        },
    ).json()["bundle_id"]

    approve = client.post(f"/place/bundles/{bundle_id}/approve")
    assert approve.status_code == 200
    data = approve.json()
    assert data["status"] == "placed"
    assert data["placement_results"]["x"].startswith("x-api-v2:queued:")
    assert data["placement_results"]["email"].startswith("ses:queued:")
    assert data["placed_at"]


def test_bundle_reject():
    bundle_id = client.post(
        "/place/bundles",
        json={"social_channels": ["x"], "private_channels": []},
    ).json()["bundle_id"]

    reject = client.post(
        f"/place/bundles/{bundle_id}/reject",
        json={"reason": "Caption tone off"},
    )
    assert reject.status_code == 200
    assert reject.json()["status"] == "rejected"
    assert reject.json()["rejection_reason"] == "Caption tone off"


@patch("app.place.hitl._dynamodb_table")
def test_bundle_persists_to_dynamodb(mock_table_factory):
    table = MagicMock()
    mock_table_factory.return_value = table

    with patch.object(settings, "use_dynamodb", True):
        create = client.post(
            "/place/bundles",
            json={"social_channels": ["x"], "private_channels": ["email"]},
        )
        assert create.status_code == 200
        bundle_id = create.json()["bundle_id"]
        table.put_item.assert_called()
        item = table.put_item.call_args.kwargs["Item"]
        assert item["bundle_id"] == bundle_id

        table.get_item.return_value = {"Item": item}
        assert client.get(f"/place/bundles/{bundle_id}").status_code == 200