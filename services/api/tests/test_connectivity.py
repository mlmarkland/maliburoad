from fastapi.testclient import TestClient

from app.connectivity import load_harness_hitl_inbox
from app.main import app

client = TestClient(app)


def test_load_harness_hitl_inbox_without_local_harness_path(monkeypatch):
    monkeypatch.setattr("app.config.settings.harness_inbox_s3_uri", "")
    result = load_harness_hitl_inbox()
    assert "items" in result
    assert "C:\\dev\\markland-makato-harness" not in str(result.get("note", ""))


def test_pointer_event_publish_deprecated():
    response = client.post(
        "/ops/connectivity/pointer-event",
        params={"pointer": "infra/green/LATEST-STATUS.json"},
    )
    assert response.status_code == 410
    assert "publish-pointer-event.ps1" in response.json()["detail"]