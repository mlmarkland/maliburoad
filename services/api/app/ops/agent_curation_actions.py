"""Ops push-button actions for agent curation + identity expand.

Long jobs run in a background thread; status is polled from a local/S3-friendly JSON file.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ops/catalog/agent-curation", tags=["ops-agent-curation"])

# Secondary cast wave (Principal 2026-07-11) — process-of-elimination expand targets
SECONDARY_CAST_SLUGS = (
    "paul-garcon",
    "old-wise",
    "william-billy",
    "labianca",
    "robert-malark",
    "deborah-eisner",
    "houston-sloan",
    "harold-gern",
)

_jobs_lock = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}


def _status_path() -> Path:
    try:
        from app.agent_curation.paths import repo_root

        root = repo_root()
        if root:
            p = root / "infra" / "green" / "AGENT-CURATION-JOBS"
            p.mkdir(parents=True, exist_ok=True)
            return p
    except Exception:
        pass
    p = Path("/tmp/agent-curation-jobs")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _write_job(job: dict[str, Any]) -> None:
    with _jobs_lock:
        _jobs[job["job_id"]] = job
    path = _status_path() / f"{job['job_id']}.json"
    try:
        path.write_text(json.dumps(job, indent=2, default=str) + "\n", encoding="utf-8")
    except OSError as exc:
        logger.warning("job status write failed: %s", exc)


def _read_job(job_id: str) -> dict[str, Any] | None:
    with _jobs_lock:
        if job_id in _jobs:
            return dict(_jobs[job_id])
    path = _status_path() / f"{job_id}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
    return None


class AgentCurationRunBody(BaseModel):
    """Push-button job request."""

    mode: str = Field(
        ...,
        description=(
            "full_curation | identity_expand | identity_subset | identity_secondary | "
            "character_refs | dry_run_curation"
        ),
    )
    slugs: list[str] | None = None
    soft_max: int = 12
    threshold: float = 96.0
    film_samples: int = 200
    scan_film: bool = True
    scan_thumbs: bool = True
    dry_run: bool = False
    reset_collection: bool = False
    web_bootstrap: bool = False  # OFF — film-only default; never for secondary cast


def _run_job(job_id: str, body: AgentCurationRunBody) -> None:
    job = _read_job(job_id) or {"job_id": job_id}
    job["status"] = "running"
    job["started_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    job["message"] = f"Running mode={body.mode}"
    _write_job(job)
    try:
        result: dict[str, Any]
        mode = (body.mode or "").strip().lower()

        if mode in {"full_curation", "dry_run_curation"}:
            from app.agent_curation.run import run_curation

            result = run_curation(
                dry_run=body.dry_run or mode == "dry_run_curation",
                force_no_publish=False,
            )
            job["result_summary"] = {
                "agents": [a.get("agent") for a in (result.get("agents") or [])],
                "field_writes_total": result.get("field_writes_total"),
                "identity_expand": result.get("identity_expand"),
                "publish": result.get("publish"),
            }

        elif mode in {"identity_secondary", "identity_film_unknown"}:
            # Film-only parallel timeline harvest → generic Film-Unknown-* names (Principal renames)
            # NEVER web images.
            import subprocess
            import sys
            from app.agent_curation.paths import repo_root

            root = repo_root()
            if not root:
                raise RuntimeError("repo_root required for film-unknown parallel scan")
            script = root / "scripts" / "run-film-unknown-parallel.py"
            env = dict(os.environ)
            # inherit AWS creds from Lambda/local assume-role
            proc = subprocess.run(
                [sys.executable, str(script)],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=3600,
            )
            out = (proc.stdout or "")[-4000:]
            err = (proc.stderr or "")[-2000:]
            idx = root / "infra" / "green" / "char-ref-preview" / "IDENTITY-FILM-UNKNOWN-PARALLEL.json"
            summary = {}
            if idx.exists():
                summary = json.loads(idx.read_text(encoding="utf-8"))
            job["result_summary"] = {
                "mode": "parallel_film_unknown_generic",
                "exit_code": proc.returncode,
                "clusters_written": summary.get("clusters_written"),
                "faces_harvested": summary.get("faces_harvested"),
                "stdout_tail": out,
                "stderr_tail": err,
            }
            if proc.returncode != 0:
                raise RuntimeError(f"film-unknown parallel failed rc={proc.returncode}: {err or out}")

        elif mode in {"identity_expand", "identity_subset"}:
            from app.agent_curation.identity_expand import run_identity_expand
            from app.agent_curation.paths import char_ref_preview_dir

            if mode == "identity_subset":
                slugs = list(body.slugs or [])
                if not slugs:
                    raise ValueError("identity_subset requires slugs")
            else:
                slugs = list(body.slugs) if body.slugs else None

            # Web bootstrap ONLY for explicit identity_expand when flag set —
            # never for secondary cast wave (Principal: film-only).
            if body.web_bootstrap and mode == "identity_expand" and slugs:
                try:
                    from app.agent_curation.identity_web_bootstrap import bootstrap_missing_seeds

                    boot = bootstrap_missing_seeds(
                        slugs=slugs,
                        preview_dir=char_ref_preview_dir(),
                    )
                    job["web_bootstrap"] = boot
                except Exception as exc:
                    job["web_bootstrap_error"] = str(exc)

            result = run_identity_expand(
                preview_dir=char_ref_preview_dir(),
                soft_max=body.soft_max,
                threshold=body.threshold,
                film_samples=body.film_samples,
                scan_film=body.scan_film and not body.dry_run,
                scan_thumbs=body.scan_thumbs,
                reset_collection=body.reset_collection,
                slugs=slugs,
            )
            job["result_summary"] = {
                "counts": result.get("counts"),
                "total_singles": result.get("total_singles"),
                "distinction_count": result.get("distinction_count"),
                "cast_without_seeds": result.get("cast_without_seeds"),
                "enrolled_slugs": (result.get("enroll") or {}).get("enrolled_slugs"),
                "index_path": result.get("index_path"),
            }

        elif mode == "character_refs":
            from app.agent_curation.character_ref_agent import PROOF_CHARACTERS, run_character_ref_agent

            names = body.slugs or list(PROOF_CHARACTERS)
            # slugs may be display names or slug-like — character_ref_agent wants names
            result = run_character_ref_agent(
                character_names=list(names),
                dry_run=body.dry_run,
                samples_per_scene=3,
                execute_tier_b=not body.dry_run,
                prefer_web_actor_images=True,
            )
            job["result_summary"] = result.get("summary") or result

        elif mode == "import_cast_bible":
            from app.ops.characters import import_cast_bible

            result = import_cast_bible(replace=True)
            job["result_summary"] = result

        else:
            raise ValueError(f"Unknown mode: {body.mode}")

        job["status"] = "completed"
        job["message"] = "OK"
        job["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception as exc:
        logger.exception("agent curation job %s failed", job_id)
        job["status"] = "failed"
        job["error"] = str(exc)
        job["message"] = str(exc)
        job["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _write_job(job)


@router.get("/flags")
def get_agent_curation_flags() -> dict[str, Any]:
    from app.agent_curation.flags import load_flags

    return {"flags": load_flags(), "secondary_cast_slugs": list(SECONDARY_CAST_SLUGS)}


@router.get("/status/{job_id}")
def get_job_status(job_id: str) -> dict[str, Any]:
    job = _read_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@router.get("/jobs")
def list_recent_jobs(limit: int = 20) -> dict[str, Any]:
    path = _status_path()
    files = sorted(path.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    jobs = []
    for f in files:
        try:
            jobs.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue
    return {"jobs": jobs}


@router.post("/run")
def start_agent_curation_run(body: AgentCurationRunBody) -> dict[str, Any]:
    """Start a background agentic job (push-button). Poll GET /status/{job_id}."""
    job_id = uuid.uuid4().hex[:12]
    job = {
        "job_id": job_id,
        "status": "queued",
        "mode": body.mode,
        "params": body.model_dump(),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "message": "queued",
    }
    _write_job(job)
    t = threading.Thread(target=_run_job, args=(job_id, body), daemon=True)
    t.start()
    return {
        "job_id": job_id,
        "status": "queued",
        "poll": f"/ops/catalog/agent-curation/status/{job_id}",
        "mode": body.mode,
    }


@router.get("/char-ref-index")
def get_char_ref_index() -> dict[str, Any]:
    """Summarize local char-ref-preview singles + distinction counts."""
    from app.agent_curation.paths import char_ref_preview_dir

    preview = char_ref_preview_dir()
    if not preview.exists():
        return {"preview_dir": str(preview), "counts": {}, "distinction": 0}
    counts: dict[str, int] = {}
    distinction = 0
    for p in preview.iterdir():
        if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg"}:
            continue
        n = p.name
        if "Distinction" in n or "distinction" in n:
            distinction += 1
            continue
        if "-Reference" in n:
            prefix = n.split("-Reference")[0]
            counts[prefix] = counts.get(prefix, 0) + 1
    return {
        "preview_dir": str(preview),
        "counts": counts,
        "distinction": distinction,
        "total_singles": sum(counts.values()),
    }
