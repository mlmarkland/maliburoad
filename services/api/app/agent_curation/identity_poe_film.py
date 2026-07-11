"""Film-only process-of-elimination identity expand for secondary cast.

NO web images. Ground truth:
  - Principal seeds (Paul Garçon, Old Wise, main four, any prior film singles)
  - Full mezzanine/film frames only

Method:
  1. Enroll all known faces (any character with local seed / prior refs).
  2. Grow knowns from film @ high conf (face crops).
  3. Collect faces that do NOT match any known → cluster via Rekognition collection.
  4. Rank unknown clusters by appearance count + gender.
  5. Assign clusters to remaining secondary cast by elimination heuristics
     (Principal notes: LaBianca multi-appear; Harold Gern single-scene rare).

Provisional naming is marked in the index; Principal can re-label clusters.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

KNOWN_PRIORITY = (
    "raymond-forrester",
    "sally-dorsey",
    "dorothy-crowder",
    "hugo-von-brandt",
    "paul-garcon",
    "old-wise",
)

# Secondary targets without Principal seeds — film POE only
SECONDARY_TARGETS = (
    "paul-garcon",  # has seed — film grow
    "old-wise",  # has seed — film grow
    "william-billy",
    "labianca",
    "robert-malark",
    "deborah-eisner",
    "houston-sloan",
    "harold-gern",
)

# Gender expectations for elimination assignment of UNSEEDED secondaries
FEMALE_SECONDARY_BY_FREQ = ("labianca", "deborah-eisner")  # multi-appear first
MALE_SECONDARY_BY_FREQ = (
    "william-billy",
    "robert-malark",
    "houston-sloan",
    "harold-gern",  # rarest last (one scene)
)

COLLECTION_KNOWN = "maliburoad-poe-known"
COLLECTION_UNKNOWN = "maliburoad-poe-unknown"
THRESH_KNOWN = 96.0
THRESH_CLUSTER = 92.0
SOFT_MAX = 10
FILM_SAMPLES = 260
MIN_SEC = 18.0
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE_KEY = "fan/film/source/MalibuRoad_MotionPicture.mp4"


def run_poe_film_expand(
    *,
    preview_dir: Path | None = None,
    soft_max: int = SOFT_MAX,
    film_samples: int = FILM_SAMPLES,
    threshold: float = THRESH_KNOWN,
) -> dict[str, Any]:
    from app.agent_curation.identity_expand import (
        ahash,
        crop_face,
        display_from_slug,
        diverse_enough,
        ensure_collection,
        enroll_face_crop,
        hamming,
        is_posterish,
        load_seed_paths,
        match_faces_in_frame,
        to_jpeg_bytes,
        _ffmpeg_bin,
        _write_single,
    )
    from app.agent_curation.paths import char_ref_preview_dir

    preview_dir = preview_dir or char_ref_preview_dir()
    preview_dir.mkdir(parents=True, exist_ok=True)

    # Purge any leftover web seeds
    purged = []
    for p in list(preview_dir.glob("*WebSeed*")) + list(preview_dir.glob("*web-seed*")):
        p.unlink(missing_ok=True)
        purged.append(p.name)

    seeds = load_seed_paths(preview_dir)
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "film_only_process_of_elimination",
        "web_images": False,
        "purged_web_seeds": purged,
        "threshold_known": threshold,
        "soft_max": soft_max,
    }

    ensure_collection(COLLECTION_KNOWN, reset=True)
    ensure_collection(COLLECTION_UNKNOWN, reset=True)

    # --- enroll known (any seed on disk for priority + secondary that already have film refs) ---
    known_slugs: list[str] = []
    singles: dict[str, list[dict[str, Any]]] = defaultdict(list)
    hashes: dict[str, list[int]] = defaultdict(list)
    times: dict[str, list[float]] = defaultdict(list)
    md5s: dict[str, set[str]] = defaultdict(set)

    enroll_targets = []
    for s in list(KNOWN_PRIORITY) + list(SECONDARY_TARGETS):
        if s not in enroll_targets and seeds.get(s):
            enroll_targets.append(s)

    for slug in enroll_targets:
        paths = sorted(seeds.get(slug) or [], key=lambda p: -p.stat().st_size)
        for i, path in enumerate(paths[:8], start=1):
            # skip tiny junk / web residue
            if "webseed" in path.name.lower():
                continue
            try:
                jpeg = to_jpeg_bytes(path=path)
            except Exception:
                continue
            if is_posterish(jpeg) and len(jpeg) < 30000:
                continue
            er = enroll_face_crop(
                jpeg,
                external_image_id=f"{slug}__seed{i:02d}",
                collection_id=COLLECTION_KNOWN,
            )
            if not er.get("face_count"):
                continue
            if slug not in known_slugs:
                known_slugs.append(slug)
            # materialize face crop as ref if under soft max
            crop = _largest_face_crop(jpeg)
            payload = crop or jpeg
            md = hashlib.md5(payload).hexdigest()
            if md in md5s[slug]:
                continue
            if len(singles[slug]) >= soft_max:
                continue
            n = len(singles[slug]) + 1
            dest = _write_single(preview_dir, slug, payload, n)
            singles[slug].append(
                {
                    "path": dest.name,
                    "source": "seed_or_prior",
                    "similarity": 100.0,
                    "kind": "single_face_crop",
                }
            )
            md5s[slug].add(md)
            hashes[slug].append(ahash(payload))
            times[slug].append(-999.0)

    report["known_enrolled"] = known_slugs
    report["seed_counts_before_film"] = {s: len(singles[s]) for s in known_slugs}

    # --- film scan ---
    ff = _ffmpeg_bin()
    if not ff:
        report["error"] = "ffmpeg_not_found"
        return report

    import boto3

    s3 = boto3.client("s3", region_name="us-east-1")
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": BUCKET, "Key": SOURCE_KEY},
        ExpiresIn=10800,
    )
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
        duration = float((probe.stdout or "").strip() or 5940)
    except Exception:
        duration = 5940.0
    report["duration_sec"] = duration
    step = duration / (film_samples + 1)

    # unknown cluster state: external_id -> list of crops + times + gender
    # We index first face of each new unknown as cluster root; SearchFaces groups rest.
    unknown_hits = 0
    cluster_meta: dict[str, dict[str, Any]] = {}  # face_id or ext_id → meta

    client = __import__("boto3").client("rekognition", region_name="us-east-1")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(film_samples):
            t = step * (i + 1)
            out = tmp_path / f"f{i:04d}.jpg"
            try:
                subprocess.run(
                    [ff, "-y", "-ss", str(t), "-i", url, "-frames:v", "1", "-q:v", "2", str(out)],
                    capture_output=True,
                    timeout=120,
                )
            except Exception:
                continue
            if not out.exists() or out.stat().st_size < 4000:
                continue
            try:
                jpeg = to_jpeg_bytes(path=out)
            except Exception:
                continue
            if is_posterish(jpeg):
                continue

            # Detect all faces
            try:
                det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            faces = det.get("FaceDetails") or []
            for fd in faces:
                bbox = fd["BoundingBox"]
                crop = crop_face(jpeg, bbox, pad=0.45)
                if not crop or len(crop) < 8000:
                    continue
                gender = (fd.get("Gender") or {}).get("Value")
                gconf = float((fd.get("Gender") or {}).get("Confidence") or 0)

                # Match known?
                known_hit = _search_one(
                    client, COLLECTION_KNOWN, crop, threshold=threshold
                )
                if known_hit:
                    slug = known_hit["slug"]
                    if slug not in singles:
                        continue
                    if len(singles[slug]) >= soft_max:
                        continue
                    if not diverse_enough(
                        crop, t, hashes=hashes[slug], times=times[slug], min_sec=MIN_SEC
                    ):
                        continue
                    md = hashlib.md5(crop).hexdigest()
                    if md in md5s[slug]:
                        continue
                    n = len(singles[slug]) + 1
                    dest = _write_single(preview_dir, slug, crop, n)
                    singles[slug].append(
                        {
                            "path": dest.name,
                            "source": "film",
                            "timecode_sec": round(t, 2),
                            "similarity": known_hit["similarity"],
                            "kind": "single_face_crop",
                            "gender": gender,
                        }
                    )
                    md5s[slug].add(md)
                    hashes[slug].append(ahash(crop))
                    times[slug].append(t)
                    # strengthen
                    enroll_face_crop(
                        crop,
                        external_image_id=f"{slug}__f{n:02d}",
                        collection_id=COLLECTION_KNOWN,
                    )
                    continue

                # Unknown — cluster
                unk = _search_one(client, COLLECTION_UNKNOWN, crop, threshold=THRESH_CLUSTER)
                if unk:
                    cid = unk["slug"]  # we store cluster id as external prefix
                    meta = cluster_meta.setdefault(
                        cid,
                        {
                            "cluster_id": cid,
                            "count": 0,
                            "crops": [],
                            "times": [],
                            "genders": [],
                            "hashes": [],
                        },
                    )
                    if not diverse_enough(
                        crop,
                        t,
                        hashes=meta["hashes"],
                        times=meta["times"],
                        min_sec=MIN_SEC,
                        max_ham=7,
                    ):
                        continue
                    meta["count"] += 1
                    meta["times"].append(t)
                    meta["genders"].append(gender)
                    meta["hashes"].append(ahash(crop))
                    if len(meta["crops"]) < soft_max + 4:
                        meta["crops"].append(
                            {
                                "bytes": crop,
                                "t": t,
                                "sim": unk["similarity"],
                                "gender": gender,
                            }
                        )
                    unknown_hits += 1
                else:
                    # new cluster root
                    cid = f"u{len(cluster_meta)+1:03d}"
                    try:
                        resp = client.index_faces(
                            CollectionId=COLLECTION_UNKNOWN,
                            Image={"Bytes": crop},
                            ExternalImageId=f"{cid}__root",
                            MaxFaces=1,
                            QualityFilter="NONE",
                        )
                        if not (resp.get("FaceRecords") or []):
                            continue
                    except Exception:
                        continue
                    cluster_meta[cid] = {
                        "cluster_id": cid,
                        "count": 1,
                        "crops": [{"bytes": crop, "t": t, "sim": 100.0, "gender": gender}],
                        "times": [t],
                        "genders": [gender],
                        "hashes": [ahash(crop)],
                    }
                    unknown_hits += 1

            if (i + 1) % 40 == 0:
                logger.info(
                    "poe film %s/%s known=%s clusters=%s",
                    i + 1,
                    film_samples,
                    {s: len(singles[s]) for s in known_slugs},
                    len(cluster_meta),
                )

    report["unknown_face_hits"] = unknown_hits
    report["cluster_count"] = len(cluster_meta)

    # --- assign unseeded secondary by gender + frequency elimination ---
    unseeded = [
        s
        for s in SECONDARY_TARGETS
        if s not in ("paul-garcon", "old-wise") and len(singles.get(s) or []) < 3
    ]

    def majority_gender(meta: dict) -> str | None:
        gs = [g for g in meta.get("genders") or [] if g]
        if not gs:
            return None
        return max(set(gs), key=gs.count)

    clusters = sorted(cluster_meta.values(), key=lambda m: -m["count"])
    # Prefer multi-hit clusters; allow rare singles for Gern-class roles
    female_c = [c for c in clusters if majority_gender(c) == "Female" and c["count"] >= 2]
    male_c = [c for c in clusters if majority_gender(c) == "Male" and c["count"] >= 2]
    male_rare = [c for c in clusters if majority_gender(c) == "Male" and c["count"] >= 1]

    assignments: list[dict[str, Any]] = []
    used_clusters: set[str] = set()

    def assign_slug(slug: str, cluster: dict, provisional: bool = True) -> None:
        cid = cluster["cluster_id"]
        if cid in used_clusters:
            logger.warning("skip double-assign cluster %s → %s", cid, slug)
            return
        used_clusters.add(cid)
        crops = cluster.get("crops") or []
        # sort by size / quality
        crops = sorted(crops, key=lambda c: -len(c["bytes"]))
        wrote = []
        local_hashes: list[int] = list(hashes.get(slug) or [])
        local_times: list[float] = list(times.get(slug) or [])
        # wipe prior provisional refs for this slug so re-runs replace duplicates
        for old in list(preview_dir.glob(f"{display_from_slug(slug)}-Reference*.jpg")):
            try:
                old.unlink()
            except OSError:
                pass
        singles[slug] = []
        md5s[slug] = set()
        for c in crops:
            if len(singles[slug]) >= soft_max:
                break
            payload = c["bytes"]
            if not diverse_enough(
                payload,
                c["t"],
                hashes=local_hashes,
                times=local_times,
                min_sec=MIN_SEC * 0.7,
            ):
                continue
            md = hashlib.md5(payload).hexdigest()
            if md in md5s[slug]:
                continue
            n = len(singles[slug]) + 1
            dest = _write_single(preview_dir, slug, payload, n)
            singles[slug].append(
                {
                    "path": dest.name,
                    "source": "film_poe_cluster",
                    "timecode_sec": round(c["t"], 2),
                    "similarity": c.get("sim"),
                    "kind": "single_face_crop",
                    "provisional_assignment": provisional,
                    "cluster_id": cluster["cluster_id"],
                    "cluster_appearances": cluster["count"],
                }
            )
            md5s[slug].add(md)
            local_hashes.append(ahash(payload))
            local_times.append(c["t"])
            wrote.append(dest.name)
        assignments.append(
            {
                "slug": slug,
                "cluster_id": cluster["cluster_id"],
                "appearances": cluster["count"],
                "gender": majority_gender(cluster),
                "refs_written": wrote,
                "provisional": provisional,
            }
        )

    # Females by frequency — unique clusters only
    for slug, cluster in zip(FEMALE_SECONDARY_BY_FREQ, female_c):
        assign_slug(slug, cluster, provisional=True)

    # Males by frequency — unique clusters only (never reuse)
    seen_pool: set[str] = set()
    male_pool: list[dict] = []
    for c in male_c + male_rare:
        cid = c["cluster_id"]
        if cid in used_clusters or cid in seen_pool:
            continue
        seen_pool.add(cid)
        male_pool.append(c)
        if len(male_pool) >= len(MALE_SECONDARY_BY_FREQ):
            break
    for slug, cluster in zip(MALE_SECONDARY_BY_FREQ, male_pool):
        assign_slug(slug, cluster, provisional=True)

    # Grow Paul + Old Wise more if still short (already in known path)
    report["poe_assignments"] = assignments
    report["counts"] = {s: len(singles.get(s) or []) for s in SECONDARY_TARGETS}
    report["known_counts"] = {s: len(singles.get(s) or []) for s in known_slugs}
    report["unassigned_clusters"] = [
        {
            "cluster_id": c["cluster_id"],
            "count": c["count"],
            "gender": majority_gender(c),
        }
        for c in clusters
        if c["cluster_id"] not in used_clusters and c["count"] >= 3
    ]
    report["singles"] = {
        s: [{k: v for k, v in row.items() if k != "bytes"} for row in rows]
        for s, rows in singles.items()
        if s in SECONDARY_TARGETS or s in known_slugs
    }
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["note"] = (
        "Unseeded secondary names are provisional (gender+frequency elimination from film "
        "clusters after removing known cast). Principal should verify/rename if wrong. "
        "NO web images used."
    )

    idx = preview_dir / "IDENTITY-POE-FILM-INDEX.json"
    idx.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    report["index_path"] = str(idx)
    return report


def _largest_face_crop(jpeg: bytes) -> bytes | None:
    from app.agent_curation.identity_expand import crop_face, _rekog

    try:
        det = _rekog().detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
        faces = det.get("FaceDetails") or []
        if not faces:
            return None
        faces = sorted(
            faces,
            key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"],
            reverse=True,
        )
        return crop_face(jpeg, faces[0]["BoundingBox"], pad=0.5)
    except Exception:
        return None


def _search_one(client, collection_id: str, crop: bytes, *, threshold: float) -> dict | None:
    try:
        resp = client.search_faces_by_image(
            CollectionId=collection_id,
            Image={"Bytes": crop},
            FaceMatchThreshold=threshold,
            MaxFaces=2,
        )
    except Exception:
        return None
    matches = resp.get("FaceMatches") or []
    if not matches:
        return None
    best = max(matches, key=lambda m: m.get("Similarity") or 0)
    sim = float(best.get("Similarity") or 0)
    if sim < threshold:
        return None
    ext = (best.get("Face") or {}).get("ExternalImageId") or ""
    slug = ext.split("__")[0] if ext else ""
    if slug.startswith("u") and slug[1:4].isdigit():
        # unknown cluster id form u001
        pass
    return {"slug": slug, "similarity": sim, "external_image_id": ext}
