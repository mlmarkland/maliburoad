"""AVN desk helpers: film health + per-scene face/voice presence.

Product framing: the agent swarm uses full AVN context (audio, visual,
narrative) to self-improve; humans inspect and correct — not primary operators.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

BUCKET = os.environ.get(
    "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
)

S3_KEYS = {
    "bindings": "fan/agent-curation/identity-bindings.json",
    "voice_bank": "fan/agent-curation/voice-bank.json",
    "voice_job": "fan/agent-curation/voice-identity-job.json",
    "voice_by_scene": "fan/agent-curation/voice-by-scene.json",
    "enrich": "fan/agent-curation/scene-tag-enrich.json",
}

SWARM_COPY = (
    "Agent swarm uses audio, visual, and narrative context to self-improve "
    "(voice, faces/character refs, dialogue/subtitles, scene meaning). "
    "Humans inspect and correct — they are not the primary operators."
)


def _green_local(name: str) -> Path:
    # Prefer Lambda package /var/task/data, then repo infra/green
    here = Path(__file__).resolve()
    candidates = [
        Path("/var/task/data") / name,
        here.parents[2] / "data" / name,  # services/api/data when running from source
        here.parents[3] / "infra" / "green" / name,
        here.parents[4] / "infra" / "green" / name if len(here.parents) > 4 else Path(),
        Path(r"C:\dev\maliburoad\infra\green") / name,
    ]
    for p in candidates:
        if p and p.is_file():
            return p
    return candidates[0]


def _s3_json(bucket: str, key: str) -> dict[str, Any] | None:
    try:
        import boto3

        obj = boto3.client("s3").get_object(Bucket=bucket, Key=key)
        return json.loads(obj["Body"].read().decode("utf-8"))
    except Exception as exc:
        logger.debug("s3 get %s/%s: %s", bucket, key, exc)
        return None


def _load_json(s3_key: str, local_name: str) -> dict[str, Any]:
    data = _s3_json(BUCKET, s3_key)
    if isinstance(data, dict):
        return data
    path = _green_local(local_name)
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _scene_index(catalog: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not catalog:
        return {}
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    out: dict[str, dict[str, Any]] = {}
    for s in scenes:
        sid = str(s.get("id") or "")
        if sid:
            out[sid] = s
    return out


def presence_from_evidence(
    scene_id: str,
    *,
    character_evidence: dict[str, Any] | None = None,
    characters: list[str] | None = None,
    voice_names: list[str] | None = None,
) -> dict[str, Any]:
    """Split characters into face / voice / both from evidence sources."""
    face: list[str] = []
    voice: list[str] = []
    both: list[str] = []
    evidence = character_evidence or {}
    seen: set[str] = set()

    for name, sources in evidence.items():
        n = str(name).strip()
        if not n:
            continue
        seen.add(n)
        srcs = sources if isinstance(sources, list) else [sources]
        src_set = {str(s) for s in srcs}
        has_f = "face_match" in src_set
        has_v = "voice_match" in src_set
        if has_f and has_v:
            both.append(n)
        elif has_f:
            face.append(n)
        elif has_v:
            voice.append(n)

    # voice_by_scene fallback for names missing evidence
    for n in voice_names or []:
        n = str(n).strip()
        if not n or n in seen:
            continue
        voice.append(n)
        seen.add(n)

    # bare character list without evidence → unknown modality (omit from face/voice)
    _ = characters

    lines: list[str] = []
    for n in both:
        lines.append(f"{n} - face + voice")
    for n in face:
        lines.append(f"{n} - face")
    for n in voice:
        lines.append(f"{n} - voice")

    summary_bits: list[str] = []
    for n in both:
        summary_bits.append(f"{_short(n)} face+voice")
    for n in face:
        summary_bits.append(f"{_short(n)} face")
    for n in voice:
        summary_bits.append(f"{_short(n)} voice")
    summary = " | ".join(summary_bits) if summary_bits else "No face/voice tags yet"

    return {
        "scene_id": scene_id,
        "face": face,
        "voice": voice,
        "both": both,
        "lines": lines,
        "summary": summary,
        "has_face": bool(face or both),
        "has_voice": bool(voice or both),
    }


def _short(name: str) -> str:
    parts = name.split()
    return parts[0] if parts else name


def build_presence_for_ids(
    scene_ids: list[str],
    *,
    catalog: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    if catalog is None:
        try:
            from app.ops.catalog import load_mutable_catalog

            catalog = load_mutable_catalog()
        except Exception as exc:
            logger.warning("catalog load for presence: %s", exc)
            catalog = None

    idx = _scene_index(catalog)
    vbs = _load_json(S3_KEYS["voice_by_scene"], "LATEST-VOICE-BY-SCENE.json")
    by_scene = vbs.get("by_scene") if isinstance(vbs.get("by_scene"), dict) else {}
    # enrich snapshot may only have scene_054 showcase
    enrich = _load_json(S3_KEYS["enrich"], "LATEST-SCENE-TAG-ENRICH.json")

    out: dict[str, dict[str, Any]] = {}
    for raw in scene_ids:
        sid = str(raw or "").strip()
        if not sid:
            continue
        scene = idx.get(sid) or {}
        meta = scene.get("metadata") or {}
        evidence = meta.get("character_evidence")
        chars = meta.get("characters") or scene.get("characters")

        # Showcase / enrich pointer for scene-054 when catalog lag
        if not evidence and sid in ("scene-054", "scene_054"):
            snap = enrich.get("scene_054") or enrich.get("scene-054") or {}
            if isinstance(snap, dict):
                evidence = snap.get("character_evidence")
                chars = chars or snap.get("characters")

        voice_names = by_scene.get(sid) or by_scene.get(sid.replace("_", "-")) or []
        out[sid] = presence_from_evidence(
            sid,
            character_evidence=evidence if isinstance(evidence, dict) else None,
            characters=list(chars) if isinstance(chars, list) else None,
            voice_names=list(voice_names) if isinstance(voice_names, list) else None,
        )
    return out


def apply_presence_correction(
    scene_id: str,
    *,
    character: str,
    modalities: list[str],
    action: str = "set",
) -> dict[str, Any]:
    """HITL: set/clear face_match / voice_match for one character on a scene.

    Writes catalog metadata.character_evidence + characters list; publishes catalog.
    """
    from app.ops.catalog import _find_asset, load_mutable_catalog, publish_catalog

    name = (character or "").strip()
    if not name:
        raise ValueError("character required")
    mods: list[str] = []
    for m in modalities or []:
        m = str(m).strip().lower()
        if m in ("face", "face_match"):
            mods.append("face_match")
        elif m in ("voice", "voice_match"):
            mods.append("voice_match")
        elif m in ("both", "face+voice"):
            mods.extend(["face_match", "voice_match"])
    mods = list(dict.fromkeys(mods))
    if not mods and action != "clear":
        raise ValueError("modalities required (face, voice, or both)")

    catalog = load_mutable_catalog()
    collection, index, asset = _find_asset(catalog, scene_id)
    if not asset or collection != "scenes":
        raise ValueError(f"Unknown scene_id: {scene_id}")

    meta = asset.setdefault("metadata", {})
    evidence = dict(meta.get("character_evidence") or {})
    act = (action or "set").strip().lower()

    if act == "clear" or act == "remove":
        if name in evidence:
            del evidence[name]
        chars = [c for c in (meta.get("characters") or []) if c != name]
        meta["characters"] = chars
    else:
        # set modalities (replace for this character)
        evidence[name] = mods
        chars = list(meta.get("characters") or [])
        if name not in chars:
            chars.append(name)
        meta["characters"] = chars

    meta["character_evidence"] = evidence
    meta["enrichment_source"] = "avn_presence_hitl"
    meta["presence_corrected_at"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    catalog["assets"]["scenes"][index] = asset
    publish_catalog(catalog)

    presence = presence_from_evidence(
        scene_id,
        character_evidence=evidence,
        characters=meta.get("characters"),
    )
    return {
        "product": "makato",
        "component": "avn",
        "contract": "PresenceCorrect",
        "scene_id": scene_id,
        "character": name,
        "action": act,
        "modalities": mods if act == "set" else [],
        "presence": presence,
    }


def build_version_proposal_v0(
    *,
    catalog: dict[str, Any] | None = None,
    max_scenes: int = 24,
    brief: str | None = None,
) -> dict[str, Any]:
    """Version rail v0: agent cut-list from AVN presence density (not generative video).

    Selects scenes with face and/or voice evidence, prefers both, ordered by timeline.
    """
    if catalog is None:
        try:
            from app.ops.catalog import load_mutable_catalog

            catalog = load_mutable_catalog()
        except Exception:
            catalog = {"assets": {"scenes": []}}

    scenes = (catalog.get("assets") or {}).get("scenes") or []
    scored: list[dict[str, Any]] = []
    for sc in scenes:
        sid = str(sc.get("id") or "")
        if not sid:
            continue
        meta = sc.get("metadata") or {}
        evidence = meta.get("character_evidence") or {}
        if not isinstance(evidence, dict) or not evidence:
            continue
        face_n = 0
        voice_n = 0
        both_n = 0
        names: list[str] = []
        for name, srcs in evidence.items():
            src_set = {str(s) for s in (srcs if isinstance(srcs, list) else [srcs])}
            has_f = "face_match" in src_set
            has_v = "voice_match" in src_set
            if has_f and has_v:
                both_n += 1
            elif has_f:
                face_n += 1
            elif has_v:
                voice_n += 1
            if has_f or has_v:
                names.append(str(name))
        if not names:
            continue
        score = both_n * 3 + face_n * 2 + voice_n * 2
        scored.append(
            {
                "scene_id": sid,
                "title": sc.get("title") or sid,
                "start_tc": sc.get("start_tc"),
                "end_tc": sc.get("end_tc"),
                "duration_sec": sc.get("duration_sec"),
                "score": score,
                "characters": names,
                "face_count": face_n,
                "voice_count": voice_n,
                "both_count": both_n,
            }
        )

    scored.sort(
        key=lambda r: (
            -(r["score"]),
            r.get("start_tc") or "99",
            r["scene_id"],
        )
    )
    # Keep timeline order among top-N by score
    top = scored[: max(1, min(80, int(max_scenes)))]
    top.sort(key=lambda r: (r.get("start_tc") or "99", r["scene_id"]))

    brief_text = (brief or "").strip() or (
        "Audience cut: scenes with strongest face+voice AVN presence"
    )
    return {
        "product": "makato",
        "component": "avn",
        "contract": "VersionProposalV0",
        "version": "v0",
        "title": "AVN presence cut (v0)",
        "brief": brief_text,
        "scene_count": len(top),
        "scenes": top,
        "rationale": (
            "Selected by character_evidence density (both > face/voice alone). "
            "Not generative re-encode — cut list for swarm/editor HITL."
        ),
        "policy": "avn_version_rail_v0_presence_density",
    }


def decide_version_proposal(
    *,
    decision: str,
    note: str | None = None,
    proposal: dict[str, Any] | None = None,
    max_scenes: int = 24,
    brief: str | None = None,
    publish_s3: bool = True,
) -> dict[str, Any]:
    """HITL decide on a version proposal (approve|reject). Persists to green S3.

    Version rail v1: durable decision pointer — not generative re-encode.
    """
    from datetime import datetime, timezone

    act = (decision or "").strip().lower()
    if act not in ("approve", "reject"):
        raise ValueError("decision must be approve or reject")

    prop = proposal if isinstance(proposal, dict) and proposal.get("scenes") else None
    if prop is None:
        prop = build_version_proposal_v0(max_scenes=max_scenes, brief=brief)

    decided_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: dict[str, Any] = {
        **prop,
        "contract": "VersionProposalV1",
        "version": "v1",
        "decision": act,
        "decision_note": (note or "").strip() or None,
        "decided_at": decided_at,
        "status": "APPROVED" if act == "approve" else "REJECTED",
        "policy": "avn_version_rail_v1_hitl_decide",
    }

    if publish_s3:
        try:
            import boto3

            bucket = os.environ.get(
                "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
            )
            key = "fan/agent-curation/LATEST-VERSION-PROPOSAL.json"
            body = (json.dumps(out, indent=2) + "\n").encode("utf-8")
            s3 = boto3.client("s3")
            s3.put_object(
                Bucket=bucket,
                Key=key,
                Body=body,
                ContentType="application/json",
            )
            out["s3_uri"] = f"s3://{bucket}/{key}"
            # dual-write suite memory when IAM allows
            try:
                ops_bucket = "markland-corporate-ops-100002491542"
                ops_key = "ops/avn/versions/malibu_road/latest.json"
                s3.put_object(
                    Bucket=ops_bucket,
                    Key=ops_key,
                    Body=body,
                    ContentType="application/json",
                )
                out["corporate_ops_s3"] = f"s3://{ops_bucket}/{ops_key}"
            except Exception as exc:  # noqa: BLE001
                out["corporate_ops_note"] = f"skipped: {str(exc)[:120]}"
        except Exception as exc:  # noqa: BLE001
            out["publish_error"] = str(exc)[:200]

    return out


def build_avn_status(*, catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    bindings = _load_json(S3_KEYS["bindings"], "LATEST-IDENTITY-BINDINGS.json")
    bank = _load_json(S3_KEYS["voice_bank"], "LATEST-VOICE-BANK.json")
    job = _load_json(S3_KEYS["voice_job"], "LATEST-VOICE-IDENTITY-JOB.json")
    enrich = _load_json(S3_KEYS["enrich"], "LATEST-SCENE-TAG-ENRICH.json")

    enroll = bank.get("enroll_count")
    if enroll is None and isinstance(bank.get("enrollments"), list):
        enroll = len(bank["enrollments"])
    if enroll is None and isinstance(job.get("enroll_count"), int):
        enroll = job["enroll_count"]

    last_enrich = None
    if enrich:
        last_enrich = {
            "scenes_tagged": enrich.get("scenes_tagged"),
            "scenes_total": enrich.get("scenes_total"),
            "coverage": enrich.get("coverage"),
            "voice_names_added": enrich.get("voice_names_added"),
            "policy": enrich.get("policy") or enrich.get("mode"),
        }

    presence_054 = build_presence_for_ids(["scene-054"], catalog=catalog).get(
        "scene-054"
    )

    bind_rate = bindings.get("bind_rate")
    bind_pct = None
    if isinstance(bind_rate, (int, float)):
        bind_pct = round(float(bind_rate) * 100, 1)

    # Identity characters from voice bank enrollments (display names)
    characters: list[dict[str, Any]] = []
    for row in job.get("enrollments") or bank.get("enrollments") or []:
        if not isinstance(row, dict):
            continue
        cid = str(row.get("character_id") or row.get("id") or "").strip()
        if not cid:
            continue
        characters.append(
            {
                "id": cid,
                "display_name": cid.replace("-", " ").title(),
                "has_voice_enroll": True,
                "canonical_spk": row.get("canonical_spk"),
            }
        )

    missions = [
        {
            "modality": "A",
            "title": "Voice identity enroll",
            "status": job.get("status") or "unknown",
            "outcome": (
                f"{enroll} speakers enrolled"
                if enroll is not None
                else "No enroll count"
            ),
            "at": job.get("completed_at") or job.get("started_at"),
        },
        {
            "modality": "V+N",
            "title": "Scene tag enrich (face + voice + continuity)",
            "status": "COMPLETED" if last_enrich and last_enrich.get("scenes_tagged") else "unknown",
            "outcome": (
                f"{last_enrich.get('scenes_tagged')}/{last_enrich.get('scenes_total')} scenes tagged"
                if last_enrich
                else "No enrich report"
            )
            + (
                f"; voice names +{last_enrich.get('voice_names_added')}"
                if last_enrich and last_enrich.get("voice_names_added") is not None
                else ""
            ),
            "at": None,
        },
        {
            "modality": "A+V",
            "title": "Speaker bind (identity linker)",
            "status": "COMPLETED" if bind_rate is not None else "unknown",
            "outcome": (
                f"{bindings.get('speakers_bound')}/{bindings.get('speakers_total')} bound"
                f" ({bind_pct}%)"
                if bind_pct is not None
                else "No bind rate"
            ),
            "at": bindings.get("completed_at"),
        },
    ]

    return {
        "tenant_id": "malibu_road",
        "product": "makato",
        "component": "avn",
        "label": "Film health",
        "swarm": SWARM_COPY,
        "modalities": {
            "audio": True,
            "visual": True,
            "narrative": True,
        },
        "bind_rate": bind_rate,
        "bind_rate_pct": bind_pct,
        "speakers_bound": bindings.get("speakers_bound"),
        "speakers_total": bindings.get("speakers_total"),
        "speakers_enrolled": enroll,
        "voice_job_status": job.get("status") or "unknown",
        "voice_job_at": job.get("completed_at") or job.get("started_at"),
        "voice_self_check": job.get("match_smoke_all_hit"),
        "last_enrich": last_enrich,
        "example_scene": presence_054,
        "characters": characters,
        "missions": missions,
        "voice_by_scene_count": bindings.get("voice_by_scene_count")
        or (enrich.get("voice_names_added") if enrich else None),
        # D-light cockpit — Principal zero-AWS home strip
        "cockpit": {
            "demo_url": "https://marklandmakato.one/demo",
            "desk_url": "https://operator.marklandmakato.one/avn?tenant=malibu_road",
            "version_rail": "v1",
            "version_label": "AVN presence cut + HITL decide",
            "scene_054_summary": (presence_054 or {}).get("summary"),
            "public_demo": True,
            "dorothy_360": _load_dorothy_360_pointer(),
        },
        # Stage 2 proposals for Operator Missions (from last swarm verify if present)
        "swarm_proposals": _load_swarm_proposals(),
        "dorothy_360": _load_dorothy_360_pointer(),
    }


def _load_dorothy_360_pointer() -> dict[str, Any]:
    """C: multi-angle FILM bank pointer (honest — novel virtualization only if claimed)."""
    status = _load_json(
        "fan/agent-curation/LATEST-DOROTHY-360-STATUS.json",
        "LATEST-DOROTHY-360-STATUS.json",
    )
    if not isinstance(status, dict) or not status:
        return {
            "ref_count": 0,
            "virtualized_count": 0,
            "virtualized_360": False,
            "product_claim_ready": False,
            "bank_pointer": "infra/green/LATEST-DOROTHY-360-BANK.json",
            "notes": "bank not built",
        }
    return {
        "character": status.get("character") or "Dorothy Crowder",
        "ref_count": status.get("ref_count"),
        "virtualized_count": status.get("virtualized_count") or 0,
        "film_augment_count": status.get("film_augment_count") or 0,
        "virtualized_360": bool(status.get("virtualized_360")),
        "sphere_bins_covered": status.get("sphere_bins_covered"),
        "sphere_slots": status.get("sphere_slots") or 36,
        "bank_pointer": status.get("bank_pointer"),
        "product_claim": status.get("product_claim")
        or "multi-angle film bank — real crops only",
        "product_claim_ready": bool(status.get("product_claim_ready")),
        "updated_at": status.get("updated_at"),
        "notes": status.get("notes"),
    }


def _load_swarm_proposals() -> list[dict[str, Any]]:
    """Stage 2 proposals from LATEST-AVN-SWARM-VERIFY (S3 or local green)."""
    doc = _load_json(
        "fan/agent-curation/LATEST-AVN-SWARM-VERIFY.json",
        "LATEST-AVN-SWARM-VERIFY.json",
    )
    if not isinstance(doc, dict):
        return []
    props = doc.get("proposals")
    if not isinstance(props, list):
        return []
    out = []
    for p in props[:12]:
        if isinstance(p, dict):
            out.append(
                {
                    "id": p.get("id"),
                    "title": p.get("title"),
                    "detail": p.get("detail"),
                    "risk_tier": p.get("risk_tier"),
                    "auto_act_class": p.get("auto_act_class"),
                }
            )
    # attach last act for missions pane
    if doc.get("act_result"):
        out.append(
            {
                "id": "last_auto_act",
                "title": f"Last auto-act: {doc.get('act')}",
                "detail": str(
                    (doc.get("act_result") or {}).get("detail")
                    or (doc.get("act_result") or {}).get("status")
                ),
                "risk_tier": "reversible_batch",
                "auto_act_class": doc.get("act"),
                "status": (doc.get("act_result") or {}).get("status"),
            }
        )
    return out
