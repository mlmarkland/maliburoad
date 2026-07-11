from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.catalog import invalidate_fan_catalog_cache
from app.ops.catalog import _write_overlay
from app.fan.character_refs import (
    build_character_consistency_block,
    resolve_character_refs_for_job,
)
from app.main import app
from app.ops.characters import bootstrap_characters_from_enrichment, load_character_taxonomy
from tests.conftest import TEST_VISITOR_COOKIE, visitor_headers

client = TestClient(app)


def test_taxonomy_loads():
    taxonomy = load_character_taxonomy()
    assert taxonomy["version"] == 1
    assert any(s["slot_id"] == "closeup_front" for s in taxonomy["slots"])


def _persist_catalog(catalog):
    _write_overlay(catalog)
    invalidate_fan_catalog_cache()
    return catalog


@patch("app.ops.characters.publish_catalog")
def test_plan_attaches_live_character_refs(mock_publish):
    mock_publish.side_effect = _persist_catalog
    boot = bootstrap_characters_from_enrichment()
    # Cast bible SSOT — stubs like alex purged; use principal
    char_id = next(
        c["id"]
        for c in boot["characters"]
        if c["id"] in {"raymond-forrester", "sally-dorsey", "dorothy-crowder", "hugo-von-brandt"}
        or c.get("display_name") == "Raymond Forrester"
    )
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
    client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={
            "action": "assign_anchor",
            "slot_id": "closeup_front",
            "lens_class": "long",
            "source_key": f"fan/characters/{char_id}/anchors/closeup_front_long.jpg",
        },
    )
    client.patch(
        f"/ops/catalog/characters/{char_id}",
        json={"action": "publish_character"},
    )
    invalidate_fan_catalog_cache()

    with patch(
        "app.fan.character_refs.presign_creative_source",
        return_value="https://example.com/ref.jpg",
    ):
        plan = client.post(
            "/fan/jobs/plan",
            json={
                "workflow": "custom",
                "source_type": "scene",
                "asset_id": "scene-002",
                "scene_id": "scene-002",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "16:9",
                "output_mode": "animated",
                "user_text": "Rain-soaked neon",
                "gen_adapter": "grok_imagine",
            },
        )
    assert plan.status_code == 200
    data = plan.json()
    assert data.get("character_refs")
    assert data["character_refs"][0]["character_id"] == char_id
    views = data["character_refs"][0]["views"]
    assert len(views) >= 2
    assert any(v.get("slot_id") == "front" for v in views)


def test_build_character_consistency_block_lens_language():
    block = build_character_consistency_block(
        [
            {
                "display_name": "Alex",
                "views": [{"slot_label": "Closeup front", "slot_id": "closeup_front", "lens_class": "long"}],
            }
        ]
    )
    assert "Alex" in block
    assert "85mm" in block


@patch("app.ops.characters.publish_catalog")
def test_resolve_skips_draft_characters(mock_publish):
    mock_publish.side_effect = _persist_catalog
    bootstrap_characters_from_enrichment()
    invalidate_fan_catalog_cache()
    fields = {
        "scene_id": "scene-002",
        "source_type": "scene",
        "output_mode": "static",
    }
    refs = resolve_character_refs_for_job(fields)
    assert refs == []