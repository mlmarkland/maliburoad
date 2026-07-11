"""Unit tests for IdentityLinker face↔spk co-temporal binds."""
from __future__ import annotations

from app.agent_curation.identity_linker import (
    collapse_bindings_by_character,
    face_events_from_catalog_scenes,
    link_speakers_to_characters,
    voice_by_scene_from_bindings,
)
from app.ops.character_utils import slugify_character_name


def test_link_unique_face_during_speech_raymond():
    speech = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
    face_timeline = [
        {"t": 5.0, "characters": ["Raymond Forrester"]},
    ]
    bindings = link_speakers_to_characters(
        speech, face_timeline, slugify_character_name
    )
    assert bindings["spk_0"] == "raymond-forrester"


def test_link_default_slugify_fn():
    speech = [{"speaker": "spk_0", "start": 1.0, "end": 3.0}]
    faces = [{"t": 2.0, "characters": ["Sally Dorsey"]}]
    bindings = link_speakers_to_characters(speech, faces)
    assert bindings["spk_0"] == "sally-dorsey"


def test_link_ambiguous_faces_no_bind():
    speech = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
    faces = [
        {"t": 5.0, "characters": ["Raymond Forrester", "Sally Dorsey"]},
    ]
    bindings = link_speakers_to_characters(speech, faces, slugify_character_name)
    assert "spk_0" not in bindings
    assert bindings == {}


def test_link_face_outside_window_ignored():
    speech = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
    faces = [
        {"t": 1.0, "characters": ["Raymond Forrester"]},
        {"t": 10.0, "characters": ["Sally Dorsey"]},
    ]
    bindings = link_speakers_to_characters(speech, faces, slugify_character_name)
    assert bindings == {}


def test_link_multiple_speakers():
    speech = [
        {"speaker": "spk_0", "start": 0.0, "end": 2.0},
        {"speaker": "spk_1", "start": 3.0, "end": 5.0},
    ]
    faces = [
        {"t": 1.0, "characters": ["Dorothy Crowder"]},
        {"t": 4.0, "characters": ["Hugo Von Brandt"]},
    ]
    bindings = link_speakers_to_characters(speech, faces, slugify_character_name)
    assert bindings["spk_0"] == "dorothy-crowder"
    assert bindings["spk_1"] == "hugo-von-brandt"


def test_link_first_bind_wins_on_later_conflict():
    speech = [
        {"speaker": "spk_0", "start": 0.0, "end": 2.0},
        {"speaker": "spk_0", "start": 10.0, "end": 12.0},
    ]
    faces = [
        {"t": 1.0, "characters": ["Raymond Forrester"]},
        {"t": 11.0, "characters": ["Sally Dorsey"]},
    ]
    bindings = link_speakers_to_characters(speech, faces, slugify_character_name)
    assert bindings["spk_0"] == "raymond-forrester"


def test_face_events_from_face_match_only():
    scenes = [
        {
            "id": "scene-054",
            "start_tc": "00:04:33",
            "duration_sec": 15,
            "metadata": {
                "character_evidence": {
                    "Dorothy Crowder": ["face_match"],
                    "Raymond Forrester": ["continuity_cluster"],
                }
            },
        }
    ]
    events = face_events_from_catalog_scenes(scenes)
    assert len(events) == 1
    assert events[0]["characters"] == ["Dorothy Crowder"]
    assert abs(events[0]["t"] - (4 * 60 + 33 + 7.5)) < 0.1


def test_voice_by_scene_overlap():
    scenes = [
        {"id": "s1", "start_tc": "00:00:10", "duration_sec": 10},
        {"id": "s2", "start_tc": "00:00:30", "duration_sec": 10},
    ]
    speech = [
        {"speaker": "spk_0", "start": 12.0, "end": 14.0},
        {"speaker": "spk_1", "start": 35.0, "end": 36.0},
    ]
    bindings = {"spk_0": "raymond-forrester", "spk_1": "sally-dorsey"}
    slug_to_name = {
        "raymond-forrester": "Raymond Forrester",
        "sally-dorsey": "Sally Dorsey",
    }
    by = voice_by_scene_from_bindings(scenes, speech, bindings, slug_to_name)
    assert by["s1"] == ["Raymond Forrester"]
    assert by["s2"] == ["Sally Dorsey"]


def test_majority_strategy_overvotes_first_bind():
    speech = [
        {"speaker": "spk_0", "start": 0.0, "end": 1.0},
        {"speaker": "spk_0", "start": 2.0, "end": 3.0},
        {"speaker": "spk_0", "start": 4.0, "end": 5.0},
    ]
    faces = [
        {"t": 0.5, "characters": ["Sally Dorsey"]},  # 1 vote
        {"t": 2.5, "characters": ["Raymond Forrester"]},
        {"t": 4.5, "characters": ["Raymond Forrester"]},  # 2 votes
    ]
    first = link_speakers_to_characters(speech, faces, strategy="first_bind")
    maj = link_speakers_to_characters(speech, faces, strategy="majority")
    assert first["spk_0"] == "sally-dorsey"
    assert maj["spk_0"] == "raymond-forrester"


def test_collapse_bindings_by_character():
    bindings = {
        "spk_0": "raymond-forrester",
        "spk_7": "raymond-forrester",
        "spk_2": "dorothy-crowder",
    }
    speech = [
        {"speaker": "spk_0", "start": 0.0, "end": 10.0},
        {"speaker": "spk_7", "start": 20.0, "end": 22.0},
        {"speaker": "spk_2", "start": 30.0, "end": 31.0},
    ]
    col = collapse_bindings_by_character(bindings, speech)
    assert set(col["by_character"]["raymond-forrester"]) == {"spk_0", "spk_7"}
    assert col["canonical_spk"]["raymond-forrester"] == "spk_0"  # longer speech
    assert col["unique_characters"] == 2
