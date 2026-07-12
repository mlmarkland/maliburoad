"""Unit tests for AVN desk presence + status (no AWS)."""
from app.ops.avn_desk import (
    build_avn_status,
    build_version_proposal_v0,
    decide_version_proposal,
    presence_from_evidence,
)
from app.agent_curation.voice_identity import _pcm_embed_from_wav


def test_presence_face_and_voice_split():
    p = presence_from_evidence(
        "scene-054",
        character_evidence={
            "Dorothy Crowder": ["face_match"],
            "Raymond Forrester": ["voice_match"],
        },
    )
    assert p["face"] == ["Dorothy Crowder"]
    assert p["voice"] == ["Raymond Forrester"]
    assert p["both"] == []
    assert p["has_face"] and p["has_voice"]
    assert "Dorothy" in p["summary"]
    assert "Raymond" in p["summary"]
    assert "face" in p["summary"].lower()
    assert "voice" in p["summary"].lower()


def test_presence_both():
    p = presence_from_evidence(
        "scene-001",
        character_evidence={"Sally Dorsey": ["face_match", "voice_match"]},
    )
    assert p["both"] == ["Sally Dorsey"]
    assert p["face"] == []
    assert p["voice"] == []


def test_presence_voice_fallback():
    p = presence_from_evidence(
        "scene-002",
        character_evidence={},
        voice_names=["Raymond Forrester"],
    )
    assert p["voice"] == ["Raymond Forrester"]


def test_pcm_embed_from_minimal_wav():
    # minimal 16-bit mono WAV with 1024 samples of a tone-ish pattern
    import struct

    n = 2048
    pcm = b"".join(struct.pack("<h", int(10000 * ((i % 32) / 16 - 1))) for i in range(n))
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + len(pcm))
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
        + b"data"
        + struct.pack("<I", len(pcm))
    )
    emb = _pcm_embed_from_wav(header + pcm)
    assert emb is not None
    assert len(emb) == 192
    assert abs(sum(x * x for x in emb) - 1.0) < 0.05


def test_version_proposal_v0_from_catalog():
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-054",
                    "title": "Probe",
                    "start_tc": "00:10:00",
                    "metadata": {
                        "character_evidence": {
                            "Dorothy Crowder": ["face_match"],
                            "Raymond Forrester": ["voice_match"],
                        }
                    },
                },
                {
                    "id": "scene-001",
                    "title": "Open",
                    "start_tc": "00:00:10",
                    "metadata": {
                        "character_evidence": {
                            "Sally Dorsey": ["face_match", "voice_match"],
                        }
                    },
                },
            ]
        }
    }
    prop = build_version_proposal_v0(catalog=catalog, max_scenes=10)
    assert prop["contract"] == "VersionProposalV0"
    assert prop["scene_count"] >= 1
    ids = [s["scene_id"] for s in prop["scenes"]]
    assert "scene-001" in ids

    decided = decide_version_proposal(
        decision="approve",
        note="Ship presence cut",
        proposal=prop,
        publish_s3=False,
    )
    assert decided["contract"] == "VersionProposalV1"
    assert decided["decision"] == "approve"
    assert decided["status"] == "APPROVED"
    assert decided["decision_note"] == "Ship presence cut"


def test_avn_status_shape_local():
    st = build_avn_status(catalog={"assets": {"scenes": []}})
    assert st["component"] == "avn"
    assert st.get("product") == "makato"
    assert "swarm" in st
    swarm = (st.get("swarm") or "").lower()
    assert "audio" in swarm and "visual" in swarm and "narrative" in swarm
    assert "self-improve" in swarm
    assert "bind_rate" in st
    assert "speakers_enrolled" in st
    assert "voice_job_status" in st
    assert st.get("modalities", {}).get("audio") is True
    assert isinstance(st.get("missions"), list)
    assert len(st["missions"]) >= 1
    # no s3:// paths in product fields
    blob = str(st.get("last_enrich")) + str(st.get("voice_job_status"))
    assert "s3://" not in blob
