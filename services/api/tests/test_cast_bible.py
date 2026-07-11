from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.catalog import invalidate_fan_catalog_cache
from app.main import app
from app.ops.catalog import _write_overlay
from app.ops.characters import import_cast_bible, load_cast_bible

client = TestClient(app)


def test_cast_bible_loads():
    bible = load_cast_bible()
    assert bible["version"] >= 1
    cast = bible["cast"]
    assert len(cast) >= 20  # full IMDb speaking cast (not truncated 12)
    names = {row["display_name"] for row in cast}
    assert "Deborah Eisner" in names
    assert "Robert Malark" in names
    assert "Raymond Forrester" in names
    hugo = next(r for r in cast if r["display_name"] == "Hugo Von Brandt")
    assert "Andricopoulos" in (hugo.get("actor_name") or "")
    deborah = next(r for r in cast if r["display_name"] == "Deborah Eisner")
    assert deborah["actor_name"] == "Rachel Noll James"
    robert = next(r for r in cast if r["display_name"] == "Robert Malark")
    assert robert["actor_name"] == "Jeremy Craven"
    old_wise = next(r for r in cast if r["display_name"] == "Old Wise")
    assert old_wise["actor_name"] == "Steven Shaw"
    assert "Michael Adonis" not in str(bible)
    assert "Alex" not in names
    assert sum(1 for r in cast if r.get("principal")) >= 4


def _persist_catalog(catalog):
    _write_overlay(catalog)
    invalidate_fan_catalog_cache()
    return catalog


@patch("app.ops.characters.publish_catalog")
def test_import_cast_bible_replaces_stubs(mock_publish):
    mock_publish.side_effect = _persist_catalog
    result = import_cast_bible(replace=True)
    assert result["total"] >= 20
    assert result["mode"] == "replace"
    names = {c["display_name"] for c in result["characters"]}
    assert "Alex" not in names
    assert "Raymond Forrester" in names
    assert "Deborah Eisner" in names
    assert "Robert Malark" in names
    assert "Old Wise" in names


@patch("app.ops.characters.publish_catalog")
def test_import_bible_endpoint(mock_publish):
    mock_publish.side_effect = _persist_catalog
    response = client.post("/ops/catalog/characters/import-bible?replace=true")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 20
    deborah = next(c for c in data["characters"] if c["display_name"] == "Deborah Eisner")
    assert deborah["actor_name"] == "Rachel Noll James"