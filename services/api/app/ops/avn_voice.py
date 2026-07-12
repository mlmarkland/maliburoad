"""Ops + operator-facing AVN voice identity job routes (cloud, no local install)."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Depends, Query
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


class PresenceCorrectIn(BaseModel):
    character: str = Field(..., min_length=1)
    modalities: list[str] = Field(default_factory=list)
    action: str = Field(default="set", pattern=r"^(set|clear|remove)$")


class VersionProposalIn(BaseModel):
    brief: str | None = None
    max_scenes: int = Field(default=24, ge=1, le=80)


class VersionDecideIn(BaseModel):
    decision: str = Field(..., pattern=r"^(approve|reject)$")
    note: str | None = Field(default=None, max_length=800)
    brief: str | None = None
    max_scenes: int = Field(default=24, ge=1, le=80)
    # Optional full proposal body from client; if omitted, server rebuilds
    proposal: dict[str, Any] | None = None


@router.get("/status")
def avn_film_health(
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Film health strip — bind rate, enrolls, last voice job, last enrich. No S3 paths."""
    from app.ops.avn_desk import build_avn_status

    return build_avn_status()


@router.get("/presence")
def avn_presence_batch(
    ids: str = Query(
        ...,
        description="Comma-separated scene ids, e.g. scene-054,scene-002",
    ),
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Per-scene face / voice / both presence for movie desk."""
    from app.ops.avn_desk import SWARM_COPY, build_presence_for_ids

    scene_ids = [p.strip() for p in ids.split(",") if p.strip()][:40]
    by_id = build_presence_for_ids(scene_ids)
    return {
        "tenant_id": "malibu_road",
        "component": "avn",
        "swarm": SWARM_COPY,
        "count": len(by_id),
        "scenes": by_id,
    }


@router.get("/presence/{scene_id}")
def avn_presence_one(
    scene_id: str,
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    from app.ops.avn_desk import SWARM_COPY, build_presence_for_ids

    by_id = build_presence_for_ids([scene_id])
    presence = by_id.get(scene_id) or {
        "scene_id": scene_id,
        "face": [],
        "voice": [],
        "both": [],
        "lines": [],
        "summary": "No face/voice tags yet",
        "has_face": False,
        "has_voice": False,
    }
    return {
        "tenant_id": "malibu_road",
        "component": "avn",
        "swarm": SWARM_COPY,
        "presence": presence,
    }


@router.post("/presence/{scene_id}/correct")
def avn_presence_correct(
    scene_id: str,
    body: PresenceCorrectIn,
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Studio HITL: set/clear face and/or voice presence for a character on a scene."""
    from fastapi import HTTPException

    from app.ops.avn_desk import apply_presence_correction

    try:
        return apply_presence_correction(
            scene_id,
            character=body.character,
            modalities=list(body.modalities or []),
            action=body.action,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/versions/proposal")
def avn_version_proposal(
    max_scenes: int = Query(24, ge=1, le=80),
    brief: str | None = Query(None, max_length=400),
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Version rail v0 — cut list from AVN presence density."""
    from app.ops.avn_desk import build_version_proposal_v0

    return build_version_proposal_v0(max_scenes=max_scenes, brief=brief)


@router.post("/versions/proposal")
def avn_version_proposal_post(
    body: VersionProposalIn | None = None,
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    from app.ops.avn_desk import build_version_proposal_v0

    body = body or VersionProposalIn()
    return build_version_proposal_v0(
        max_scenes=int(body.max_scenes),
        brief=body.brief,
    )


@router.post("/versions/proposal/decide")
def avn_version_decide(
    body: VersionDecideIn,
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """HITL approve/reject version proposal — Version rail v1."""
    from fastapi import HTTPException

    from app.ops.avn_desk import decide_version_proposal

    try:
        return decide_version_proposal(
            decision=body.decision,
            note=body.note,
            proposal=body.proposal,
            max_scenes=int(body.max_scenes),
            brief=body.brief,
            publish_s3=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/galaxy/emit")
def avn_galaxy_emit(
    _auth: None = Depends(require_operator_token),
) -> dict[str, Any]:
    """Re-emit AVN evidence edges from catalog presence → Galaxy S3 pointer."""
    from app.ops.avn_galaxy import emit_galaxy_edges

    return emit_galaxy_edges(publish_s3=True)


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
