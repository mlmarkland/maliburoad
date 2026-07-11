#!/usr/bin/env python3
"""Find Robert Malark (Jeremy Craven) in B&W film.

Cues (Principal):
  - Black and white only
  - Male (Deborah Eisner also drinks water in B&W — exclude females / known seeds)
  - Sits at table; bookshelf background
  - Scenes with Raymond Forrester and/or Houston Sloan
  - Creates charcoal drawing (B&W art)
  - Drinks glass of water (only man who does in B&W)

Strategy: dense B&W sample → DetectLabels scene score (table/book/drawing/glass)
  + DetectFaces male not matching known + bonus if Raymond/Houston co-present.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE = "fan/film/source/MalibuRoad_MotionPicture.mp4"
KNOWN = "maliburoad-malark-known-v2"
SAMPLES = 280

# Scene label buckets with weights
SCENE_WEIGHTS = {
    "Book": 3.0,
    "Bookcase": 4.0,
    "Bookshelf": 4.0,
    "Library": 3.0,
    "Shelf": 2.0,
    "Table": 2.5,
    "Desk": 2.5,
    "Furniture": 0.5,
    "Art": 3.0,
    "Drawing": 4.0,
    "Sketch": 4.0,
    "Painting": 2.5,
    "Paper": 1.5,
    "Pencil": 2.0,
    "Charcoal": 5.0,
    "Glass": 3.5,
    "Wine Glass": 2.0,
    "Cup": 3.0,
    "Drink": 3.0,
    "Beverage": 2.5,
    "Water": 4.0,
    "Bottle": 1.0,
    "Person": 0.2,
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
    try:
        pr = subprocess.run(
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
        duration = float((pr.stdout or "").strip() or 5940)
    except Exception:
        duration = 5940.0
    print(f"duration={duration:.0f} samples={SAMPLES}", flush=True)

    # Enroll known faces to exclude + track Raymond/Houston for co-presence
    ensure_collection(KNOWN, reset=True)
    seeds = load_seed_paths(PREVIEW)
    for slug, paths in seeds.items():
        if slug == "robert-malark":
            continue
        for i, p in enumerate(paths[:6], 1):
            try:
                j = to_jpeg_bytes(path=p)
                enroll_face_crop(
                    j, external_image_id=f"{slug}__{i:02d}", collection_id=KNOWN
                )
            except Exception:
                pass
    print("known enrolled", flush=True)

    step = duration / (SAMPLES + 1)
    candidates: list[dict] = []
    bw_n = 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(SAMPLES):
            t = step * (i + 1)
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
            faces = det.get("FaceDetails") or []
            if not faces:
                continue

            co_raymond = False
            co_houston = False
            male_crops: list[bytes] = []

            for fd in faces:
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.45)
                if not crop or len(crop) < 4500:
                    continue
                gender = (fd.get("Gender") or {}).get("Value")
                gconf = float((fd.get("Gender") or {}).get("Confidence") or 0)

                # identity against known
                matched_slug = None
                try:
                    m = rek.search_faces_by_image(
                        CollectionId=KNOWN,
                        Image={"Bytes": crop},
                        FaceMatchThreshold=88.0,
                        MaxFaces=1,
                    )
                    matches = m.get("FaceMatches") or []
                    if matches:
                        ext = (matches[0].get("Face") or {}).get("ExternalImageId") or ""
                        matched_slug = ext.split("__")[0]
                except Exception:
                    pass

                if matched_slug == "raymond-forrester":
                    co_raymond = True
                    continue
                if matched_slug == "houston-sloan":
                    co_houston = True
                    continue
                if matched_slug:
                    # other known (Deborah, principals, etc.) — not Malark
                    continue
                if gender == "Female" and gconf >= 70:
                    continue
                if gender == "Male" and gconf >= 70:
                    male_crops.append(crop)
                elif gender != "Female":
                    # weak gender — keep as candidate male-ish
                    male_crops.append(crop)

            if not male_crops:
                continue

            try:
                lab = rek.detect_labels(Image={"Bytes": jpeg}, MaxLabels=40, MinConfidence=45)
            except Exception:
                continue
            labels = lab.get("Labels") or []
            label_names = [x.get("Name") for x in labels]
            scene_score = 0.0
            hit_labels = []
            for x in labels:
                name = x.get("Name") or ""
                conf = float(x.get("Confidence") or 0) / 100.0
                w = SCENE_WEIGHTS.get(name, 0.0)
                if w:
                    scene_score += w * conf
                    hit_labels.append(f"{name}:{conf:.2f}")
                for par in x.get("Parents") or []:
                    pn = par.get("Name") or ""
                    w2 = SCENE_WEIGHTS.get(pn, 0.0)
                    if w2:
                        scene_score += 0.5 * w2 * conf

            # require some scene signal (table/book/art/glass)
            if scene_score < 2.5:
                continue

            co_bonus = 0.0
            if co_raymond:
                co_bonus += 2.5
            if co_houston:
                co_bonus += 2.5
            score = scene_score + co_bonus

            for crop in male_crops:
                candidates.append(
                    {
                        "t": round(t, 2),
                        "score": score,
                        "scene_score": scene_score,
                        "co_raymond": co_raymond,
                        "co_houston": co_houston,
                        "crop": crop,
                        "full": jpeg,
                        "labels": label_names[:15],
                        "hit_labels": hit_labels[:10],
                    }
                )
            print(
                f"CAND t={t:.0f}s score={score:.2f} scene={scene_score:.2f} "
                f"ray={co_raymond} hou={co_houston} labels={hit_labels[:6]}",
                flush=True,
            )
            if (i + 1) % 50 == 0:
                print(f"  …{i+1}/{SAMPLES} bw={bw_n} cands={len(candidates)}", flush=True)

    print(f"DONE bw={bw_n} candidates={len(candidates)}", flush=True)
    candidates.sort(key=lambda c: (-c["score"], c["t"]))

    # write top unique faces
    for p in PREVIEW.glob("Robert-Malark-Reference*.jpg"):
        p.unlink(missing_ok=True)
    stage = PREVIEW / "_film_unknown_staging" / "robert-malark-bw-scene"
    if stage.exists():
        import shutil

        shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    written = []
    for c in candidates:
        md = hashlib.md5(c["crop"]).hexdigest()
        if md in seen:
            continue
        seen.add(md)
        n = len(written) + 1
        dest = PREVIEW / f"Robert-Malark-Reference{n:02d}.jpg"
        dest.write_bytes(c["crop"])
        (stage / f"face-{n:02d}-t{int(c['t']):05d}-s{c['score']:.1f}.jpg").write_bytes(c["crop"])
        (stage / f"context-{n:02d}-t{int(c['t']):05d}.jpg").write_bytes(c["full"])
        written.append(
            {
                "path": dest.name,
                "t": c["t"],
                "score": c["score"],
                "scene_score": c["scene_score"],
                "co_raymond": c["co_raymond"],
                "co_houston": c["co_houston"],
                "hit_labels": c["hit_labels"],
            }
        )
        print(
            f"WROTE {dest.name} t={c['t']} score={c['score']:.2f} "
            f"ray={c['co_raymond']} hou={c['co_houston']}",
            flush=True,
        )
        if n >= 12:
            break

    meta = {
        "character": "Robert Malark",
        "actor": "Jeremy Craven",
        "cues": [
            "black_and_white",
            "male",
            "table",
            "bookshelf",
            "charcoal_drawing",
            "glass_of_water",
            "with_raymond_and_or_houston",
        ],
        "exclude": "Deborah Eisner drinks water in B&W but is female / known seed",
        "bw_frames_scanned": bw_n,
        "candidates": len(candidates),
        "written": written,
    }
    (stage / "INDEX.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (PREVIEW / "IDENTITY-ROBERT-MALARK.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"written": len(written), "files": written}, indent=2), flush=True)
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
