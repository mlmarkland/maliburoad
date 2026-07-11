"""Unit tests for IdentityLinker face↔spk co-temporal binds."""
from __future__ import annotations

from app.agent_curation.identity_linker import link_speakers_to_characters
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
