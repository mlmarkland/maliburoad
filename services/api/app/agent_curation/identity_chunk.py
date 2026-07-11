"""Chunked identity expand for Lambda (sync work per invoke, async chain).

Each chunk processes a bounded number of film samples so a single invocation
stays under Lambda timeout (300s). Next chunk is self-invoked with
InvocationType=Event — no background threads that die after API response.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ~8 frames * (ffmpeg seek + DetectFaces + Search) fits comfortably under 300s
DEFAULT_CHUNK_SAMPLES = 8
JOB_S3_PREFIX = os.environ.get(
    "AGENT_CURATION_JOB_PREFIX", "fan/agent-curation/jobs/"
)
PREVIEW_S3_PREFIX = os.environ.get(
    "AGENT_CURATION_PREVIEW_PREFIX", "fan/char-ref-preview/"
)
BUCKET_DEFAULT = os.environ.get(
    "AGENT_CURATION_FLAGS_BUCKET", "maliburoad-creatives-source-371397508650"
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _s3():
    import boto3

    return boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def _job_key(job_id: str) -> str:
    return f"{JOB_S3_PREFIX}{job_id}.json"


def load_job(job_id: str) -> dict[str, Any] | None:
    from app.agent_curation.paths import in_lambda, repo_root

    # local first
    root = repo_root()
    if root:
        p = root / "infra" / "green" / "AGENT-CURATION-JOBS" / f"{job_id}.json"
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    if in_lambda() or os.environ.get("AGENT_CURATION_JOB_S3"):
        try:
            raw = _s3().get_object(Bucket=BUCKET_DEFAULT, Key=_job_key(job_id))["Body"].read()
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return None
    return None


def save_job(job: dict[str, Any]) -> None:
    from app.agent_curation.paths import in_lambda, repo_root

    job_id = job["job_id"]
    body = json.dumps(job, indent=2, default=str) + "\n"
    root = repo_root()
    if root:
        d = root / "infra" / "green" / "AGENT-CURATION-JOBS"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{job_id}.json").write_text(body, encoding="utf-8")
    if in_lambda() or os.environ.get("AGENT_CURATION_JOB_S3"):
        try:
            _s3().put_object(
                Bucket=BUCKET_DEFAULT,
                Key=_job_key(job_id),
                Body=body.encode("utf-8"),
                ContentType="application/json",
            )
        except Exception as exc:
            logger.warning("job S3 write failed: %s", exc)


def _sync_preview_to_s3(preview_dir: Path) -> int:
    """Upload new/changed JPGs + index to S3 preview prefix."""
    if not preview_dir.exists():
        return 0
    n = 0
    s3 = _s3()
    for path in preview_dir.iterdir():
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".jpg", ".jpeg", ".json", ".md"}:
            continue
        key = f"{PREVIEW_S3_PREFIX}{path.name}"
        try:
            s3.upload_file(str(path), BUCKET_DEFAULT, key)
            n += 1
        except Exception as exc:
            logger.warning("upload %s: %s", path.name, exc)
    return n


def _pull_seeds_from_s3(preview_dir: Path) -> int:
    """If Lambda /tmp preview is empty, pull seed JPGs from S3."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    local = list(preview_dir.glob("*-Reference*.jpg")) + list(
        preview_dir.glob("*-Reference*.jpeg")
    )
    if len(local) >= 4:
        return 0
    s3 = _s3()
    n = 0
    token = None
    while True:
        kw: dict[str, Any] = {
            "Bucket": BUCKET_DEFAULT,
            "Prefix": PREVIEW_S3_PREFIX,
            "MaxKeys": 200,
        }
        if token:
            kw["ContinuationToken"] = token
        resp = s3.list_objects_v2(**kw)
        for obj in resp.get("Contents") or []:
            key = obj["Key"]
            name = key.rsplit("/", 1)[-1]
            if not name.lower().endswith((".jpg", ".jpeg")):
                continue
            if name.startswith("_"):
                continue
            dest = preview_dir / name
            if dest.exists():
                continue
            try:
                s3.download_file(BUCKET_DEFAULT, key, str(dest))
                n += 1
            except Exception:
                continue
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")
    return n


def _async_next_chunk(payload: dict[str, Any]) -> None:
    fn = os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    if not fn:
        # Local: process next chunk inline in a short chain (bounded)
        process_identity_chunk(payload)
        return
    import boto3

    body = dict(payload)
    body["maliburoad_action"] = "identity_expand_chunk"
    boto3.client("lambda", region_name=os.environ.get("AWS_REGION", "us-east-1")).invoke(
        FunctionName=fn,
        InvocationType="Event",
        Payload=json.dumps(body).encode("utf-8"),
    )


