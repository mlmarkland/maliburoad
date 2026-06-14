from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ops_catalog_summary():
    response = client.get("/ops/catalog")
    assert response.status_code == 200
    data = response.json()
    assert data["counts"]["scenes"] >= 1
    assert "updatedAt" in data


def test_ops_catalog_assets_paginated():
    response = client.get("/ops/catalog/assets", params={"type": "scene", "limit": 5, "offset": 0})
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "scene"
    assert data["limit"] == 5
    assert len(data["assets"]) <= 5
    assert data["total"] >= len(data["assets"])


def test_ops_catalog_asset_detail():
    response = client.get("/ops/catalog/assets/scene-002")
    assert response.status_code == 200
    body = response.json()
    assert body["asset"]["id"] == "scene-002"
    assert body["collection"] == "scenes"


@patch("app.ops.catalog.publish_catalog")
def test_ops_patch_scene_metadata(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog

    response = client.patch(
        "/ops/catalog/assets/scene-002",
        json={
            "title": "Ops Test Scene",
            "is_spoiler": False,
            "ops": {"needs_review": False, "pinned_as_preset_scene": True},
            "metadata": {"marketing_blurb": "Test blurb", "characters": ["Alex"]},
        },
    )
    assert response.status_code == 200
    asset = response.json()["asset"]
    assert asset["title"] == "Ops Test Scene"
    assert asset["ops"]["pinned_as_preset_scene"] is True
    assert asset["metadata"]["marketing_blurb"] == "Test blurb"
    mock_publish.assert_called_once()


def test_ops_integrations_list():
    response = client.get("/ops/integrations")
    assert response.status_code == 200
    data = response.json()
    assert len(data["adapters"]) == 6
    assert "grok_imagine" in [a["id"] for a in data["adapters"]]


@patch("app.gen.adapters.save_integration_key", return_value={"id": "runway", "configured": True})
def test_ops_put_integration(mock_save):
    response = client.put(
        "/ops/integrations/runway",
        json={"api_key": "test-runway-key-12345"},
    )
    assert response.status_code == 200
    assert response.json()["configured"] is True