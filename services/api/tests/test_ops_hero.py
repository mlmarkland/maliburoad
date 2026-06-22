from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.facets import enrichment_mode, enrichment_pass
from app.main import app
from app.ops.hero import bootstrap_hero_scenes, hero_summary, patch_hero_scene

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


@patch("app.ops.hero.publish_catalog")
def test_patch_hero_mark_reviewed_sets_seo_slug_and_sort(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=8)
    hero_id = boot["heroes"][0]["id"]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        response = client.patch(
            f"/ops/catalog/hero/{hero_id}",
            json={
                "title": "Malibu Coastline Dawn",
                "mark_reviewed": True,
            },
        )
    assert response.status_code == 200
    asset = response.json()["asset"]
    assert asset["title"] == "Malibu Coastline Dawn"
    assert asset["ops"]["sort_order"] == asset["ops"]["hero_rank"]
    assert asset["ops"]["seo_slug"] == "malibu-coastline-dawn"
    assert asset["ops"]["pinned_as_preset_scene"] is True


@patch("app.ops.hero.publish_catalog")
def test_patch_hero_rejects_seo_publish_while_needs_review(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=4)
    hero_id = boot["heroes"][0]["id"]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        response = client.patch(
            f"/ops/catalog/hero/{hero_id}",
            json={"ops": {"seo_published": True}},
        )
    assert response.status_code == 400


@patch("app.ops.hero.publish_catalog")
def test_hero_summary_includes_marketing_and_seo_fields(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=4)
    hero_id = boot["heroes"][0]["id"]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        client.patch(
            f"/ops/catalog/hero/{hero_id}",
            json={
                "metadata": {"marketing_blurb": "A sun-bleached noir opener"},
                "mark_reviewed": True,
            },
        )
    summary = hero_summary(stored["catalog"])
    hero = next(h for h in summary["heroes"] if h["id"] == hero_id)
    assert hero["metadata"]["marketing_blurb"] == "A sun-bleached noir opener"
    assert hero["ops"]["seo_slug"]
    assert hero["ops"]["sort_order"] == hero["ops"]["hero_rank"]


@patch("app.ops.hero.publish_catalog")
def test_enrichment_boundary_15_reviewed_stays_stub(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=32)
    heroes = boot["heroes"][:15]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        for hero in heroes:
            patch_hero_scene(hero["id"], {"mark_reviewed": True})

    catalog = stored["catalog"]
    assert hero_summary(catalog)["hero_reviewed"] == 15
    assert enrichment_pass(catalog) == 0
    assert enrichment_mode(catalog) == "stub"
    assert hero_summary(catalog)["enrichment_pass"] == 0
    assert hero_summary(catalog)["facets_mode"] == "stub"


@patch("app.ops.hero.publish_catalog")
def test_enrichment_boundary_16_reviewed_flips_live(mock_publish):
    stored = {}

    def capture(catalog):
        stored["catalog"] = catalog
        return catalog

    mock_publish.side_effect = capture
    boot = bootstrap_hero_scenes(force=True, target=32)
    heroes = boot["heroes"][:16]

    with patch("app.ops.hero.load_mutable_catalog", return_value=stored["catalog"]):
        for hero in heroes:
            patch_hero_scene(hero["id"], {"mark_reviewed": True})

    catalog = stored["catalog"]
    assert hero_summary(catalog)["hero_reviewed"] == 16
    assert enrichment_pass(catalog) == 1
    assert enrichment_mode(catalog) == "live"
    assert hero_summary(catalog)["enrichment_pass"] == 1
    assert hero_summary(catalog)["facets_mode"] == "live"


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