def start_chunked_identity_job(
    *,
    job_id: str,
    soft_max: int = 12,
    threshold: float = 96.0,
    film_samples: int = 200,
    scan_film: bool = True,
    scan_thumbs: bool = True,
    reset_collection: bool = False,
    slugs: list[str] | None = None,
    chunk_samples: int = DEFAULT_CHUNK_SAMPLES,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Create job state and fire first chunk (async on Lambda)."""
    job = {
        "job_id": job_id,
        "status": "queued",
        "mode": "identity_expand_chunked",
        "created_at": _now(),
        "message": "queued first chunk",
        "params": {
            "soft_max": soft_max,
            "threshold": threshold,
            "film_samples": film_samples,
            "scan_film": scan_film,
            "scan_thumbs": scan_thumbs,
            "reset_collection": reset_collection,
            "slugs": slugs,
            "chunk_samples": chunk_samples,
            "dry_run": dry_run,
        },
        "sample_offset": 0,
        "chunks_done": 0,
        "frames_accepted_total": 0,
    }
    save_job(job)
    payload = {
        "job_id": job_id,
        "sample_offset": 0,
        "phase": "enroll",  # first chunk: enroll + optional first film slice
    }
    _async_next_chunk(payload)
    return job


def process_identity_chunk(event: dict[str, Any]) -> dict[str, Any]:
    """Worker entry — one enroll phase or one film sample slice per call."""
    from app.agent_curation.identity_expand import (
        COLLECTION_ID,
        expand_full_film,
        expand_scene_thumbs,
        re_enroll_from_preview,
        run_identity_expand,
    )
    from app.agent_curation.job_lock import LOCK_NAME_IDENTITY, release, try_acquire
    from app.agent_curation.paths import char_ref_preview_dir, in_lambda

    job_id = str(event.get("job_id") or "")
    if not job_id:
        return {"ok": False, "error": "job_id required"}

    job = load_job(job_id) or {
        "job_id": job_id,
        "status": "running",
        "params": {},
        "sample_offset": 0,
        "chunks_done": 0,
        "frames_accepted_total": 0,
    }
    params = job.get("params") or {}
    soft_max = int(params.get("soft_max") or 12)
    threshold = float(params.get("threshold") or 96.0)
    film_samples = int(params.get("film_samples") or 200)
    chunk_samples = int(params.get("chunk_samples") or DEFAULT_CHUNK_SAMPLES)
    scan_film = bool(params.get("scan_film", True))
    scan_thumbs = bool(params.get("scan_thumbs", True))
    dry_run = bool(params.get("dry_run") or event.get("dry_run"))
    slugs = params.get("slugs")
    if isinstance(slugs, str):
        slugs = [s.strip() for s in slugs.split(",") if s.strip()]

    ok_lock, existing = try_acquire(
        LOCK_NAME_IDENTITY,
        job_id=job_id,
        ttl_sec=3600,
        meta={"chunk": True},
    )
    if not ok_lock:
        job["status"] = "blocked"
        job["message"] = f"lock held by {existing}"
        job["error"] = "lock_busy"
        save_job(job)
        return {"ok": False, "error": "lock_busy", "existing": existing}

    job["status"] = "running"
    job["started_at"] = job.get("started_at") or _now()
    job["message"] = f"chunk offset={event.get('sample_offset', 0)} phase={event.get('phase')}"
    save_job(job)

    preview = char_ref_preview_dir()
    preview.mkdir(parents=True, exist_ok=True)
    if in_lambda():
        try:
            job["seeds_pulled"] = _pull_seeds_from_s3(preview)
        except Exception as exc:
            job["seeds_pull_error"] = str(exc)

    try:
        phase = (event.get("phase") or "film").strip().lower()
        sample_offset = int(event.get("sample_offset") or job.get("sample_offset") or 0)

        if dry_run:
            # Enroll hygiene only — no film/thumbs writes that thrash soft max
            re = re_enroll_from_preview(
                preview,
                reset_collection=False,
                slugs=list(slugs) if slugs else None,
            )
            job["status"] = "completed"
            job["message"] = "dry_run re_enroll only"
            job["result_summary"] = {"dry_run": True, "re_enroll": re}
            job["finished_at"] = _now()
            save_job(job)
            release(LOCK_NAME_IDENTITY, job_id=job_id)
            return {"ok": True, "job": job}

        if phase == "enroll":
            # Full enroll + optional thumbs on first chunk; film starts next
            result = run_identity_expand(
                preview_dir=preview,
                soft_max=soft_max,
                threshold=threshold,
                film_samples=film_samples,
                scan_film=False,  # film is chunked separately
                scan_thumbs=scan_thumbs and not dry_run,
                reset_collection=bool(params.get("reset_collection")),
                slugs=list(slugs) if slugs else None,
            )
            job["enroll_summary"] = {
                "counts": result.get("counts"),
                "total_singles": result.get("total_singles"),
                "enrolled_slugs": (result.get("enroll") or {}).get("enrolled_slugs"),
                "cast_without_seeds": result.get("cast_without_seeds"),
            }
            job["chunks_done"] = int(job.get("chunks_done") or 0) + 1
            if in_lambda():
                job["s3_uploaded"] = _sync_preview_to_s3(preview)

            if scan_film:
                job["sample_offset"] = 0
                job["message"] = "enroll done; scheduling film chunks"
                save_job(job)
                _async_next_chunk(
                    {
                        "job_id": job_id,
                        "sample_offset": 0,
                        "phase": "film",
                    }
                )
                return {"ok": True, "phase": "enroll", "next": "film"}

            job["status"] = "completed"
            job["message"] = "OK (enroll+thumbs, no film)"
            job["finished_at"] = _now()
            job["result_summary"] = job.get("enroll_summary")
            save_job(job)
            release(LOCK_NAME_IDENTITY, job_id=job_id)
            return {"ok": True, "job": job}

        # phase == film
        from app.agent_curation.identity_expand import (
            BUCKET_DEFAULT as FILM_BUCKET,
            SOURCE_KEY_DEFAULT,
            ensure_collection,
            load_seed_paths,
            slug_from_filename,
        )

        ensure_collection(COLLECTION_ID, reset=False)
        # Rebuild in-memory singles counts from disk
        singles: dict[str, list] = {}
        hashes: dict[str, list] = {}
        times: dict[str, list] = {}
        md5s: dict[str, set] = {}
        distinctions: list = []
        for path in preview.iterdir():
            if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg"}:
                continue
            if "Distinction" in path.name:
                distinctions.append({"path": path.name})
                continue
            slug = slug_from_filename(path.name)
            if not slug or slug.startswith("dual-"):
                continue
            singles.setdefault(slug, []).append({"path": path.name})
            hashes.setdefault(slug, [])
            times.setdefault(slug, [])
            md5s.setdefault(slug, set())

        enrolled = sorted(singles.keys())
        if not enrolled:
            seeds = load_seed_paths(preview)
            enrolled = sorted(seeds.keys())

        film = expand_full_film(
            preview_dir=preview,
            enrolled_slugs=enrolled,
            singles=singles,
            hashes=hashes,
            times=times,
            md5s=md5s,
            distinctions=distinctions,
            collection_id=COLLECTION_ID,
            threshold=threshold,
            soft_max=soft_max,
            min_seconds=25.0,
            samples=film_samples,
            bucket=FILM_BUCKET,
            source_key=SOURCE_KEY_DEFAULT,
            sample_offset=sample_offset,
            max_samples_this_run=chunk_samples,
        )
        job["last_film_chunk"] = {
            k: v for k, v in film.items() if k != "ffmpeg"
        }
        job["frames_accepted_total"] = int(job.get("frames_accepted_total") or 0) + int(
            film.get("frames_accepted") or 0
        )
        job["chunks_done"] = int(job.get("chunks_done") or 0) + 1
        job["sample_offset"] = film.get("next_offset", sample_offset + chunk_samples)
        if in_lambda():
            job["s3_uploaded"] = _sync_preview_to_s3(preview)

        done = bool(film.get("done")) or film.get("error") == "ffmpeg_not_found"
        if film.get("error"):
            job["film_error"] = film.get("error")

        if not done and scan_film:
            job["message"] = (
                f"film chunk ok offset→{job['sample_offset']} "
                f"accepted={job['frames_accepted_total']}"
            )
            save_job(job)
            # release lock briefly so TTL refresh on next acquire
            release(LOCK_NAME_IDENTITY, job_id=job_id)
            _async_next_chunk(
                {
                    "job_id": job_id,
                    "sample_offset": job["sample_offset"],
                    "phase": "film",
                }
            )
            return {"ok": True, "phase": "film", "next_offset": job["sample_offset"]}

        job["status"] = "completed" if not film.get("error") else "failed"
        job["message"] = "OK" if not film.get("error") else str(film.get("error"))
        job["finished_at"] = _now()
        job["result_summary"] = {
            "enroll": job.get("enroll_summary"),
            "frames_accepted_total": job.get("frames_accepted_total"),
            "chunks_done": job.get("chunks_done"),
            "film_error": job.get("film_error"),
            "counts": {s: len(v) for s, v in singles.items()},
        }
        # write index
        try:
            idx = preview / "IDENTITY-EXPAND-INDEX.json"
            idx.write_text(
                json.dumps(
                    {
                        "job_id": job_id,
                        "finished_at": job["finished_at"],
                        **(job.get("result_summary") or {}),
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            if in_lambda():
                _sync_preview_to_s3(preview)
        except Exception:
            pass
        save_job(job)
        release(LOCK_NAME_IDENTITY, job_id=job_id)
        return {"ok": True, "job": job}

    except Exception as exc:
        logger.exception("identity chunk failed job=%s", job_id)
        job["status"] = "failed"
        job["error"] = str(exc)
        job["message"] = str(exc)
        job["finished_at"] = _now()
        save_job(job)
        release(LOCK_NAME_IDENTITY, job_id=job_id)
        return {"ok": False, "error": str(exc)}
