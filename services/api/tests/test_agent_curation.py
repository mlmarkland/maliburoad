from app.agent_curation.caption_seo import apply_caption_seo, _is_stub_title
from app.agent_curation.characters import apply_character_cards
from app.agent_curation.chop_rank import apply_chop_rank


def _catalog():
    return {
        "assets": {
            "scenes": [
                {
                    "id": "scene-031",
                    "title": "1960 · Prelude — 00:02:42",
                    "is_spoiler": False,
                    "ops": {"hero_scene": True, "needs_review": True, "hero_rank": 1},
                    "metadata": {
                        "mood_tags": ["meditative"],
                        "locations": ["Malibu"],
                        "characters": ["Raymond Forrester", "Luna Vale"],  # Luna = hallucinated
                    },
                    "browse": {"act": 1, "segment": 1},
                }
            ],
            "characters": [
                {
                    "id": "char-luna-vale",
                    "display_name": "Luna Vale",
                    "agent": "agent_curation_ac3",
                }
            ],
        },
        "browse_enrichment": {"hero_target": 32},
    }


def test_stub_title_detect():
    assert _is_stub_title("1960 · Prelude — 00:02:42")
    assert not _is_stub_title("Malibu Coastline Dawn")


def test_caption_seo_rewrites_and_publishes():
    cat = _catalog()
    r = apply_caption_seo(cat, autopublish=True, use_grok=False)
    scene = cat["assets"]["scenes"][0]
    assert r["stats"]["titles_rewritten"] == 1
    assert "00:02:42" not in scene["title"]
    assert scene["ops"]["seo_published"] is True
    assert scene["ops"]["needs_review"] is False
    assert scene["ops"]["seo_slug"]
    assert scene["metadata"]["marketing_blurb"]


def test_characters_cards_cast_bible_only():
    cat = _catalog()
    apply_caption_seo(cat, autopublish=True, use_grok=False)
    r = apply_character_cards(
        cat,
        autopublish=True,
        use_rekognition=False,
        use_collection=False,
        use_grok=True,
        virtual_refs=False,
    )
    chars = cat["assets"]["characters"]
    assert isinstance(chars, list)
    names = {c.get("display_name") for c in chars}
    assert "Luna Vale" not in names
    assert "Raymond Forrester" in names
    assert "Sally Dorsey" in names
    assert all((c.get("enrichment") or {}).get("source") == "cast_bible" for c in chars)
    actors = cat["assets"]["actors"]
    assert isinstance(actors, list) and len(actors) >= 1
    assert any(a.get("display_name") == "Montgomery Markland" for a in actors)
    # scene meta scrubbed
    meta_chars = cat["assets"]["scenes"][0]["metadata"]["characters"]
    assert "Luna Vale" not in meta_chars
    assert "Raymond Forrester" in meta_chars
    assert r["character_count"] >= 10
    assert r["stats"]["grok_named"] == 0


def test_scorecard_loop_flags_zero_traffic():
    from app.agent_curation.scorecard_loop import apply_scorecard_loop

    cat = _catalog()
    apply_caption_seo(cat, autopublish=True, use_grok=False)
    r = apply_scorecard_loop(cat, events=[])
    assert r["agent"] == "scorecard_loop"
    assert cat["assets"]["scenes"][0]["ops"].get("agent_recaption") is True


def test_chop_rank_sets_rank():
    cat = _catalog()
    r = apply_chop_rank(cat, autopublish=True)
    assert r["stats"]["heroes_before"] == 1


def test_cluster_external_id_format():
    from app.agent_curation.rekognition_faces import _external_id

    assert _external_id("scene-031", 0) == "scene-031__f0"
