#!/usr/bin/env python3
"""Dense true-B&W hunt for Robert Malark (table/bookshelf/drawing/glass + male)."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE = "fan/film/source/MalibuRoad_MotionPicture.mp4"
KNOWN = "maliburoad-malark-known-v4"

SCENE = {
    "Book": 3,
    "Bookcase": 4,
    "Bookshelf": 4,
    "Library": 3,
    "Shelf": 2,
    "Table": 2.5,
    "Desk": 2.5,
    "Art": 3,
    "Drawing": 4,
    "Sketch": 4,
    "Painting": 2.5,
    "Paper": 1.5,
    "Glass": 3.5,
    "Cup": 3,
    "Drink": 3,
    "Beverage": 2.5,
    "Water": 4,
    "Furniture": 0.8,
}


def main() -> int:
    from app.agent_curation.identity_expand import (
        _ffmpeg_bin,
        crop_face,
        enroll_face_crop,
        ensure_collection,
        is_grayscale_frame,
        is_posterish,
        load_seed_paths,
        to_jpeg_bytes,
    )
    import boto3

    ff = _ffmpeg_bin()
    s3 = boto3.client("s3", region_name="us-east-1")
    rek = boto3.client("rekognition", region_name="us-east-1")
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE}, ExpiresIn=7200
    )

    ensure_collection(KNOWN, reset=True)
    for slug, paths in load_seed_paths(PREVIEW).items():
        if slug == "robert-malark":
            continue
        for i, p in enumerate(paths[:5], 1):
            try:
                enroll_face_crop(
                    to_jpeg_bytes(path=p),
                    external_image_id=f"{slug}__{i}",
                    collection_id=KNOWN,
                )
            except Exception:
                pass
    print("known enrolled", flush=True)

    windows: list[float] = []
    windows += [float(t) for t in range(4500, 4900, 3)]  # dense around known table hit
    windows += [float(t) for t in range(30, 2400, 5)]  # early film denser
    windows += [float(t) for t in range(2400, 4500, 10)]
    windows += [float(t) for t in range(4900, 5900, 10)]
    windows = sorted(set(windows))
    print(f"sampling {len(windows)} timestamps", flush=True)

    crops: list[dict] = []
    bw_n = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i, t in enumerate(windows):
            out = tmp_path / f"f{i:04d}.jpg"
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
            if is_posterish(jpeg) or not is_grayscale_frame(jpeg, max_mean_sat=0.09):
                continue
            bw_n += 1
            try:
                det = rek.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            co_r = co_h = False
            males: list[bytes] = []
            for fd in det.get("FaceDetails") or []:
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.45)
                if not crop or len(crop) < 4500:
                    continue
                g = (fd.get("Gender") or {}).get("Value")
                gc = float((fd.get("Gender") or {}).get("Confidence") or 0)
                slug = None
                try:
                    m = rek.search_faces_by_image(
                        CollectionId=KNOWN,
                        Image={"Bytes": crop},
                        FaceMatchThreshold=88.0,
                        MaxFaces=1,
                    )
                    if m.get("FaceMatches"):
                        slug = (
                            (m["FaceMatches"][0].get("Face") or {}).get("ExternalImageId") or ""
                        ).split("__")[0]
                except Exception:
                    pass
                if slug == "raymond-forrester":
                    co_r = True
                    continue
                if slug == "houston-sloan":
                    co_h = True
                    continue
                if slug:
                    continue
                if g == "Female" and gc >= 70:
                    continue
                if g == "Male" and gc >= 65:
                    males.append(crop)
            if not males:
                continue
            try:
                lab = rek.detect_labels(Image={"Bytes": jpeg}, MaxLabels=40, MinConfidence=45)
            except Exception:
                continue
            score = 0.0
            hits = []
            for x in lab.get("Labels") or []:
                n = x.get("Name") or ""
                c = float(x.get("Confidence") or 0) / 100.0
                w = SCENE.get(n, 0)
                if w:
                    score += w * c
                    hits.append(f"{n}:{c:.2f}")
            if score < 1.5 and not (co_r or co_h):
                continue
            score += (2.5 if co_r else 0) + (2.5 if co_h else 0)
            for crop in males:
                crops.append(
                    {
                        "t": t,
                        "score": score,
                        "crop": crop,
                        "full": jpeg,
                        "co_r": co_r,
                        "co_h": co_h,
                        "hits": hits[:8],
                    }
                )
            print(
                f"CAND t={t:.0f} score={score:.2f} ray={co_r} hou={co_h} {hits[:6]}",
                flush=True,
            )
            if (i + 1) % 100 == 0:
                print(f"  …{i+1}/{len(windows)} bw={bw_n} cands={len(crops)}", flush=True)

    print(f"DONE bw={bw_n} cands={len(crops)}", flush=True)
    crops.sort(key=lambda x: (-x["score"], x["t"]))

    for p in PREVIEW.glob("Robert-Malark-Reference*.jpg"):
        p.unlink(missing_ok=True)
    stage = PREVIEW / "_film_unknown_staging" / "robert-malark-bw-scene"
    if stage.exists():
        shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)

    seen: set[str] = set()
    written = []
    for c in crops:
        md = hashlib.md5(c["crop"]).hexdigest()
        if md in seen:
            continue
        seen.add(md)
        n = len(written) + 1
        dest = PREVIEW / f"Robert-Malark-Reference{n:02d}.jpg"
        dest.write_bytes(c["crop"])
        (stage / f"face-{n:02d}-t{int(c['t']):05d}.jpg").write_bytes(c["crop"])
        (stage / f"context-{n:02d}-t{int(c['t']):05d}.jpg").write_bytes(c["full"])
        written.append(
            {
                "path": dest.name,
                "t": c["t"],
                "score": c["score"],
                "ray": c["co_r"],
                "hou": c["co_h"],
                "hits": c["hits"],
            }
        )
        print(f"WROTE {dest.name} t={c['t']} score={c['score']:.2f}", flush=True)
        if n >= 12:
            break

    meta = {
        "character": "Robert Malark",
        "actor": "Jeremy Craven",
        "cues": [
            "true_bw_hsv",
            "male",
            "table_bookshelf_drawing",
            "glass_water",
            "with_raymond_houston",
        ],
        "bw_frames": bw_n,
        "written": written,
    }
    (stage / "INDEX.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (PREVIEW / "IDENTITY-ROBERT-MALARK.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"n": len(written), "files": written}, indent=2), flush=True)
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
