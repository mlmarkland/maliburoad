#!/usr/bin/env python3
"""Find Robert Malark (Jeremy Craven): B&W only, male, glass/water drink cue.

Deborah Eisner also drinks water in B&W but is female and already seeded —
we require Male + glass/drink labels + not matching known collection.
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
KNOWN = "maliburoad-malark-known"
SAMPLES = 240
GLASS_LABELS = {
    "Glass",
    "Wine Glass",
    "Cup",
    "Coffee Cup",
    "Drink",
    "Beverage",
    "Drinking",
    "Water",
    "Goblet",
    "Mug",
    "Bottle",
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
    print(f"duration={duration:.0f}s samples={SAMPLES}", flush=True)

    ensure_collection(KNOWN, reset=True)
    seeds = load_seed_paths(PREVIEW)
    for slug, paths in seeds.items():
        if slug == "robert-malark":
            continue
        for i, p in enumerate(paths[:5], 1):
            try:
                j = to_jpeg_bytes(path=p)
                enroll_face_crop(j, external_image_id=f"{slug}__{i}", collection_id=KNOWN)
            except Exception:
                pass
    print("known enrolled (exclude Deborah + all seeded)", flush=True)

    step = duration / (SAMPLES + 1)
    hits: list[dict] = []
    bw_frames = 0
    male_bw = 0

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
            if is_posterish(jpeg) or not is_grayscale_frame(jpeg, max_chroma=22.0):
                continue
            bw_frames += 1
            try:
                det = rek.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            males = []
            for fd in det.get("FaceDetails") or []:
                g = (fd.get("Gender") or {}).get("Value")
                gc = float((fd.get("Gender") or {}).get("Confidence") or 0)
                if g != "Male" or gc < 75:
                    continue
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.45)
                if not crop or len(crop) < 5000:
                    continue
                try:
                    m = rek.search_faces_by_image(
                        CollectionId=KNOWN,
                        Image={"Bytes": crop},
                        FaceMatchThreshold=90.0,
                        MaxFaces=1,
                    )
                    if m.get("FaceMatches"):
                        continue
                except Exception:
                    pass
                males.append(crop)
            if not males:
                continue
            male_bw += 1
            try:
                lab = rek.detect_labels(Image={"Bytes": jpeg}, MaxLabels=35, MinConfidence=50)
            except Exception:
                continue
            glass_hits = []
            for x in lab.get("Labels") or []:
                name = x.get("Name") or ""
                conf = float(x.get("Confidence") or 0)
                if name in GLASS_LABELS:
                    glass_hits.append((name, conf))
                for par in x.get("Parents") or []:
                    pn = par.get("Name") or ""
                    if pn in GLASS_LABELS:
                        glass_hits.append((pn, conf))
            if not glass_hits:
                continue
            best = max(glass_hits, key=lambda x: x[1])
            label_names = [x.get("Name") for x in (lab.get("Labels") or [])[:10]]
            for crop in males:
                hits.append(
                    {
                        "t": round(t, 2),
                        "crop": crop,
                        "full": jpeg,
                        "label": best[0],
                        "label_conf": best[1],
                        "labels": label_names,
                    }
                )
            print(
                f"HIT t={t:.0f}s male+{best[0]}@{best[1]:.0f}% labels={label_names}",
                flush=True,
            )
            if (i + 1) % 40 == 0:
                print(
                    f"  …{i+1}/{SAMPLES} bw={bw_frames} male_bw={male_bw} hits={len(hits)}",
                    flush=True,
                )

    print(
        f"DONE bw_frames={bw_frames} male_bw={male_bw} water_hits={len(hits)}",
        flush=True,
    )

    for p in PREVIEW.glob("Robert-Malark-Reference*.jpg"):
        p.unlink(missing_ok=True)

    stage = PREVIEW / "_film_unknown_staging" / "robert-malark-bw-water"
    stage.mkdir(parents=True, exist_ok=True)
    for p in stage.glob("*.jpg"):
        p.unlink(missing_ok=True)

    seen: set[str] = set()
    written = []
    for h in sorted(hits, key=lambda x: (-x["label_conf"], x["t"])):
        md = hashlib.md5(h["crop"]).hexdigest()
        if md in seen:
            continue
        seen.add(md)
        n = len(written) + 1
        dest = PREVIEW / f"Robert-Malark-Reference{n:02d}.jpg"
        dest.write_bytes(h["crop"])
        # full frame context for review
        (stage / f"context-t{int(h['t']):05d}-{n:02d}.jpg").write_bytes(h["full"])
        (stage / f"face-{n:02d}.jpg").write_bytes(h["crop"])
        written.append(
            {
                "path": dest.name,
                "t": h["t"],
                "label": h["label"],
                "conf": h["label_conf"],
                "labels": h["labels"],
            }
        )
        print(f"WROTE {dest.name} t={h['t']} {h['label']}@{h['label_conf']:.0f}", flush=True)
        if n >= 12:
            break

    meta = {
        "character": "Robert Malark",
        "actor": "Jeremy Craven",
        "cues": ["black_and_white", "male", "glass_or_drink", "painter"],
        "exclude": "Deborah Eisner (female, also drinks water in B&W)",
        "bw_frames": bw_frames,
        "male_bw_frames": male_bw,
        "hits": len(hits),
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
