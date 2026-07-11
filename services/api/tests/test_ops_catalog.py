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
def test_ops_film_structure_summary(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog
    response = client.get("/ops/catalog/film")
    assert response.status_code == 200
    data = response.json()
    assert "acts_mode" in data
    assert "duration_sec" in data
    assert "browse_counts" in data


@patch("app.ops.catalog.publish_catalog")
def test_ops_patch_film_director_cuts(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog
    response = client.get("/ops/catalog/film")
    duration_tc = response.json().get("duration_tc") or "01:38:34"

    response = client.patch(
        "/ops/catalog/film",
        json={"act_ends": ["00:32:00", "01:05:00", duration_tc]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["acts_mode"] == "director_cuts"
    assert len(body["acts"]) == 3
    assert body["acts"][0]["era_label"] == "1960"
    assert body["acts"][2]["end_tc"] == duration_tc
    assert "A1.1" in body["browse_counts"]
    mock_publish.assert_called()


@patch("app.ops.catalog.publish_catalog")
def test_patch_asset_characters_only_sets_ops_manual(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog
    response = client.patch(
        "/ops/catalog/assets/scene-002",
        json={"metadata": {"characters": ["Deborah Eisner"]}},
    )
    assert response.status_code == 200
    assert response.json()["asset"]["metadata"]["enrichment_source"] == "ops_manual"


def test_character_suggest_noll_returns_deborah():
    response = client.get("/ops/catalog/characters/suggest", params={"q": "noll"})
    assert response.status_code == 200
    data = response.json()
    assert data["q"] == "noll"
    names = [row["name"] for row in data["suggestions"]]
    assert "Deborah Eisner" in names
    match = next(row for row in data["suggestions"] if row["name"] == "Deborah Eisner")
    assert match["match_field"] == "actor_name"
    assert match["source"] == "cast_bible"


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


def test_grok_imagine_uses_maliburoad_imagine_secret():
    from app.gen.adapters import _parse_secret_string, _secret_ids

    ids = _secret_ids("grok_imagine")
    assert ids[0] == "maliburoad/gen/agent_curation"
    assert "maliburoad-imagine" in ids
    assert _parse_secret_string('{"api_key":"xai-abc"}') == "xai-abc"
    assert _parse_secret_string('{"maliburoad-imagine":"xai-abc"}') == "xai-abc"
    assert _parse_secret_string("plain-key") == "plain-key"


def test_ops_integrations_list():
    response = client.get("/ops/integrations")
    assert response.status_code == 200
    data = response.json()
    assert len(data["adapters"]) == 6
    assert "grok_imagine" in [a["id"] for a in data["adapters"]]


@patch("app.gen.adapters._s3_client")
def test_ops_put_gen_settings_persists_to_s3(mock_s3_factory):
    mock_s3 = mock_s3_factory.return_value
    with patch.object(
        __import__("app.config", fromlist=["settings"]).settings,
        "creative_source_bucket",
        "maliburoad-creatives-source-test",
    ):
        response = client.put("/ops/integrations/settings", json={"gen_mode": "live"})
    assert response.status_code == 200
    assert response.json()["gen_mode"] == "live"
    mock_s3.put_object.assert_called_once()
    put_kwargs = mock_s3.put_object.call_args.kwargs
    assert put_kwargs["Bucket"] == "maliburoad-creatives-source-test"
    assert put_kwargs["Key"] == "fan/gen/settings.json"
    assert b'"gen_mode": "live"' in put_kwargs["Body"]


@patch("app.gen.adapters._secrets_client")
def test_ops_save_integration_key_persists(mock_secrets_factory):
    mock_client = mock_secrets_factory.return_value
    mock_client.exceptions.ResourceNotFoundException = type(
        "ResourceNotFoundException", (Exception,), {}
    )
    mock_client.put_secret_value.side_effect = mock_client.exceptions.ResourceNotFoundException()

    from app.gen.adapters import save_integration_key

    result = save_integration_key("luma", "test-luma-api-key-12345")
    assert result["configured"] is True
    mock_client.create_secret.assert_called_once()
    create_kwargs = mock_client.create_secret.call_args.kwargs
    assert create_kwargs["Name"] == "maliburoad/gen/luma_api_key"


@patch("app.gen.adapters.save_integration_key", return_value={"id": "runway", "configured": True})
def test_ops_put_integration(mock_save):
    response = client.put(
        "/ops/integrations/runway",
        json={"api_key": "test-runway-key-12345"},
    )
    assert response.status_code == 200
    assert response.json()["configured"] is True