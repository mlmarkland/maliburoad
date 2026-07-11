"""Unit tests for scene_tag_enrich pure helpers (no AWS)."""
from __future__ import annotations

from app.agent_curation.scene_tag_enrich import (
    STUB_NAMES,
    apply_continuity_union,
    apply_scene_tag_enrich,
    build_continuity_clusters,
    collect_evidence,
    merge_character_names,
    names_from_evidence,
    strip_stubs,
)


def test_strip_stubs():
    assert strip_stubs(["Alex", "Raymond Forrester", "Morgan"]) == ["Raymond Forrester"]
    assert "Alex" in STUB_NAMES


def test_merge_ops_manual_keeps_principal_and_adds_primary():
    out, sources, per = merge_character_names(
        existing=["Sally Dorsey"],
        suggested=[{"name": "Raymond Forrester", "source": "bible_mention", "confidence": 0.9}],
        ops_manual=True,
        max_chars=6,
    )
    assert "Sally Dorsey" in out
    assert "Raymond Forrester" in out


def test_merge_non_manual_replaces_stubs_with_primary():
    out, sources, per = merge_character_names(
        existing=["Alex", "Morgan"],
        suggested=[{"name": "Hugo Von Brandt", "source": "bible_mention", "confidence": 0.9}],
        ops_manual=False,
        max_chars=6,
        replace_agent=True,
    )
    assert "Alex" not in out
    assert "Morgan" not in out
    assert out == ["Hugo Von Brandt"]


def test_neighbor_only_does_not_write_names():
    """Case study scene-054: neighbor must not add Sally without face/bible."""
    out, sources, per = merge_character_names(
        existing=["Dorothy Crowder", "Raymond Forrester", "Sally Dorsey"],
        suggested=[
            {"name": "Dorothy Crowder", "source": "face_match", "confidence": 0.99},
            {"name": "Sally Dorsey", "source": "neighbor", "confidence": 0.55},
            {"name": "Raymond Forrester", "source": "neighbor", "confidence": 0.55},
        ],
        ops_manual=False,
        max_chars=6,
        replace_agent=True,
    )
    assert out == ["Dorothy Crowder"]
    assert "Sally Dorsey" not in out
    assert "Raymond Forrester" not in out
    assert "face_match" in sources
    assert per["Dorothy Crowder"] == ["face_match"]


def test_names_from_evidence_primary_only():
    ev = collect_evidence(
        [
            {"name": "Dorothy Crowder", "source": "face_match", "confidence": 0.99},
            {"name": "Sally Dorsey", "source": "neighbor", "confidence": 0.55},
        ]
    )
    names, tags, per = names_from_evidence(ev, max_chars=6)
    assert names == ["Dorothy Crowder"]
    assert "neighbor" not in tags or "face_match" in tags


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


def test_apply_clears_neighbor_contamination_on_replace():
    """Re-run wipes prior agent neighbor tags; only primary remains."""
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-054",
                    "title": "Psychedelic Reverie on Malibu Shores",
                    "metadata": {
                        "characters": [
                            "Dorothy Crowder",
                            "Raymond Forrester",
                            "Sally Dorsey",
                        ],
                        "character_sources": ["face_match", "neighbor"],
                        "enrichment_source": "agent_curation",
                    },
                    "browse": {"act_segment": "A1.1"},
                    # No thumb → no face; no bible mention in title → empty primary
                }
            ]
        }
    }
    report = apply_scene_tag_enrich(
        catalog, dry_run=False, use_face_match=False, replace_agent=True
    )
    scene = catalog["assets"]["scenes"][0]
    # Title has no cast names → characters cleared (not neighbor re-fill)
    assert scene["metadata"]["characters"] == []
    assert report["policy"] == "primary_evidence_face_voice_continuity_v4"


