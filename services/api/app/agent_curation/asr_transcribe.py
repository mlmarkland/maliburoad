"""Amazon Transcribe batch helpers for film ASR + speaker diarization (P2).

StartTranscriptionJob with ShowSpeakerLabels; parse speaker_labels segments.
Transcribe needs audio media (wav/mp3/flac/ogg/amr/webm) — not raw video
containers for reliable diarization. Extract audio first (see CLI docstring).
"""
from __future__ import annotations

import logging
import os
import uuid
from typing import Any

logger = logging.getLogger(__name__)

BUCKET_DEFAULT = os.environ.get(
    "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
)
DEFAULT_AUDIO_KEY = "fan/audio/malibu-feature.wav"
DEFAULT_OUT_PREFIX = "fan/transcripts/"
REGION = os.environ.get("AWS_REGION", "us-east-1")


def _client(region: str | None = None):
    import boto3

    return boto3.client("transcribe", region_name=region or REGION)


def parse_speaker_segments(transcribe_json: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract [{speaker, start, end}] from Transcribe job JSON.

    Pure helper — no AWS. Uses results.speaker_labels.segments.
    """
    segs: list[dict[str, Any]] = []
    labels = (transcribe_json.get("results") or {}).get("speaker_labels") or {}
    for s in labels.get("segments") or []:
        if not isinstance(s, dict):
            continue
        segs.append(
            {
                "speaker": s.get("speaker_label"),
                "start": float(s.get("start_time") or 0),
                "end": float(s.get("end_time") or 0),
            }
        )
    return segs


def start_film_transcription(
    *,
    bucket: str,
    audio_key: str,
    out_prefix: str = DEFAULT_OUT_PREFIX,
    language_code: str = "en-US",
    max_speakers: int = 12,
    region: str | None = None,
    job_name: str | None = None,
) -> dict[str, str]:
    """StartTranscriptionJob with ShowSpeakerLabels=True.

    Returns {"job_name", "output_key", "media_uri"}.
    Audio object must already exist at s3://bucket/audio_key.
    """
    prefix = out_prefix if out_prefix.endswith("/") else f"{out_prefix}/"
    job = job_name or f"malibu-film-{uuid.uuid4().hex[:10]}"
    output_key = f"{prefix}{job}.json"
    media_uri = f"s3://{bucket}/{audio_key}"
    client = _client(region)
    client.start_transcription_job(
        TranscriptionJobName=job,
        LanguageCode=language_code,
        Media={"MediaFileUri": media_uri},
        OutputBucketName=bucket,
        OutputKey=output_key,
        Settings={
            "ShowSpeakerLabels": True,
            "MaxSpeakerLabels": max_speakers,
        },
    )
    logger.info("Started Transcribe job %s media=%s out=%s", job, media_uri, output_key)
    return {"job_name": job, "output_key": output_key, "media_uri": media_uri}


def get_transcription_job(
    job_name: str,
    *,
    region: str | None = None,
) -> dict[str, Any]:
    """Poll GetTranscriptionJob; return a compact status dict.

    Keys: job_name, status, failure_reason, transcript_uri, media_uri,
    completion_time, creation_time (ISO strings when present).
    """
    client = _client(region)
    resp = client.get_transcription_job(TranscriptionJobName=job_name)
    job = resp.get("TranscriptionJob") or {}
    status = job.get("TranscriptionJobStatus") or "UNKNOWN"
    out: dict[str, Any] = {
        "job_name": job.get("TranscriptionJobName") or job_name,
        "status": status,
        "failure_reason": job.get("FailureReason"),
        "transcript_uri": (job.get("Transcript") or {}).get("TranscriptFileUri"),
        "media_uri": (job.get("Media") or {}).get("MediaFileUri"),
        "language_code": job.get("LanguageCode"),
    }
    for key, src in (
        ("completion_time", "CompletionTime"),
        ("creation_time", "CreationTime"),
        ("start_time", "StartTime"),
    ):
        val = job.get(src)
        if val is not None:
            out[key] = val.isoformat() if hasattr(val, "isoformat") else str(val)
    return out
