"""Ops + operator-facing AVN voice identity job routes (cloud, no local install)."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.ops.operator_auth import require_operator_token

router = APIRouter(prefix="/ops/catalog/avn", tags=["ops-avn-voice"])

BUCKET = os.environ.get(
    "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
)


class VoiceIdentityRunIn(BaseModel):
    dry_run: bool = False
    audio_key: str | None = None
    transcript_key: str | None = None
    max_clip_sec: float = Field(default=4.0, ge=0.5, le=30.0)


@router.get("/voice-identity/status")
def voice_identity_status(
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    from app.agent_curation.voice_identity_job import load_job_status

    return {
        "tenant_id": "malibu_road",
        "component": "avn",
        "job": load_job_status(bucket=BUCKET),
    }


@router.post("/voice-identity/run")
def voice_identity_run(
    body: VoiceIdentityRunIn | None = None,
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Start cloud voice identity job (canonical_spk windows from S3 audio)."""
    from app.agent_curation.voice_identity_job import run_voice_identity_job

    body = body or VoiceIdentityRunIn()
    # Prefer local bindings file if present (Lambda package / green mirror)
    bindings = None
    try:
        from pathlib import Path
        import json

        for p in (
            Path("/var/task/data/LATEST-IDENTITY-BINDINGS.json"),
            Path(__file__).resolve().parents[3]
            / "infra"
            / "green"
            / "LATEST-IDENTITY-BINDINGS.json",
        ):
            if p.is_file():
                bindings = json.loads(p.read_text(encoding="utf-8"))
                break
    except Exception:
        bindings = None

    # S3 published bindings
    try:
        if bindings is None:
            import boto3

            obj = boto3.client("s3").get_object(
                Bucket=BUCKET,
                Key="fan/agent-curation/identity-bindings.json",
            )
            import json

            bindings = json.loads(obj["Body"].read().decode("utf-8"))
    except Exception:
        pass

    # Corporate-ops mirror (optional)
    if bindings is None:
        try:
            import json
            import boto3

            obj = boto3.client("s3").get_object(
                Bucket="markland-corporate-ops-100002491542",
                Key="ops/architecture/malibu/LATEST-IDENTITY-BINDINGS.json",
            )
            bindings = json.loads(obj["Body"].read().decode("utf-8"))
        except Exception:
            pass

    report = run_voice_identity_job(
        bucket=BUCKET,
        audio_key=body.audio_key or "fan/audio/malibu-feature-asr.m4a",
        transcript_key=body.transcript_key
        or "fan/transcripts/malibu-film-66c1d065e0.json",
        bindings=bindings,
        max_clip_sec=float(body.max_clip_sec),
        dry_run=bool(body.dry_run),
    )
    return {"tenant_id": "malibu_road", "component": "avn", "job": report}
