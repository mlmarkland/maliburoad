from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@patch("app.ops.character_suggest.load_mutable_catalog")
def test_suggest_scene_characters_bible_mention(mock_catalog):
    mock_catalog.return_value = {
        "updatedAt": "test",
        "assets": {
            "scenes": [
                {
                    "id": "scene-test",
                    "title": "Raymond Forrester arrives",
                    "start_tc": "00:10:00",
                    "end_tc": "00:10:06",
                    "browse": {"act_segment": "A1.1"},
                    "metadata": {
                        "characters": ["Alex"],
                        "decode_blurb": "A tense exchange with Raymond Forrester.",
                        "enrichment_source": "hero_stub",
                    },
                }
            ]
        },
    }
    response = client.post("/ops/catalog/scenes/scene-test/suggest-characters")
    assert response.status_code == 200
    data = response.json()
    assert data["scene_id"] == "scene-test"
    assert data["is_stub_only"] is True
    assert data["blocked_auto_apply"] is False
    names = [row["name"] for row in data["suggestions"]]
    assert "Raymond Forrester" in names
    assert "Alex" not in names
    assert "Morgan" not in names
    assert "The Director" not in names
    match = next(row for row in data["suggestions"] if row["name"] == "Raymond Forrester")
    assert match["source"] == "bible_mention"
    assert match["confidence"] == 0.90


@patch("app.ops.character_suggest.load_mutable_catalog")
def test_suggest_scene_characters_blocked_auto_apply(mock_catalog):
    mock_catalog.return_value = {
        "updatedAt": "test",
        "assets": {
            "scenes": [
                {
                    "id": "scene-manual",
                    "title": "Manual scene",
                    "start_tc": "00:00:00",
                    "end_tc": "00:00:06",
                    "browse": {"act_segment": "A1.1"},
                    "metadata": {
                        "characters": ["The Director"],
                        "enrichment_source": "ops_manual",
                    },
                }
            ]
        },
    }
    response = client.post("/ops/catalog/scenes/scene-manual/suggest-characters")
    assert response.status_code == 200
    data = response.json()
    assert data["blocked_auto_apply"] is True
    assert data["character_stubs"] == ["The Director"]


@patch("app.ops.character_suggest.load_mutable_catalog")
def test_suggest_scene_characters_neighbor(mock_catalog):
    mock_catalog.return_value = {
        "updatedAt": "test",
        "assets": {
            "scenes": [
                {
                    "id": "scene-a",
                    "start_tc": "00:01:00",
                    "end_tc": "00:01:06",
                    "browse": {"act_segment": "A1.2"},
                    "metadata": {"characters": ["Deborah Eisner"], "enrichment_source": "ops_manual"},
                },
                {
                    "id": "scene-b",
                    "start_tc": "00:02:00",
                    "end_tc": "00:02:06",
                    "browse": {"act_segment": "A1.2"},
                    "metadata": {"characters": ["Morgan"], "enrichment_source": "hero_stub"},
                },
                {
                    "id": "scene-c",
                    "start_tc": "00:03:00",
                    "end_tc": "00:03:06",
                    "browse": {"act_segment": "A1.2"},
                    "metadata": {"characters": ["Alex"], "enrichment_source": "hero_stub"},
                },
            ]
        },
    }
    response = client.post("/ops/catalog/scenes/scene-b/suggest-characters")
    assert response.status_code == 200
    data = response.json()
    names = [row["name"] for row in data["suggestions"]]
    assert "Deborah Eisner" in names
    neighbor = next(row for row in data["suggestions"] if row["name"] == "Deborah Eisner")
    assert neighbor["source"] == "neighbor"