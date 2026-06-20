from unittest.mock import MagicMock, patch

from app.config import settings
from app.place.hitl import BundleStatus, PlacementBundleOut, approve_and_push, create_bundle, get_bundle
from app.place.workflow import (
    dispatch_place_workflow,
    finalize_bundle_placement,
    handle_place_workflow_action,
    place_single_channel,
    run_place_workflow_sync,
    start_place_workflow,
)


def _bundle(bundle_id: str = "bundle-wf-1") -> PlacementBundleOut:
    return PlacementBundleOut(
        bundle_id=bundle_id,
        status=BundleStatus.PENDING_REVIEW,
        created_at="2026-06-20T00:00:00+00:00",
        updated_at="2026-06-20T00:00:00+00:00",
        social_channels=["x"],
        private_channels=["email"],
        captions={"x": "Watch Malibu Road", "email": "Watch Malibu Road"},
    )


@patch("app.place.workflow.place_single_channel")
def test_run_place_workflow_sync(mock_place):
    mock_place.side_effect = lambda _bid, channel: f"{channel}:dry-run:ok"
    bundle = _bundle()
    with patch("app.place.workflow.get_bundle", return_value=bundle), patch(
        "app.place.hitl._save_bundle"
    ) as mock_save:
        result = run_place_workflow_sync(bundle.bundle_id)
    assert mock_place.call_count == 2
    assert result.status == BundleStatus.PLACED
    mock_save.assert_called()


@patch("app.place.adapters.get_adapter")
def test_place_single_channel_persists_result(mock_get_adapter):
    adapter = MagicMock()
    adapter.place.return_value = "x:posted:123"
    mock_get_adapter.return_value = adapter
    bundle = _bundle()
    with patch("app.place.workflow.get_bundle", return_value=bundle), patch(
        "app.place.hitl._save_bundle"
    ) as mock_save:
        result = place_single_channel(bundle.bundle_id, "x")
    assert result == "x:posted:123"
    assert bundle.placement_results["x"] == "x:posted:123"
    mock_save.assert_called()


@patch("app.place.workflow.run_place_workflow_sync")
@patch("app.place.workflow.start_place_workflow", side_effect=RuntimeError("AccessDenied"))
def test_dispatch_place_workflow_sfn_falls_back_to_sync(mock_start, mock_sync):
    placed = _bundle()
    placed.status = BundleStatus.PLACED
    mock_sync.return_value = placed
    with patch.object(settings, "place_workflow_mode", "sfn"), patch.object(
        settings, "place_workflow_arn", "arn:states:us-east-1:1:stateMachine:maliburoad-place-workflow"
    ), patch("app.place.workflow.get_bundle", return_value=placed):
        result = dispatch_place_workflow("bundle-wf-1")
    assert result.status == BundleStatus.PLACED
    mock_sync.assert_called_once_with("bundle-wf-1")


@patch("app.place.workflow.start_place_workflow", return_value="arn:execution:place-1")
def test_dispatch_place_workflow_sfn_mode(mock_start):
    bundle = _bundle()
    with patch.object(settings, "place_workflow_mode", "sfn"), patch.object(
        settings, "place_workflow_arn", "arn:states:us-east-1:1:stateMachine:maliburoad-place-workflow"
    ), patch("app.place.workflow.get_bundle", return_value=bundle), patch(
        "app.place.hitl._save_bundle"
    ) as mock_save:
        result = dispatch_place_workflow(bundle.bundle_id)
    assert result.status == BundleStatus.PENDING_REVIEW
    assert result.placement_workflow_execution_arn == "arn:execution:place-1"
    mock_start.assert_called_once_with(bundle.bundle_id)
    mock_save.assert_called()


@patch("app.place.workflow.run_place_workflow_sync")
def test_dispatch_place_workflow_sync_default(mock_sync):
    placed = _bundle()
    placed.status = BundleStatus.PLACED
    mock_sync.return_value = placed
    with patch.object(settings, "place_workflow_mode", "sync"), patch(
        "app.place.workflow.get_bundle", return_value=placed
    ):
        result = dispatch_place_workflow("bundle-wf-1")
    assert result.status == BundleStatus.PLACED
    mock_sync.assert_called_once_with("bundle-wf-1")


@patch("boto3.client")
def test_start_place_workflow(mock_boto_client):
    sfn = MagicMock()
    sfn.start_execution.return_value = {"executionArn": "arn:execution:abc"}
    mock_boto_client.return_value = sfn
    bundle = _bundle()
    with patch.object(settings, "place_workflow_arn", "arn:states:machine"), patch(
        "app.place.workflow.get_bundle", return_value=bundle
    ):
        arn = start_place_workflow(bundle.bundle_id)
    assert arn == "arn:execution:abc"
    payload = sfn.start_execution.call_args.kwargs["input"]
    assert "bundle-wf-1" in payload
    assert "x" in payload and "email" in payload


@patch("app.place.workflow.place_single_channel", return_value="telegram:sent:9")
def test_handle_place_workflow_action_channel(mock_place):
    result = handle_place_workflow_action(
        {"maliburoad_action": "place_channel", "bundle_id": "b1", "channel_id": "telegram"}
    )
    assert result["ok"] is True
    assert result["result"] == "telegram:sent:9"
    mock_place.assert_called_once_with("b1", "telegram")


@patch("app.place.workflow.finalize_bundle_placement")
def test_handle_place_workflow_action_finalize(mock_finalize):
    mock_finalize.return_value = _bundle()
    result = handle_place_workflow_action(
        {"maliburoad_action": "finalize_placement", "bundle_id": "b1"}
    )
    assert result["ok"] is True
    mock_finalize.assert_called_once_with("b1")


def test_approve_and_push_uses_workflow_dispatch():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    bundle_id = client.post(
        "/place/bundles",
        json={"social_channels": ["x"], "private_channels": ["email"]},
    ).json()["bundle_id"]

    with patch("app.place.workflow.dispatch_place_workflow") as mock_dispatch:
        placed = _bundle(bundle_id)
        placed.status = BundleStatus.PLACED
        mock_dispatch.return_value = placed
        response = client.post(f"/place/bundles/{bundle_id}/approve")
    assert response.status_code == 200
    mock_dispatch.assert_called_once_with(bundle_id)