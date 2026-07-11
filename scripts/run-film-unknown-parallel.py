#!/usr/bin/env python3
"""Parallel film-only unknown-face harvest → generic descriptive ref names.

Principal: film source only, no web. Sub-workers scan separate timeline slices.
Output: Film-Unknown-{Gender}-{Trait}-C{cluster}-ReferenceNN.jpg
Principal renames to cast names later.

Known faces (excluded): seeds already in char-ref-preview for main four + Paul + Old Wise.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
STAGING = PREVIEW / "_film_unknown_staging"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE = "fan/film/source/MalibuRoad_MotionPicture.mp4"
KNOWN_COLLECTION = "maliburoad-film-known-v1"
UNKNOWN_COLLECTION = "maliburoad-film-unknown-v1"
KNOWN_THRESH = 94.0
CLUSTER_THRESH = 90.0
SEGMENTS = 4
SAMPLES_PER_SEG = 70  # ~280 total
SOFT_MAX_PER_CLUSTER = 10
MIN_CLUSTER_HITS = 3


def _creds_from_env() -> dict:
    return {
        "AWS_ACCESS_KEY_ID": os.environ.get("AWS_ACCESS_KEY_ID", ""),
        "AWS_SECRET_ACCESS_KEY": os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
        "AWS_SESSION_TOKEN": os.environ.get("AWS_SESSION_TOKEN", ""),
        "AWS_DEFAULT_REGION": os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
    }


def _apply_creds(creds: dict) -> None:
    for k, v in creds.items():
        if v:
            os.environ[k] = v
    os.environ.pop("AWS_PROFILE", None)


def ffmpeg_bin() -> str:
    p = ROOT / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if p.exists():
        return str(p)
    return "ffmpeg"


def probe_duration(ff: str, url: str) -> float:
    try:
        probe = subprocess.run(
            [
                ff.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe"),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return float((probe.stdout or "").strip() or 5940)
    except Exception:
        return 5940.0


def enroll_known(preview: Path, creds: dict) -> list[str]:
    _apply_creds(creds)
    from app.agent_curation.identity_expand import (
        ensure_collection,
        enroll_face_crop,
        load_seed_paths,
        to_jpeg_bytes,
        is_posterish,
        slug_from_filename,
    )

    ensure_collection(KNOWN_COLLECTION, reset=True)
    ensure_collection(UNKNOWN_COLLECTION, reset=True)
    seeds = load_seed_paths(preview)
    # Prefer named principals
    priority = (
        "raymond-forrester",
        "sally-dorsey",
        "dorothy-crowder",
        "hugo-von-brandt",
        "paul-garcon",
        "old-wise",
    )
    enrolled = []
    for slug in priority:
        paths = seeds.get(slug) or []
        for i, path in enumerate(paths[:6], 1):
            if "webseed" in path.name.lower():
                continue
            try:
                jpeg = to_jpeg_bytes(path=path)
            except Exception:
                continue
            if is_posterish(jpeg) and len(jpeg) < 25000:
                continue
            er = enroll_face_crop(
                jpeg,
                external_image_id=f"{slug}__k{i:02d}",
                collection_id=KNOWN_COLLECTION,
            )
            if er.get("face_count"):
                if slug not in enrolled:
                    enrolled.append(slug)
    return enrolled


def scan_segment(args: tuple) -> dict:
    """Worker: scan [t0, t1) of film; return unknown face crops + meta."""
    seg_id, t0, t1, n_samples, creds, out_dir = args
    _apply_creds(creds)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    import boto3
    from app.agent_curation.identity_expand import crop_face, to_jpeg_bytes, is_posterish

    rek = boto3.client("rekognition", region_name="us-east-1")
    s3 = boto3.client("s3", region_name="us-east-1")
    ff = ffmpeg_bin()
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE}, ExpiresIn=7200
    )
    span = max(1.0, t1 - t0)
    step = span / (n_samples + 1)
    faces_out = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for i in range(n_samples):
            t = t0 + step * (i + 1)
            if t >= t1:
                break
            frame = tmp / f"s{seg_id}_{i:04d}.jpg"
            try:
                subprocess.run(
                    [ff, "-y", "-ss", str(t), "-i", url, "-frames:v", "1", "-q:v", "2", str(frame)],
                    capture_output=True,
                    timeout=90,
                )
            except Exception:
                continue
            if not frame.exists() or frame.stat().st_size < 4000:
                continue
            try:
                jpeg = to_jpeg_bytes(path=frame)
            except Exception:
                continue
            if is_posterish(jpeg):
                continue
            try:
                det = rek.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            for fi, fd in enumerate(det.get("FaceDetails") or []):
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.45)
                if not crop or len(crop) < 6000:
                    continue
                # known?
                try:
                    m = rek.search_faces_by_image(
                        CollectionId=KNOWN_COLLECTION,
                        Image={"Bytes": crop},
                        FaceMatchThreshold=KNOWN_THRESH,
                        MaxFaces=1,
                    )
                    if m.get("FaceMatches"):
                        continue  # skip known cast
                except Exception:
                    pass  # no face / API skip → treat as candidate
                gender = (fd.get("Gender") or {}).get("Value") or "Unknown"
                age_low = (fd.get("AgeRange") or {}).get("Low")
                age_high = (fd.get("AgeRange") or {}).get("High")
                beard = ((fd.get("Beard") or {}).get("Value")) is True
                mustache = ((fd.get("Mustache") or {}).get("Value")) is True
                eyeglasses = ((fd.get("Eyeglasses") or {}).get("Value")) is True
                md = hashlib.md5(crop).hexdigest()[:12]
                fname = f"seg{seg_id}_t{int(t)}_{fi}_{md}.jpg"
                fpath = out_dir / fname
                fpath.write_bytes(crop)
                faces_out.append(
                    {
                        "path": str(fpath),
                        "seg": seg_id,
                        "timecode_sec": round(t, 2),
                        "gender": gender,
                        "age_low": age_low,
                        "age_high": age_high,
                        "beard": beard,
                        "mustache": mustache,
                        "eyeglasses": eyeglasses,
                        "bytes": len(crop),
                        "md5": md,
                    }
                )
    manifest = out_dir / "manifest.json"
    manifest.write_text(json.dumps({"seg": seg_id, "faces": faces_out}, indent=2) + "\n")
    return {"seg": seg_id, "n_faces": len(faces_out), "dir": str(out_dir)}


def descriptive_label(meta: dict, cluster_idx: int) -> str:
    g = meta.get("gender") or "Unknown"
    parts = [g]
    age_l, age_h = meta.get("age_low"), meta.get("age_high")
    if age_l is not None and age_h is not None:
        mid = (age_l + age_h) / 2
        if mid < 30:
            parts.append("Young")
        elif mid < 50:
            parts.append("Mid")
        else:
            parts.append("Older")
    if meta.get("beard") or meta.get("mustache"):
        parts.append("Beard")
    if meta.get("eyeglasses"):
        parts.append("Glasses")
    parts.append(f"C{cluster_idx:02d}")
    return "Film-Unknown-" + "-".join(parts)


def merge_and_cluster(staging: Path, preview: Path, creds: dict) -> dict:
    _apply_creds(creds)
    import boto3
    from app.agent_curation.identity_expand import ahash, diverse_enough, hamming

    rek = boto3.client("rekognition", region_name="us-east-1")
    # reload all faces from segment manifests
    all_faces = []
    for man in staging.glob("seg*/manifest.json"):
        data = json.loads(man.read_text(encoding="utf-8"))
        all_faces.extend(data.get("faces") or [])

    # Cluster via unknown collection: first face becomes root, rest search
    from botocore.exceptions import ClientError

    try:
        rek.delete_collection(CollectionId=UNKNOWN_COLLECTION)
    except ClientError:
        pass
    rek.create_collection(CollectionId=UNKNOWN_COLLECTION)

    clusters: dict[str, dict] = {}
    for face in all_faces:
        path = Path(face["path"])
        if not path.exists():
            continue
        crop = path.read_bytes()
        # search existing clusters
        try:
            m = rek.search_faces_by_image(
                CollectionId=UNKNOWN_COLLECTION,
                Image={"Bytes": crop},
                FaceMatchThreshold=CLUSTER_THRESH,
                MaxFaces=1,
            )
            matches = m.get("FaceMatches") or []
        except Exception:
            matches = []
        if matches:
            ext = (matches[0].get("Face") or {}).get("ExternalImageId") or ""
            cid = ext.split("__")[0]
            cl = clusters.get(cid)
            if not cl:
                continue
            if not diverse_enough(
                crop,
                face["timecode_sec"],
                hashes=cl["hashes"],
                times=cl["times"],
                min_sec=15.0,
                max_ham=7,
            ):
                cl["count"] += 1
                continue
            cl["count"] += 1
            cl["times"].append(face["timecode_sec"])
            cl["hashes"].append(ahash(crop))
            cl["genders"].append(face.get("gender"))
            cl["faces"].append(face)
            if len(cl["crops"]) < SOFT_MAX_PER_CLUSTER + 2:
                cl["crops"].append(crop)
            continue
        # new cluster
        cid = f"c{len(clusters)+1:03d}"
        try:
            resp = rek.index_faces(
                CollectionId=UNKNOWN_COLLECTION,
                Image={"Bytes": crop},
                ExternalImageId=f"{cid}__root",
                MaxFaces=1,
                QualityFilter="NONE",
            )
            if not (resp.get("FaceRecords") or []):
                continue
        except Exception:
            continue
        clusters[cid] = {
            "cluster_id": cid,
            "count": 1,
            "crops": [crop],
            "faces": [face],
            "times": [face["timecode_sec"]],
            "hashes": [ahash(crop)],
            "genders": [face.get("gender")],
            "beard": face.get("beard"),
            "mustache": face.get("mustache"),
            "eyeglasses": face.get("eyeglasses"),
            "age_low": face.get("age_low"),
            "age_high": face.get("age_high"),
        }

    # Write generic-named refs for clusters with enough hits
    written = []
    ranked = sorted(clusters.values(), key=lambda c: -c["count"])
    idx = 0
    for cl in ranked:
        if cl["count"] < MIN_CLUSTER_HITS and len(cl["crops"]) < 2:
            continue
        idx += 1
        # majority gender
        gs = [g for g in cl["genders"] if g]
        gender = max(set(gs), key=gs.count) if gs else "Unknown"
        label_meta = {
            "gender": gender,
            "age_low": cl.get("age_low"),
            "age_high": cl.get("age_high"),
            "beard": cl.get("beard"),
            "mustache": cl.get("mustache"),
            "eyeglasses": cl.get("eyeglasses"),
        }
        base = descriptive_label(label_meta, idx)
        # clear prior same base
        for old in preview.glob(f"{base}-Reference*.jpg"):
            old.unlink(missing_ok=True)
        refs = []
        seen_h: list[int] = []
        for i, crop in enumerate(cl["crops"][:SOFT_MAX_PER_CLUSTER], start=1):
            h = ahash(crop)
            if any(hamming(h, prev) <= 6 for prev in seen_h):
                continue
            seen_h.append(h)
            dest = preview / f"{base}-Reference{i:02d}.jpg"
            dest.write_bytes(crop)
            refs.append(dest.name)
        if refs:
            written.append(
                {
                    "label": base,
                    "cluster_id": cl["cluster_id"],
                    "appearances": cl["count"],
                    "refs": refs,
                    "timecodes": cl["times"][:20],
                    "gender": gender,
                }
            )

    report = {
        "finished_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "parallel_film_unknown_generic_names",
        "web": False,
        "faces_harvested": len(all_faces),
        "clusters_total": len(clusters),
        "clusters_written": written,
        "note": "Generic Film-Unknown-* names for Principal rename. Film source only.",
    }
    (preview / "IDENTITY-FILM-UNKNOWN-PARALLEL.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    creds = _creds_from_env()
    if not creds.get("AWS_ACCESS_KEY_ID"):
        print("ERROR: set AWS creds (green assume-role) first", file=sys.stderr)
        return 2

    # purge web seeds
    for p in PREVIEW.glob("*WebSeed*"):
        p.unlink(missing_ok=True)

    print("enrolling known…", flush=True)
    known = enroll_known(PREVIEW, creds)
    print(f"known enrolled: {known}", flush=True)

    ff = ffmpeg_bin()
    import boto3

    _apply_creds(creds)
    s3 = boto3.client("s3", region_name="us-east-1")
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE}, ExpiresIn=7200
    )
    duration = probe_duration(ff, url)
    print(f"duration={duration:.0f}s segments={SEGMENTS} samples/seg={SAMPLES_PER_SEG}", flush=True)

    if STAGING.exists():
        import shutil

        shutil.rmtree(STAGING, ignore_errors=True)
    STAGING.mkdir(parents=True, exist_ok=True)

    seg_len = duration / SEGMENTS
    jobs = []
    for s in range(SEGMENTS):
        t0 = seg_len * s
        t1 = seg_len * (s + 1)
        out = STAGING / f"seg{s}"
        jobs.append((s, t0, t1, SAMPLES_PER_SEG, creds, str(out)))

    t_start = time.time()
    results = []
    # ProcessPool needs picklable worker — use threads if Windows spawn issues
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=SEGMENTS) as ex:
        futs = {ex.submit(scan_segment, j): j[0] for j in jobs}
        for fut in as_completed(futs):
            seg = futs[fut]
            try:
                r = fut.result()
                results.append(r)
                print(f"  segment {seg} done faces={r['n_faces']}", flush=True)
            except Exception as exc:
                print(f"  segment {seg} FAIL {exc}", flush=True)

    print(f"scan wall={time.time()-t_start:.0f}s — clustering…", flush=True)
    report = merge_and_cluster(STAGING, PREVIEW, creds)
    print(json.dumps(report, indent=2), flush=True)
    n = len(report.get("clusters_written") or [])
    print(f"WROTE {n} generic unknown character sets", flush=True)
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main())