def test_voice_match_tags_offscreen():
    """Off-screen speech tags scene with no face (product presence rule)."""
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "s1",
                    "start_tc": "00:00:10",
                    "title": "silent face",
                    "metadata": {},
                },
                {
                    "id": "s2",
                    "start_tc": "00:00:12",
                    "title": "cutaway",
                    "metadata": {},
                },
            ]
        }
    }
    # no face, bible none; voice on cutaway only
    report = apply_scene_tag_enrich(
        catalog,
        dry_run=False,
        use_face_match=False,
        use_bible_mention=False,
        voice_by_scene={"s2": ["Raymond Forrester"]},
    )
    assert "Raymond Forrester" in catalog["assets"]["scenes"][1]["metadata"]["characters"]
    assert (
        "voice_match"
        in catalog["assets"]["scenes"][1]["metadata"]["character_evidence"][
            "Raymond Forrester"
        ]
    )
    assert report["voice_names_added"] >= 1
    assert report["policy"] == "primary_evidence_face_voice_continuity_v7"
    # s1 may get Raymond via continuity (gap 2s ≤ 18s)
    s1_chars = catalog["assets"]["scenes"][0]["metadata"].get("characters") or []
    if s1_chars:
        assert "Raymond Forrester" in s1_chars
        assert "continuity_cluster" in (
            catalog["assets"]["scenes"][0]["metadata"]
            .get("character_evidence", {})
            .get("Raymond Forrester")
            or []
        )


def test_seed_faces_from_evidence_plus_voice():
    """P4 offline path: face from evidence + voice_match without Rekognition."""
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-054",
                    "start_tc": "00:04:33",
                    "duration_sec": 15,
                    "title": "reverie",
                    "metadata": {
                        "character_evidence": {
                            "Dorothy Crowder": ["face_match"],
                        }
                    },
                }
            ]
        }
    }
    report = apply_scene_tag_enrich(
        catalog,
        dry_run=False,
        use_face_match=True,
        seed_faces_from_evidence=True,
        use_bible_mention=False,
        use_continuity=False,
        voice_by_scene={"scene-054": ["Raymond Forrester"]},
    )
    chars = set(catalog["assets"]["scenes"][0]["metadata"]["characters"])
    assert "Dorothy Crowder" in chars
    assert "Raymond Forrester" in chars
    ev = catalog["assets"]["scenes"][0]["metadata"]["character_evidence"]
    assert "face_match" in ev["Dorothy Crowder"]
    assert "voice_match" in ev["Raymond Forrester"]
    assert report["seed_faces_from_evidence"] is True


def test_build_continuity_clusters_gap():
    # Consecutive start_tc gaps ≤ 18s form one cluster; far scene alone.
    # b→c = 16s (≤18); c→d = 5m+ (split).
    scenes = [
        {"id": "a", "start_tc": "00:04:09"},
        {"id": "b", "start_tc": "00:04:14"},
        {"id": "c", "start_tc": "00:04:30"},
        {"id": "d", "start_tc": "00:10:00"},  # far
    ]
    clusters = build_continuity_clusters(scenes, gap_sec=18.0)
    # a,b,c same cluster; d alone
    ids = [set(c) for c in clusters]
    assert {"a", "b", "c"} in ids or any({"a", "b", "c"}.issubset(s) for s in ids)
    assert any(s == {"d"} or ("d" in s and len(s) == 1) for s in ids)


def test_scene_054_continuity_adds_raymond_not_sally():
    """Face on 054 = Dorothy only; 053/055 have Raymond → cluster union."""
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-053",
                    "start_tc": "00:04:25",
                    "metadata": {},
                    "_face_hits": ["Dorothy Crowder", "Raymond Forrester"],
                },
                {
                    "id": "scene-054",
                    "start_tc": "00:04:33",
                    "metadata": {},
                    "_face_hits": ["Dorothy Crowder"],
                },
                {
                    "id": "scene-055",
                    "start_tc": "00:04:48",
                    "metadata": {},
                    "_face_hits": ["Raymond Forrester", "Dorothy Crowder"],
                },
            ]
        }
    }
    out = apply_continuity_union(
        {
            "scene-053": ["Dorothy Crowder", "Raymond Forrester"],
            "scene-054": ["Dorothy Crowder"],
            "scene-055": ["Raymond Forrester", "Dorothy Crowder"],
        },
        catalog["assets"]["scenes"],
        gap_sec=18.0,
        max_span_sec=60.0,
    )
    assert set(out["scene-054"]) == {"Dorothy Crowder", "Raymond Forrester"}
    assert "Sally Dorsey" not in out["scene-054"]


