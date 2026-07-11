#!/usr/bin/env python3
"""Harvest unknown face clusters from a film time window → staging for Principal rename.

Film-only. Does NOT write into main char-ref singles (except optional generic labels
under staging). Known seeds (main four + Paul + Old Wise + any other on-disk refs)
are excluded via Rekognition.

Output: infra/green/char-ref-preview/_film_unknown_staging/{label}/
        IDENTITY-FILM-UNKNOWN-STAGING.json
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE = "fan/film/source/MalibuRoad_MotionPicture.mp4"
KNOWN_COL = "maliburoad-unk-known"
UNK_COL = "maliburoad-unk-cluster"
KNOWN_T = 94.0
CLUSTER_T = 90.0


def main() -> int:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--start-frac", type=float, default=1.0 / 3.0)
    p.add_argument("--end-frac", type=float, default=1.0)
    p.add_argument("--samples", type=int, default=120)
    p.add_argument("--label", type=str, default="act2-act3")
    p.add_argument("--min-cluster", type=int, default=2)
    p.add_argument("--max-refs", type=int, default=8)
    args = p.parse_args()

    if not os.environ.get("AWS_ACCESS_KEY_ID"):
        print("need AWS creds", file=sys.stderr)
        return 2

    from app.agent_curation.identity_expand import (
        ahash,
        crop_face,
        diverse_enough,
        ensure_collection,
        enroll_face_crop,
        hamming,
        is_grayscale_frame,
        is_posterish,
        load_seed_paths,
        to_jpeg_bytes,
        _ffmpeg_bin,
    )
    import boto3

    staging_root = PREVIEW / "_film_unknown_staging" / args.label
    if staging_root.exists():
        shutil.rmtree(staging_root, ignore_errors=True)
    staging_root.mkdir(parents=True, exist_ok=True)

    ensure_collection(KNOWN_COL, reset=True)
    ensure_collection(UNK_COL, reset=True)

    seeds = load_seed_paths(PREVIEW)
    enrolled = []
    for slug, paths in seeds.items():
        for i, path in enumerate(paths[:5], 1):
            if "webseed" in path.name.lower() or "Film-Unknown" in path.name:
                continue
            try:
                jpeg = to_jpeg_bytes(path=path)
            except Exception:
                continue
            er = enroll_face_crop(
                jpeg, external_image_id=f"{slug}__k{i:02d}", collection_id=KNOWN_COL
            )
            if er.get("face_count") and slug not in enrolled:
                enrolled.append(slug)
    print(f"known enrolled n={len(enrolled)}", flush=True)

    ff = _ffmpeg_bin()
    s3 = boto3.client("s3", region_name="us-east-1")
    rek = boto3.client("rekognition", region_name="us-east-1")
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE}, ExpiresIn=7200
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

    t_lo = duration * args.start_frac
    t_hi = duration * args.end_frac
    step = max(3.0, (t_hi - t_lo) / (args.samples + 1))
    print(f"window t=[{t_lo:.0f},{t_hi:.0f}] samples={args.samples}", flush=True)

    faces = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for i in range(args.samples):
            t = t_lo + step * (i + 1)
            if t >= t_hi:
                break
            out = tmp / f"f{i:04d}.jpg"
            try:
                subprocess.run(
                    [ff, "-y", "-ss", str(t), "-i", url, "-frames:v", "1", "-q:v", "2", str(out)],
                    capture_output=True,
                    timeout=90,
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
            try:
                det = rek.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            bw = is_grayscale_frame(jpeg)
            for fi, fd in enumerate(det.get("FaceDetails") or []):
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.45)
                if not crop or len(crop) < 6000:
                    continue
                try:
                    m = rek.search_faces_by_image(
                        CollectionId=KNOWN_COL,
                        Image={"Bytes": crop},
                        FaceMatchThreshold=KNOWN_T,
                        MaxFaces=1,
                    )
                    if m.get("FaceMatches"):
                        continue
                except Exception:
                    pass
                gender = (fd.get("Gender") or {}).get("Value") or "Unknown"
                age_l = (fd.get("AgeRange") or {}).get("Low")
                age_h = (fd.get("AgeRange") or {}).get("High")
                faces.append(
                    {
                        "crop": crop,
                        "t": t,
                        "gender": gender,
                        "age_low": age_l,
                        "age_high": age_h,
                        "bw": bw,
                        "md5": hashlib.md5(crop).hexdigest(),
                    }
                )
            if (i + 1) % 30 == 0:
                print(f"  …{i+1}/{args.samples} faces={len(faces)}", flush=True)

    print(f"unknown faces harvested={len(faces)} — clustering", flush=True)
    clusters: dict[str, dict] = {}
    for face in faces:
        crop = face["crop"]
        try:
            m = rek.search_faces_by_image(
                CollectionId=UNK_COL,
                Image={"Bytes": crop},
                FaceMatchThreshold=CLUSTER_T,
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
                crop, face["t"], hashes=cl["hashes"], times=cl["times"], min_sec=12.0, max_ham=7
            ):
                cl["count"] += 1
                continue
            cl["count"] += 1
            cl["times"].append(face["t"])
            cl["hashes"].append(ahash(crop))
            cl["genders"].append(face["gender"])
            cl["bw_flags"].append(face["bw"])
            if len(cl["crops"]) < args.max_refs + 2:
                cl["crops"].append(crop)
            continue
        cid = f"c{len(clusters)+1:03d}"
        try:
            resp = rek.index_faces(
                CollectionId=UNK_COL,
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
            "times": [face["t"]],
            "hashes": [ahash(crop)],
            "genders": [face["gender"]],
            "bw_flags": [face["bw"]],
            "age_low": face.get("age_low"),
            "age_high": face.get("age_high"),
        }

    written = []
    ranked = sorted(clusters.values(), key=lambda c: -c["count"])
    idx = 0
    for cl in ranked:
        if cl["count"] < args.min_cluster and len(cl["crops"]) < 2:
            continue
        idx += 1
        gs = [g for g in cl["genders"] if g]
        gender = max(set(gs), key=gs.count) if gs else "Unknown"
        mid = None
        if cl.get("age_low") is not None and cl.get("age_high") is not None:
            mid = (cl["age_low"] + cl["age_high"]) / 2
        age = "Young" if mid is not None and mid < 30 else ("Older" if mid and mid >= 50 else "Mid")
        bw_n = sum(1 for b in cl["bw_flags"] if b)
        bw_tag = "BW" if bw_n >= max(1, len(cl["bw_flags"]) // 2) else "Color"
        label = f"Film-Unknown-{gender}-{age}-{bw_tag}-C{idx:02d}"
        dest_dir = staging_root / label
        dest_dir.mkdir(parents=True, exist_ok=True)
        refs = []
        seen_h = []
        for i, crop in enumerate(cl["crops"][: args.max_refs], start=1):
            h = ahash(crop)
            if any(hamming(h, prev) <= 6 for prev in seen_h):
                continue
            seen_h.append(h)
            dest = dest_dir / f"{label}-Reference{i:02d}.jpg"
            dest.write_bytes(crop)
            refs.append(str(dest.relative_to(PREVIEW)))
        if refs:
            written.append(
                {
                    "label": label,
                    "cluster_id": cl["cluster_id"],
                    "appearances": cl["count"],
                    "refs": refs,
                    "timecodes": [round(t, 1) for t in cl["times"][:15]],
                    "gender": gender,
                    "bw_dominant": bw_tag == "BW",
                }
            )
            print(f"  + {label} n={len(refs)} hits={cl['count']}", flush=True)

    report = {
        "finished_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": args.label,
        "window": {"start_frac": args.start_frac, "end_frac": args.end_frac, "t_lo": t_lo, "t_hi": t_hi},
        "faces": len(faces),
        "clusters_total": len(clusters),
        "clusters_written": written,
        "staging_dir": str(staging_root),
        "web": False,
        "note": "Generic names under _film_unknown_staging — rename into main char-ref-preview.",
    }
    idx_path = PREVIEW / f"IDENTITY-FILM-UNKNOWN-STAGING-{args.label}.json"
    idx_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # also copy flat index
    (staging_root / "INDEX.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"clusters": len(written), "staging": str(staging_root), "index": str(idx_path)}, indent=2))
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
