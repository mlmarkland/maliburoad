"""Unit tests for asr_transcribe pure helpers (no AWS required)."""
from __future__ import annotations

from app.agent_curation.asr_transcribe import parse_speaker_segments


def test_parse_speaker_segments_minimal():
    payload = {
        "results": {
            "speaker_labels": {
                "segments": [
                    {
                        "speaker_label": "spk_0",
                        "start_time": "4.5",
                        "end_time": "8.2",
                        "items": [],
                    }
                ]
            },
            "transcripts": [{"transcript": "hello"}],
        }
    }
    segs = parse_speaker_segments(payload)
    assert segs[0]["speaker"] == "spk_0"
    assert segs[0]["start"] == 4.5
    assert segs[0]["end"] == 8.2


def test_parse_speaker_segments_empty():
    assert parse_speaker_segments({}) == []
    assert parse_speaker_segments({"results": {}}) == []
    assert parse_speaker_segments({"results": {"speaker_labels": {}}}) == []


def test_parse_speaker_segments_multiple():
    payload = {
        "results": {
            "speaker_labels": {
                "segments": [
                    {
                        "speaker_label": "spk_0",
                        "start_time": "0.0",
                        "end_time": "1.5",
                    },
                    {
                        "speaker_label": "spk_1",
                        "start_time": "1.5",
                        "end_time": "3.0",
                    },
                ]
            }
        }
    }
    segs = parse_speaker_segments(payload)
    assert len(segs) == 2
    assert segs[1]["speaker"] == "spk_1"
    assert segs[1]["start"] == 1.5
    assert segs[1]["end"] == 3.0
