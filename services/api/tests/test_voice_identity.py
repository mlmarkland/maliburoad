"""Unit tests for VoiceIdentityClient + InMemoryVoiceStore (no AWS)."""
from __future__ import annotations

from app.agent_curation.voice_identity import (
    InMemoryVoiceStore,
    VoiceIdentityClient,
    _cosine,
    _fake_embed_from_bytes,
)


def test_enroll_and_match_same_audio_hits():
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    eid = client.enroll("raymond-forrester", b"fake-audio-ray-1")
    assert eid.startswith("voice-")
    hits = client.match(b"fake-audio-ray-1", threshold=0.5)
    assert any(h["character_id"] == "raymond-forrester" for h in hits)
    ray = next(h for h in hits if h["character_id"] == "raymond-forrester")
    assert ray["score"] >= 0.99  # identical embed → cosine ~1


def test_enroll_and_match_sameish_audio_hits():
    """Same audio family re-match: enroll then match identical window hits."""
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    client.enroll("raymond-forrester", b"fake-audio-ray")
    hits = client.match(b"fake-audio-ray", threshold=0.5)
    assert any(h["character_id"] == "raymond-forrester" for h in hits)


def test_match_different_audio_below_threshold():
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    client.enroll("raymond-forrester", b"audio-speaker-a-xxxxxxxxxxxxxxx")
    hits = client.match(b"audio-speaker-b-yyyyyyyyyyyyyyy", threshold=0.99)
    assert not any(h["character_id"] == "raymond-forrester" for h in hits)


def test_match_returns_best_per_character_sorted():
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    audio_a = b"speaker-a-sample-bytes-001"
    audio_b = b"speaker-b-sample-bytes-002"
    client.enroll("raymond-forrester", audio_a)
    client.enroll("sally-dorsey", audio_b)
    hits = client.match(audio_a, threshold=0.5)
    assert hits[0]["character_id"] == "raymond-forrester"
    assert hits[0]["score"] >= 0.99


def test_inmemory_store_put_and_all():
    store = InMemoryVoiceStore()
    eid = store.put("hugo-von-brandt", [0.1, 0.2, 0.3])
    assert eid.startswith("voice-")
    rows = store.all()
    assert len(rows) == 1
    assert rows[0][0] == "hugo-von-brandt"
    assert rows[0][1] == [0.1, 0.2, 0.3]


def test_fake_embed_deterministic():
    a = _fake_embed_from_bytes(b"same")
    b = _fake_embed_from_bytes(b"same")
    c = _fake_embed_from_bytes(b"other")
    assert a == b
    assert len(a) == 16
    assert a != c
    assert _cosine(a, b) >= 0.99
