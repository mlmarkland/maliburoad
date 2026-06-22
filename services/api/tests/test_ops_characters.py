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


def test_bootstrap_characters_dry_run():
    preview = bootstrap_characters_from_enrichment(dry_run=True)
    assert preview["dry_run"] is True
    assert preview["would_create"] >= 0
    assert preview["created"] == 0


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


@patch("app.ops.characters.save_pipeline_manifest")
@patch("app.ops.characters.publish_catalog")
def test_link_scenes_updates_source_scenes(mock_publish, mock_manifest):
    mock_publish.side_effect = _persist_catalog
    mock_manifest.return_value = "fan/characters/x/pipeline/manifest.json"
    boot = bootstrap_characters_from_enrichment()
    char_id = boot["characters"][0]["id"]
    response = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "link_scenes", "source_scenes": ["scene-001", "scene-002"]},
    )
    assert response.status_code == 200
    assert response.json()["character"]["source_scenes"] == ["scene-001", "scene-002"]


@patch("app.ops.characters.publish_catalog")
def test_generate_synthetics_rejects_before_anchors_complete(mock_publish):
    mock_publish.side_effect = _persist_catalog
    boot = bootstrap_characters_from_enrichment()
    char_id = boot["characters"][0]["id"]
    response = client.post(
        f"/ops/catalog/characters/{char_id}/generate-synthetics",
        json={"tier": "B"},
    )
    assert response.status_code == 400


@patch("app.ops.characters.save_pipeline_manifest")
@patch("app.ops.characters.load_pipeline_manifest", return_value=None)
@patch("app.ops.characters.publish_catalog")
def test_generate_and_approve_synthetic_tier_b(mock_publish, _mock_load, _mock_save):
    mock_publish.side_effect = _persist_catalog
    bootstrap_characters_from_enrichment()
    listing = client.get("/ops/catalog/characters")
    char_id = listing.json()["characters"][0]["id"]
    taxonomy = load_character_taxonomy()

    for slot_id in taxonomy["prove_required_slots"]:
        client.patch(
            f"/ops/catalog/characters/{char_id}",
            json={
                "action": "assign_anchor",
                "slot_id": slot_id,
                "source_key": f"fan/characters/{char_id}/anchors/{slot_id}.jpg",
            },
        )

    gen = client.post(
        f"/ops/catalog/characters/{char_id}/generate-synthetics",
        json={"tier": "B"},
    )
    assert gen.status_code == 200
    assert gen.json()["queued_count"] == 6

    approve_early = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "approve_synthetic_tier", "tier": "B"},
    )
    assert approve_early.status_code == 400

    tier_b_slots = [s["slot_id"] for s in taxonomy["slots"] if s["tier"] == "B"]
    for slot_id in tier_b_slots:
        client.patch(
            f"/ops/catalog/characters/{char_id}",
            json={
                "action": "assign_synthetic",
                "slot_id": slot_id,
                "source_key": f"fan/characters/{char_id}/synthetic/{slot_id}.jpg",
            },
        )

    approve = client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "approve_synthetic_tier", "tier": "B"},
    )
    assert approve.status_code == 200
    sheet = approve.json()
    tier_b_views = [s for s in sheet["slots"] if s["tier"] == "B"]
    assert tier_b_views
    assert all(s["status"] == "synthetic_approved" for s in tier_b_views)