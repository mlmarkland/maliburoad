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
            "captions": {"x": "Psychedelic neo-noir — watch free on Tubi"},
            "private_channels": ["telegram"],
        },
    )
    assert patch.status_code == 200
    assert patch.json()["captions"]["x"] == "Psychedelic neo-noir — watch free on Tubi"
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
    assert data["placement_results"]["x"].startswith("x:dry-run:")
    assert data["placement_results"]["email"].startswith("ses:dry-run:")
    assert data["placed_at"]


@patch("app.place.x_adapter.httpx.post")
def test_bundle_approve_partial_failure_still_places_other_channels(mock_x_post):
    import httpx

    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "402 Payment Required",
        request=MagicMock(),
        response=MagicMock(status_code=402),
    )
    mock_x_post.return_value = mock_response

    bundle_id = client.post(
        "/place/bundles",
        json={
            "social_channels": ["x"],
            "private_channels": ["email", "telegram"],
            "captions": {"x": "Trailer drop", "email": "Watch now", "telegram": "Watch now"},
        },
    ).json()["bundle_id"]

    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_bearer_token", "test-token"
    ):
        approve = client.post(f"/place/bundles/{bundle_id}/approve")
    assert approve.status_code == 200
    data = approve.json()
    assert data["status"] == "placed"
    assert data["placement_results"]["x"].startswith("x:error:")
    assert data["placement_results"]["email"].startswith("ses:dry-run:")
    assert data["placement_results"]["telegram"].startswith("telegram:dry-run:")


def test_bundle_retry_from_committed(mock_table_factory=None):
    bundle_id = client.post(
        "/place/bundles",
        json={"social_channels": ["x"], "private_channels": ["email"]},
    ).json()["bundle_id"]

    with patch("app.place.hitl._save_bundle") as mock_save:
        with patch("app.place.hitl.get_bundle") as mock_get:
            from app.place.hitl import BundleStatus, PlacementBundleOut, approve_and_push

            bundle = PlacementBundleOut(
                bundle_id=bundle_id,
                status=BundleStatus.COMMITTED,
                created_at="2026-06-20T00:00:00+00:00",
                updated_at="2026-06-20T00:00:00+00:00",
                social_channels=["x"],
                private_channels=["email"],
                captions={"x": "hi", "email": "hi"},
                placement_results={},
            )
            mock_get.return_value = bundle
            result = approve_and_push(bundle_id)
            assert result.placement_results
            mock_save.assert_called()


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


def test_bundle_retry_from_placed_with_errors():
    from app.place.hitl import BundleStatus, PlacementBundleOut, approve_and_push

    bundle = PlacementBundleOut(
        bundle_id="retry-placed-bundle",
        status=BundleStatus.PLACED,
        created_at="2026-06-20T00:00:00+00:00",
        updated_at="2026-06-20T00:00:00+00:00",
        social_channels=["x"],
        private_channels=["email"],
        captions={"x": "hi", "email": "hi"},
        placement_results={"x": "x:error:upload failed", "email": "ses:sent:abc"},
        placed_at="2026-06-20T01:00:00+00:00",
    )

    with patch("app.place.hitl.get_bundle", return_value=bundle), patch(
        "app.place.workflow.get_bundle", return_value=bundle
    ), patch("app.place.hitl._save_bundle") as mock_save, patch(
        "app.place.workflow.run_place_workflow_sync"
    ) as mock_run:
        mock_run.return_value = PlacementBundleOut(
            **{
                **bundle.model_dump(),
                "placement_results": {"x": "x:posted:999", "email": "ses:sent:abc"},
                "status": BundleStatus.PLACED,
            }
        )
        result = approve_and_push("retry-placed-bundle")
        assert result.status == BundleStatus.PLACED
        assert result.placement_results["x"] == "x:posted:999"
        mock_save.assert_called()


def test_channel_payloads_dual_read_on_patch():
    bundle_id = client.post(
        "/place/bundles",
        json={
            "social_channels": ["x"],
            "private_channels": ["telegram"],
            "channel_payloads": {
                "x": {"text": "Payload text for X"},
                "telegram": {"text": "Payload text for TG"},
            },
        },
    ).json()["bundle_id"]

    fetched = client.get(f"/place/bundles/{bundle_id}")
    assert fetched.json()["captions"]["x"] == "Payload text for X"
    assert fetched.json()["captions"]["telegram"] == "Payload text for TG"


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