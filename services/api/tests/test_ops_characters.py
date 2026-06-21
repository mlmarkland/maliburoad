from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.catalog import invalidate_fan_catalog_cache
from app.main import app
from app.ops.catalog import _write_overlay
from app.ops.characters import bootstrap_characters_from_enrichment, load_character_taxonomy

client = TestClient(app)


def _persist_catalog(catalog):
    _write_overlay(catalog)
    invalidate_fan_catalog_cache()
    return catalog


@patch("app.ops.characters.publish_catalog")
def test_bootstrap_characters_idempotent(mock_publish):
    mock_publish.side_effect = _persist_catalog
    first = bootstrap_characters_from_enrichment()
    second = bootstrap_characters_from_enrichment()
    assert first["total"] >= 1
    assert second["created"] == 0


def test_taxonomy_prove_required_slots():
    taxonomy = load_character_taxonomy()
    required = taxonomy["prove_required_slots"]
    assert len(required) == 6
    assert "front" in required
    assert "profile_right" not in required


@patch("app.ops.characters.publish_catalog")
def test_assign_anchor_and_publish_gate(mock_publish):
    mock_publish.side_effect = _persist_catalog
    bootstrap_characters_from_enrichment()
    listing = client.get("/ops/catalog/characters")
    assert listing.status_code == 200
    characters = listing.json()["characters"]
    assert characters
    char_id = characters[0]["id"]
    taxonomy = load_character_taxonomy()

    for slot_id in taxonomy["prove_required_slots"]:
        response = client.patch(
            f"/ops/catalog/characters/{char_id}",
            json={
                "action": "assign_anchor",
                "slot_id": slot_id,
                "source_key": f"fan/characters/{char_id}/anchors/{slot_id}.jpg",
            },
        )
        assert response.status_code == 200, response.text

    publish = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "publish_character"},
    )
    assert publish.status_code == 200
    assert publish.json()["character"]["status"] == "live"


@patch("app.ops.characters.publish_catalog")
def test_publish_rejects_incomplete_anchors(mock_publish):
    mock_publish.side_effect = _persist_catalog
    boot = bootstrap_characters_from_enrichment()
    char_id = boot["characters"][0]["id"]
    client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={
            "action": "assign_anchor",
            "slot_id": "front",
            "source_key": f"fan/characters/{char_id}/anchors/front.jpg",
        },
    )
    response = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "publish_character"},
    )
    assert response.status_code == 400


@patch("app.ops.characters.publish_catalog")
def test_assign_anchor_rejects_synthetic_tier_a(mock_publish):
    mock_publish.side_effect = _persist_catalog
    boot = bootstrap_characters_from_enrichment()
    char_id = boot["characters"][0]["id"]
    response = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={
            "action": "assign_anchor",
            "slot_id": "front",
            "source": "synthetic",
            "source_key": f"fan/characters/{char_id}/anchors/front.jpg",
        },
    )
    assert response.status_code == 400