def test_continuity_per_character_not_mega_union():
    """Sally face-matched far earlier must not infect 054 via full-act gap chain."""
    scenes = [
        {"id": "scene-010", "start_tc": "00:01:00", "metadata": {}},
        {"id": "scene-011", "start_tc": "00:01:10", "metadata": {}},
        # ... many 10s steps would still chain; max_span_sec from Sally origin blocks
        {"id": "scene-053", "start_tc": "00:04:25", "metadata": {}},
        {"id": "scene-054", "start_tc": "00:04:33", "metadata": {}},
        {"id": "scene-055", "start_tc": "00:04:48", "metadata": {}},
    ]
    # Build dense chain 01:00 → 04:48 every 10s so gaps < 18
    dense = [{"id": f"s{i}", "start_tc": f"00:{1 + i // 6:02d}:{(i * 10) % 60:02d}", "metadata": {}} for i in range(20)]
    # Simpler explicit:
    scenes = [
        {"id": "early", "start_tc": "00:01:00", "metadata": {}},
        {"id": "mid", "start_tc": "00:01:15", "metadata": {}},
        {"id": "scene-053", "start_tc": "00:04:25", "metadata": {}},
        {"id": "scene-054", "start_tc": "00:04:33", "metadata": {}},
        {"id": "scene-055", "start_tc": "00:04:48", "metadata": {}},
    ]
    out = apply_continuity_union(
        {
            "early": ["Sally Dorsey"],
            "scene-053": ["Dorothy Crowder", "Raymond Forrester"],
            "scene-054": ["Dorothy Crowder"],
            "scene-055": ["Raymond Forrester", "Dorothy Crowder"],
        },
        scenes,
        gap_sec=18.0,
        max_span_sec=60.0,
    )
    # early→mid ok for Sally; mid→053 gap ~190s > 18 → Sally cannot reach 054
    assert "Sally Dorsey" not in out.get("scene-054", [])
    assert "Raymond Forrester" in out["scene-054"]


def test_sally_046_not_reach_054_with_hop_and_span_limits():
    """Real prelude chain: Sally face on 046 (03:53) must not infect 054 (04:33).

    Gap chain is continuous (~5s steps) so max_span=60 alone still leaks;
    max_span=30 + max_hops=4 (product defaults) keeps Dorothy+Raymond only.
    """
    scenes = [
        {"id": f"scene-{i:03d}", "start_tc": tc}
        for i, tc in [
            (46, "00:03:53"),
            (47, "00:03:58"),
            (48, "00:04:05"),
            (49, "00:04:09"),
            (50, "00:04:14"),
            (51, "00:04:17"),
            (52, "00:04:21"),
            (53, "00:04:25"),
            (54, "00:04:33"),
            (55, "00:04:48"),
        ]
    ]
    faces = {
        "scene-046": ["Sally Dorsey"],
        "scene-049": ["Raymond Forrester", "Dorothy Crowder"],
        "scene-050": ["Raymond Forrester"],
        "scene-051": ["Dorothy Crowder"],
        "scene-053": ["Dorothy Crowder", "Raymond Forrester"],
        "scene-054": ["Dorothy Crowder"],
        "scene-055": ["Dorothy Crowder", "Raymond Forrester"],
    }
    out = apply_continuity_union(faces, scenes, gap_sec=18.0)
    assert set(out["scene-054"]) == {"Dorothy Crowder", "Raymond Forrester"}
    assert "Sally Dorsey" not in out["scene-054"]
    # Sally still reaches nearby thumbs (≤4 hops / ≤30s)
    assert "Sally Dorsey" in out["scene-050"]
