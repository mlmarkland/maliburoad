"""Cloud AVN voice-identity job — no laptop install for tenants.

Runs in Lambda (FFMPEG_PATH) or any host with ffmpeg + AWS creds.
Reads m4a + transcript + bindings from S3; writes clips + voice bank + job status.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.agent_curation.asr_transcribe import parse_speaker_segments
from app.agent_curation.voice_identity import InMemoryVoiceStore, VoiceIdentityClient

logger = logging.getLogger(__name__)

BUCKET_DEFAULT = os.environ.get(
    "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
)
AUDIO_KEY_DEFAULT = "fan/audio/malibu-feature-asr.m4a"
TRANSCRIPT_KEY_DEFAULT = "fan/transcripts/malibu-film-66c1d065e0.json"
BANK_KEY_DEFAULT = "fan/agent-curation/voice-bank.json"
JOB_KEY_DEFAULT = "fan/agent-curation/voice-identity-job.json"
CLIPS_PREFIX_DEFAULT = "fan/voices/canonical/"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _s3():
    import boto3

    return boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def _ffmpeg_bin() -> str:
    return (
        os.environ.get("FFMPEG_PATH")
        or os.environ.get("FFMPEG_BINARY")
        or "ffmpeg"
    )


def _download(bucket: str, key: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    _s3().download_file(bucket, key, str(dest))


def _upload_bytes(bucket: str, key: str, body: bytes, content_type: str) -> str:
    _s3().put_object(Bucket=bucket, Key=key, Body=body, ContentType=content_type)
    return f"s3://{bucket}/{key}"


def _upload_json(bucket: str, key: str, doc: dict[str, Any]) -> str:
    body = (json.dumps(doc, indent=2) + "\n").encode("utf-8")
    return _upload_bytes(bucket, key, body, "application/json")


def _get_json_s3(bucket: str, key: str) -> dict[str, Any]:
    obj = _s3().get_object(Bucket=bucket, Key=key)
    return json.loads(obj["Body"].read().decode("utf-8"))


def _longest_segment(speech: list[dict[str, Any]], spk: str) -> tuple[float, float] | None:
    best = None
    best_dur = 0.0
    for seg in speech:
        if seg.get("speaker") != spk:
            continue
        try:
            s0 = float(seg.get("start") or 0)
            s1 = float(seg.get("end") or 0)
        except (TypeError, ValueError):
            continue
        dur = s1 - s0
        if dur > best_dur:
            best_dur = dur
            best = (s0, s1)
    return best


def _extract_wav(
    ffmpeg: str, src: Path, t0: float, t1: float, dest: Path, max_sec: float
) -> None:
    dur = min(max_sec, max(0.5, t1 - t0))
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{t0:.3f}",
        "-i",
        str(src),
        "-t",
        f"{dur:.3f}",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "ffmpeg failed")[-800:])


def load_job_status(
    *,
    bucket: str = BUCKET_DEFAULT,
    job_key: str = JOB_KEY_DEFAULT,
) -> dict[str, Any]:
    try:
        return _get_json_s3(bucket, job_key)
    except Exception as exc:
        return {
            "status": "never_run",
            "error": str(exc)[:200],
            "job_key": f"s3://{bucket}/{job_key}",
        }


def run_voice_identity_job(
    *,
    bucket: str = BUCKET_DEFAULT,
    audio_key: str = AUDIO_KEY_DEFAULT,
    transcript_key: str = TRANSCRIPT_KEY_DEFAULT,
    bindings: dict[str, Any] | None = None,
    bindings_key: str | None = None,
    bank_key: str = BANK_KEY_DEFAULT,
    job_key: str = JOB_KEY_DEFAULT,
    clips_prefix: str = CLIPS_PREFIX_DEFAULT,
    max_clip_sec: float = 4.0,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Cloud job: extract canonical_spk windows → mock-embed enroll → S3 bank.

    Tenant-facing: zero local install. Fails clearly if ffmpeg missing.
    """
    started = _utcnow()
    status: dict[str, Any] = {
        "agent": "avn_voice_identity_job",
        "status": "running",
        "started_at": started,
        "mode": "cloud_s3",
        "bucket": bucket,
        "audio_key": audio_key,
        "transcript_key": transcript_key,
        "dry_run": dry_run,
        "policy": "canonical_spk_cloud_v1",
        "tenant_contract": "no_local_ffmpeg_required",
    }
    if not dry_run:
        try:
            _upload_json(bucket, job_key, status)
        except Exception as exc:
            logger.warning("job status pre-write failed: %s", exc)

    try:
        if bindings is None:
            # Prefer published bindings if present
            for key in (
                bindings_key,
                "fan/agent-curation/identity-bindings.json",
            ):
                if not key:
                    continue
                try:
                    bindings = _get_json_s3(bucket, key)
                    status["bindings_key"] = key
                    break
                except Exception:
                    continue
        if not isinstance(bindings, dict):
            raise RuntimeError(
                "bindings required: pass bindings= or upload "
                "fan/agent-curation/identity-bindings.json"
            )

        collapse = bindings.get("collapse") or {}
        canonical = collapse.get("canonical_spk") or {}
        if not canonical:
            # derive first spk per character
            from collections import defaultdict

            inv: dict[str, list[str]] = defaultdict(list)
            for spk, cid in (bindings.get("bindings") or {}).items():
                inv[str(cid)].append(str(spk))
            canonical = {cid: sorted(spks)[0] for cid, spks in inv.items()}

        transcript = _get_json_s3(bucket, transcript_key)
        speech = parse_speaker_segments(transcript)
        ffmpeg = _ffmpeg_bin()

        enrollments: list[dict[str, Any]] = []
        embed_mode = "unset"
        with tempfile.TemporaryDirectory(prefix="avn-voice-") as tmp:
            tmp_path = Path(tmp)
            audio_path = tmp_path / "feature.m4a"
            _download(bucket, audio_key, audio_path)

            store = InMemoryVoiceStore()
            endpoint = os.environ.get("VOICE_EMBED_ENDPOINT", "").strip() or None
            client = VoiceIdentityClient(store=store, endpoint_name=endpoint)

            for cid, spk in sorted(canonical.items()):
                win = _longest_segment(speech, spk)
                if not win:
                    enrollments.append(
                        {"character_id": cid, "canonical_spk": spk, "error": "no_speech"}
                    )
                    continue
                t0, t1 = win
                clip_local = tmp_path / f"{cid}__{spk}.wav"
                _extract_wav(ffmpeg, audio_path, t0, t1, clip_local, max_clip_sec)
                audio_bytes = clip_local.read_bytes()
                clip_key = f"{clips_prefix}{cid}__{spk}.wav"
                if not dry_run:
                    clip_uri = _upload_bytes(
                        bucket, clip_key, audio_bytes, "audio/wav"
                    )
                else:
                    clip_uri = f"s3://{bucket}/{clip_key}"
                eid = client.enroll(cid, audio_bytes)
                embed_mode = getattr(client, "last_embed_mode", "unset")
                hits = client.match(audio_bytes, threshold=0.5)
                enrollments.append(
                    {
                        "character_id": cid,
                        "canonical_spk": spk,
                        "window": {
                            "start": t0,
                            "end": t1,
                            "clip_sec": min(max_clip_sec, t1 - t0),
                        },
                        "clip_s3": clip_uri,
                        "clip_bytes": len(audio_bytes),
                        "voice_embedding_id": eid,
                        "mode": embed_mode,
                        "match_self": bool(
                            hits and hits[0].get("character_id") == cid
                        ),
                    }
                )

        ok = any(e.get("match_self") for e in enrollments) and all(
            e.get("match_self") for e in enrollments if "error" not in e
        )
        bank = {
            "agent": "voice_enroll_canonical_cloud",
            "mode": embed_mode if enrollments else "unset",
            "policy": "canonical_spk_cloud_v1",
            "completed_at": _utcnow(),
            "enroll_count": sum(1 for e in enrollments if e.get("voice_embedding_id")),
            "enrollments": enrollments,
            "match_smoke_all_hit": ok,
            "audio_key": audio_key,
            "transcript_key": transcript_key,
            "tenant_contract": "no_local_ffmpeg_required",
            "endpoint": os.environ.get("VOICE_EMBED_ENDPOINT") or None,
            "note": (
                "SageMaker ECAPA when VOICE_EMBED_ENDPOINT set; "
                "else real_audio_pcm_embed from WAV signal features."
            ),
        }
        if not dry_run:
            bank_uri = _upload_json(bucket, bank_key, bank)
        else:
            bank_uri = f"s3://{bucket}/{bank_key}"

        status.update(
            {
                "status": "COMPLETED" if ok else "COMPLETED_WITH_ERRORS",
                "completed_at": _utcnow(),
                "enroll_count": bank["enroll_count"],
                "match_smoke_all_hit": ok,
                "bank_s3": bank_uri,
                "enrollments": enrollments,
            }
        )
    except Exception as exc:
        logger.exception("voice identity job failed")
        status.update(
            {
                "status": "FAILED",
                "completed_at": _utcnow(),
                "error": str(exc)[:800],
            }
        )

    if not dry_run:
        try:
            _upload_json(bucket, job_key, status)
            status["job_s3"] = f"s3://{bucket}/{job_key}"
        except Exception as exc:
            status["job_status_write_error"] = str(exc)[:200]
    return status
