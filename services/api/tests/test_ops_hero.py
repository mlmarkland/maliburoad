from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.ops.hero import bootstrap_hero_scenes, hero_summary

client = TestClient(app)


@patch("app.ops.hero.publish_catalog")
def test_bootstrap_hero_scenes_selects_target_count(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog

    result = bootstrap_hero_scenes(force=True, target=40)
    assert result["hero_count"] == 40
    assert result["facets_mode"] == "stub"
    assert result["enrichment_pass"] == 0
    heroes = result["heroes"]
    assert heroes[0]["metadata"]["decode_blurb"]
    assert heroes[0]["metadata"]["mood_tags"]
    assert heroes[0]["ops"]["needs_review"] is True
    mock_publish.assert_called()


@patch("app.ops.hero.publish_catalog")
def test_ops_catalog_hero_endpoint(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog

    response = client.get("/ops/catalog/hero")
    assert response.status_code == 200
    data = response.json()
    assert data["hero_count"] >= 30
    assert len(data["heroes"]) == data["hero_count"]


@patch("app.ops.hero.publish_catalog")
def test_patch_hero_mark_reviewed_upgrades_enrichment(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=32)
    hero_id = boot["heroes"][0]["id"]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        response = client.patch(

            f"/ops/catalog/hero/{hero_id}",
            json={
                "title": "Director cut title",
                "mark_reviewed": True,
                "metadata": {
                    "decode_blurb": "Human blurb",
                    "mood_tags": ["noir"],
                    "locations": ["Malibu"],
                },
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["asset"]["title"] == "Director cut title"
        assert body["asset"]["metadata"]["enrichment_source"] == "ops_manual"
        assert body["summary"]["hero_reviewed"] >= 1


def test_fan_browse_facets_stub_mode():
    response = client.get("/fan/browse/facets")
    assert response.status_code == 200
    data = response.json()
    assert "moods" in data
    assert "locations" in data
    assert "characters" in data
    assert data["facets_mode"] in {"stub", "live"}
    if data["facets_mode"] == "stub":
        assert data.get("stub_note")