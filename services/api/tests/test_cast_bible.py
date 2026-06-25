from unittest.mock import patch

from fastapi.testclient import TestClient

from app.fan.catalog import invalidate_fan_catalog_cache
from app.main import app
from app.ops.catalog import _write_overlay
from app.ops.characters import import_cast_bible, load_cast_bible

client = TestClient(app)


def test_cast_bible_loads():
    bible = load_cast_bible()
    assert bible["version"] == 1
    names = {row["display_name"] for row in bible["cast"]}
    assert "Deborah Eisner" in names
    assert "Robert Malark" in names
    hugo = next(r for r in bible["cast"] if r["display_name"] == "Hugo Von Brandt")
    assert hugo["actor_name"] == "Michael Gordon Andricopoulos"
    deborah = next(r for r in bible["cast"] if r["display_name"] == "Deborah Eisner")
    assert deborah["actor_name"] == "Rachel Noll James"
    robert = next(r for r in bible["cast"] if r["display_name"] == "Robert Malark")
    assert robert["actor_name"] == "Jeremy Craven"
    old_wise = next(r for r in bible["cast"] if r["display_name"] == "Old Wise")
    assert old_wise["actor_name"] == "Steven Shaw"
    assert "Michael Adonis" not in str(bible)


def _persist_catalog(catalog):
    _write_overlay(catalog)
    invalidate_fan_catalog_cache()
    return catalog


@patch("app.ops.characters.publish_catalog")
def test_import_cast_bible_replaces_stubs(mock_publish):
    mock_publish.side_effect = _persist_catalog
    result = import_cast_bible(replace=True)
    assert result["total"] == 12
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
    assert data["total"] == 12
    deborah = next(c for c in data["characters"] if c["display_name"] == "Deborah Eisner")
    assert deborah["actor_name"] == "Rachel Noll James"