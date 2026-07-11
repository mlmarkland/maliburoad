"""Unit tests for scene_tag_enrich pure helpers (no AWS)."""
from __future__ import annotations

from app.agent_curation.scene_tag_enrich import (
    STUB_NAMES,
    merge_character_names,
    strip_stubs,
    apply_scene_tag_enrich,
)


def test_strip_stubs():
    assert strip_stubs(["Alex", "Raymond Forrester", "Morgan"]) == ["Raymond Forrester"]
    assert "Alex" in STUB_NAMES


def test_merge_ops_manual_keeps_principal_and_adds_agent():
    out, sources = merge_character_names(
        existing=["Sally Dorsey"],
        suggested=[{"name": "Raymond Forrester", "source": "bible_mention"}],
        ops_manual=True,
        max_chars=6,
    )
    assert "Sally Dorsey" in out
    assert "Raymond Forrester" in out


def test_merge_non_manual_replaces_stubs():
    out, sources = merge_character_names(
        existing=["Alex", "Morgan"],
        suggested=[{"name": "Hugo Von Brandt", "source": "bible_mention"}],
        ops_manual=False,
        max_chars=6,
    )
    assert "Alex" not in out
    assert "Morgan" not in out
    assert out == ["Hugo Von Brandt"]


def test_apply_scene_tag_enrich_tags_bible_mention_and_provenance():
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "sc-1",
                    "title": "Raymond Forrester meets the sheriff",
                    "metadata": {
                        "characters": ["Alex"],
                        "decode_blurb": "",
                        "mood_tags": [],
                        "locations": [],
                    },
                    "browse": {"act_segment": "A1.1"},
                }
            ]
        }
    }
    report = apply_scene_tag_enrich(catalog, dry_run=False, use_face_match=False)
    scene = catalog["assets"]["scenes"][0]
    assert "Raymond Forrester" in (scene["metadata"]["characters"] or [])
    assert "Alex" not in (scene["metadata"]["characters"] or [])
    assert scene["metadata"]["enrichment_source"] == "agent_curation"
    assert "bible_mention" in (scene["metadata"].get("character_sources") or [])
    assert report["field_writes"] >= 1
    assert report["scenes_tagged"] >= 1
