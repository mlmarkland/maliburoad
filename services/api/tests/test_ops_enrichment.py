from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_enrichment_summary():
    response = client.get("/ops/catalog/enrichment/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["total_scenes"] >= 800
    assert "cell_counts" in data
    assert "A1.1" in data["cell_counts"]


def test_enrichment_queue_filtered():
    response = client.get(
        "/ops/catalog/enrichment/queue",
        params={"act": 1, "segment": 1, "limit": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["limit"] == 5
    for scene in data["scenes"]:
        assert scene["browse"]["act"] == 1
        assert scene["browse"]["segment"] == 1
        assert scene.get("start_tc")
        assert scene.get("end_tc")


@patch("app.ops.enrichment.publish_catalog")
def test_apply_stubs_to_cell(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog
    response = client.post(
        "/ops/catalog/enrichment/apply-stubs",
        json={"act": 1, "segment": 1, "max_count": 3},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["applied"] >= 1
    assert "summary" in body
    mock_publish.assert_called()