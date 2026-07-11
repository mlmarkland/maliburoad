#!/usr/bin/env python3
"""Full-film character ref pass (pipeline E v2).

Rules (Principal):
  1. No posters/marketing key-art — film frames + Principal photo seeds only.
  2. Single-character refs are FACE CROPS of that character only.
  3. Distinction refs keep both faces when two principals co-appear
     (Sally+Dorothy women pair; Raymond+Hugo men pair).
  4. No fixed count of 10 — keep high-confidence (≥96%) diverse frames
     across the full runtime (min temporal spacing + aHash diversity).
  5. Soft max per character (default 24) to avoid thrash; stop early if
     film exhausted with good coverage.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE_KEY = "fan/film/source/MalibuRoad_MotionPicture.mp4"
GREEN_ROLE = "arn:aws:iam::371397508650:role/OrganizationAccountAccessRole"
COLLECTION = "maliburoad-char-identity-v3"
THRESH = 96.0
SOFT_MAX_PER_CHAR = 24
MIN_SECONDS_BETWEEN = 25.0  # diversity across film
SAMPLES = 280  # dense full-runtime grid
MAX_EDGE = 1600

MAIN_FOUR = (
    "raymond-forrester",
    "sally-dorsey",
    "dorothy-crowder",
    "hugo-von-brandt",
)
DISPLAY = {
    "raymond-forrester": "Raymond-Forrester",
    "sally-dorsey": "Sally-Dorsey",
    "dorothy-crowder": "Dorothy-Crowder",
    "hugo-von-brandt": "Hugo-Von-Brandt",
}
# Principal photo seeds that may not be film frames (allowed as identity anchors)
PRINCIPAL_SEED_GLOBS = {
    "raymond-forrester": [
        "Raymond-Forrester-Reference1.jpg",  # selfie (oriented)
        "RaymondForrester-Reference3.jpg",
        "Ramond-Forrester-Reference4.jpg",
        "Raymond-Forrester-Reference2.jpg",
        "Raymond-Forrester-Reference5.jpg",
        "raymond-forrester-reference6.jpeg",
    ],
    "sally-dorsey": [
        "Sally-Dorsey-Reference1.jpg",
        "Sally-Dorsey-Reference2.jpg",
        "Sally-Dorsey-Reference-3.jpg",
        "sally-dorsey-reference1.jpg",
    ],
    "dorothy-crowder": [
        "Dorothy-Crowder-Reference1.jpg",
        "Dorothy-Crowder-Reference2.jpg",
        "Dorothy-Crowder-Reference3.jpg",
        "Dorothy-Crowder-Reference4.jpg",
    ],
    "hugo-von-brandt": [
        "Hugo-Von-Brandt-Reference1.jpg",  # red carpet seed
    ],
}

DISTINCTION_PAIRS = {
    frozenset({"sally-dorsey", "dorothy-crowder"}): "Sally-Dorsey-Dorothy-Crowder",
    frozenset({"raymond-forrester", "hugo-von-brandt"}): "Raymond-Forrester-Hugo-Von-Brandt",
}

BAD_KEY = (
    "filmhub",
    "poster",
    "quad",
    "portrait-filmhub",
    "malibu-road-portrait",
    "malibu-road-quad",
    "title-card",
    "key-art",
)


def assume_green() -> None:
    import boto3

    if os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SESSION_TOKEN"):
        return
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "markland-deploy"))
    sts = session.client("sts")
    c = sts.assume_role(RoleArn=GREEN_ROLE, RoleSessionName="char-ref-full-film")["Credentials"]
    os.environ["AWS_ACCESS_KEY_ID"] = c["AccessKeyId"]
    os.environ["AWS_SECRET_ACCESS_KEY"] = c["SecretAccessKey"]
    os.environ["AWS_SESSION_TOKEN"] = c["SessionToken"]
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ.pop("AWS_PROFILE", None)


def rekog():
    import boto3

    return boto3.client("rekognition", region_name="us-east-1")


def s3c():
    import boto3

    return boto3.client("s3", region_name="us-east-1")


def to_jpeg(raw: bytes | None = None, path: Path | None = None, max_edge: int = MAX_EDGE) -> bytes:
    from PIL import Image, ImageOps

    if path is not None:
        raw = path.read_bytes()
    assert raw is not None
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img)  # fix upside-down Principal drops
    img = img.convert("RGB")
    w, h = img.size
    scale = min(1.0, max_edge / max(w, h))
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    quality = 90
    while quality >= 50:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        data = buf.getvalue()
        if len(data) <= 4_500_000:
            return data
        w, h = img.size
        img = img.resize((int(w * 0.85), int(h * 0.85)), Image.Resampling.LANCZOS)
        quality -= 10
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=50)
    return buf.getvalue()


def ahash(jpeg: bytes, hs: int = 8) -> int:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("L").resize((hs, hs), Image.Resampling.LANCZOS)
    px = list(img.getdata())
    avg = sum(px) / len(px)
    bits = 0
    for i, p in enumerate(px):
        if p >= avg:
            bits |= 1 << i
    return bits


def ham(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def is_posterish(jpeg: bytes) -> bool:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    if len(jpeg) < 12000:
        return True
    # illustrated key art: saturated warm blocks
    if len(jpeg) < 50000 and max(w, h) <= 1000:
        small = img.resize((48, 48))
        px = list(small.getdata())
        warm = sum(1 for r, g, b in px if r > 180 and g > 50 and b < 110)
        if warm > 48 * 48 * 0.28:
            return True
    return False


def crop_face(jpeg: bytes, bbox: dict, pad: float = 0.45) -> bytes | None:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    bw, bh = bbox["Width"] * w, bbox["Height"] * h
    left = max(0, bbox["Left"] * w - bw * pad)
    top = max(0, bbox["Top"] * h - bh * pad)
    right = min(w, (bbox["Left"] + bbox["Width"]) * w + bw * pad)
    bottom = min(h, (bbox["Top"] + bbox["Height"]) * h + bh * pad)
    if right - left < 40 or bottom - top < 40:
        return None
    face = img.crop((int(left), int(top), int(right), int(bottom)))
    # min useful identity crop
    if face.width < 48 or face.height < 48:
        return None
    buf = io.BytesIO()
    face.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def crop_union(jpeg: bytes, bboxes: list[dict], pad: float = 0.25) -> bytes | None:
    """Crop bounding box around multiple faces for distinction refs."""
    from PIL import Image

    if not bboxes:
        return None
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    left = min(b["Left"] for b in bboxes) * w
    top = min(b["Top"] for b in bboxes) * h
    right = max(b["Left"] + b["Width"] for b in bboxes) * w
    bottom = max(b["Top"] + b["Height"] for b in bboxes) * h
    # pad
    pw = (right - left) * pad
    ph = (bottom - top) * pad
    left = max(0, left - pw)
    top = max(0, top - ph)
    right = min(w, right + pw)
    bottom = min(h, bottom + ph)
    if right - left < 60 or bottom - top < 60:
        return None
    region = img.crop((int(left), int(top), int(right), int(bottom)))
    buf = io.BytesIO()
    region.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def ffmpeg_bin() -> str:
    for c in [ROOT / "scripts/tools/ffmpeg/bin/ffmpeg.exe", Path(r"C:\ffmpeg\bin\ffmpeg.exe")]:
        if c.exists():
            return str(c)
    raise FileNotFoundError("ffmpeg")


def ffprobe_bin(ff: str) -> str:
    return ff.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe")


def ensure_collection() -> None:
    from botocore.exceptions import ClientError

    client = rekog()
    try:
        client.delete_collection(CollectionId=COLLECTION)
    except ClientError:
        pass
    client.create_collection(CollectionId=COLLECTION)
    print(f"collection {COLLECTION} ready", flush=True)


def enroll_seed(jpeg: bytes, ext_id: str) -> int:
    client = rekog()
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
    except Exception:
        det = {}
    faces = det.get("FaceDetails") or []
    payload = jpeg
    if faces:
        faces = sorted(
            faces, key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"], reverse=True
        )
        crop = crop_face(jpeg, faces[0]["BoundingBox"], pad=0.5)
        if crop:
            payload = crop
    try:
        resp = client.index_faces(
            CollectionId=COLLECTION,
            Image={"Bytes": payload},
            ExternalImageId=ext_id[:255],
            MaxFaces=1,
            QualityFilter="NONE",
        )
        return len(resp.get("FaceRecords") or [])
    except Exception as exc:
        print(f"  enroll fail {ext_id}: {exc}", flush=True)
        return 0


def load_principal_seeds() -> dict[str, list[bytes]]:
    """Prefer known Principal filenames; fallback to any non-film-intermediate with face."""
    out: dict[str, list[bytes]] = {s: [] for s in MAIN_FOUR}
    for slug, names in PRINCIPAL_SEED_GLOBS.items():
        for name in names:
            p = PREVIEW / name
            if not p.exists():
                continue
            try:
                jpeg = to_jpeg(path=p)
            except Exception:
                continue
            if is_posterish(jpeg):
                print(f"  skip posterish seed {name}", flush=True)
                continue
            out[slug].append(jpeg)
    # also keep explicit distinction principal image as seed for BOTH women
    dist = PREVIEW / "Sally-Dorsey-Dorothy-Crowder-Profile-Distinction-Reference1.jpg"
    if dist.exists():
        try:
            jpeg = to_jpeg(path=dist)
            # enroll both faces later via dual detect; store under dual tag
            out.setdefault("_women_distinction", []).append(jpeg)
        except Exception:
            pass
    return out


def match_all_faces(jpeg: bytes) -> list[dict[str, Any]]:
    """Detect every face, crop, search collection; return hits ≥ THRESH."""
    client = rekog()
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
    except Exception:
        return []
    hits = []
    for fd in det.get("FaceDetails") or []:
        bbox = fd["BoundingBox"]
        crop = crop_face(jpeg, bbox, pad=0.45)
        if not crop:
            continue
        try:
            resp = client.search_faces_by_image(
                CollectionId=COLLECTION,
                Image={"Bytes": crop},
                FaceMatchThreshold=THRESH,
                MaxFaces=3,
            )
        except Exception:
            continue
        matches = resp.get("FaceMatches") or []
        if not matches:
            continue
        best = max(matches, key=lambda m: m.get("Similarity") or 0)
        sim = float(best.get("Similarity") or 0)
        if sim < THRESH:
            continue
        ext = (best.get("Face") or {}).get("ExternalImageId") or ""
        slug = ext.split("__")[0] if ext else ""
        # normalize
        if slug.startswith("raymond") or "forrester" in slug:
            slug = "raymond-forrester"
        elif slug.startswith("sally") or "dorsey" in slug:
            slug = "sally-dorsey"
        elif slug.startswith("dorothy") or "crowder" in slug:
            slug = "dorothy-crowder"
        elif slug.startswith("hugo") or "brandt" in slug:
            slug = "hugo-von-brandt"
        if slug not in MAIN_FOUR:
            continue
        gender = (fd.get("Gender") or {}).get("Value")
        hits.append(
            {
                "slug": slug,
                "similarity": sim,
                "bbox": bbox,
                "crop": crop,
                "gender": gender,
            }
        )
    # one hit per slug (best sim)
    by_slug: dict[str, dict] = {}
    for h in hits:
        prev = by_slug.get(h["slug"])
        if prev is None or h["similarity"] > prev["similarity"]:
            by_slug[h["slug"]] = h
    return list(by_slug.values())


def diverse_enough(
    jpeg: bytes,
    t: float,
    *,
    hashes: list[int],
    times: list[float],
    min_sec: float = MIN_SECONDS_BETWEEN,
    max_ham: int = 8,
) -> bool:
    if any(abs(t - tt) < min_sec for tt in times):
        return False
    h = ahash(jpeg)
    if any(ham(h, prev) <= max_ham for prev in hashes):
        return False
    return True


def archive_old_refs() -> Path:
    """Move old numbered refs / intermediates out of the way (keep Principal distinction + seeds)."""
    archive = PREVIEW / "_archive_pre_fullfilm"
    archive.mkdir(exist_ok=True)
    keep_names = {
        "Sally-Dorsey-Dorothy-Crowder-Profile-Distinction-Reference1.jpg",
        "IDENTITY-MAIN-FOUR-INDEX.json",
        "PREVIEW-INDEX.json",
    }
    # keep principal seed originals that we will re-read
    for names in PRINCIPAL_SEED_GLOBS.values():
        keep_names.update(names)
    keep_names.add("Old-Wise-Reference1.jpg")
    keep_names.add("Paul-Garcon-Reference1.jpg")
    moved = 0
    for p in list(PREVIEW.iterdir()):
        if not p.is_file():
            continue
        if p.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        if p.name in keep_names:
            continue
        # archive intermediates and old Reference sets
        dest = archive / p.name
        if dest.exists():
            dest = archive / f"{p.stem}_{p.stat().st_size}{p.suffix}"
        try:
            shutil.move(str(p), str(dest))
            moved += 1
        except Exception:
            pass
    print(f"archived {moved} files → {archive}", flush=True)
    return archive


def write_single_ref(slug: str, crop_jpeg: bytes, n: int, meta: dict) -> Path:
    display = DISPLAY[slug]
    dest = PREVIEW / f"{display}-Reference{n:02d}.jpg"
    dest.write_bytes(crop_jpeg)
    # sidecar meta optional in index only
    return dest


def write_distinction(pair_key: frozenset[str], jpeg: bytes, n: int) -> Path:
    label = DISTINCTION_PAIRS[pair_key]
    dest = PREVIEW / f"{label}-Distinction-Reference{n:02d}.jpg"
    dest.write_bytes(jpeg)
    return dest


def main() -> int:
    assume_green()
    PREVIEW.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "threshold": THRESH,
        "samples": SAMPLES,
        "soft_max_per_char": SOFT_MAX_PER_CHAR,
        "min_seconds_between": MIN_SECONDS_BETWEEN,
        "rules": [
            "no_poster_marketing",
            "single_char_face_crop_only",
            "distinction_pairs_women_and_men",
            "no_fixed_count_of_10",
            "full_film_coverage",
        ],
    }

    # 1) archive old multi-person uncropped / poster polluted set
    archive_old_refs()

    # 2) load + enroll seeds
    seeds = load_principal_seeds()
    ensure_collection()
    enroll_log = []
    for slug in MAIN_FOUR:
        jpegs = seeds.get(slug) or []
        if not jpegs:
            print(f"WARNING: no seeds for {slug}", flush=True)
        for i, jpeg in enumerate(jpegs, 1):
            # store seed as face-cropped Reference01 seed files immediately
            n_faces = enroll_seed(jpeg, f"{slug}__seed{i:02d}")
            enroll_log.append({"slug": slug, "i": i, "faces": n_faces, "bytes": len(jpeg)})
            print(f"  enroll {slug} seed{i} faces={n_faces} bytes={len(jpeg)}", flush=True)
    # enroll both faces from women distinction
    for jpeg in seeds.get("_women_distinction") or []:
        client = rekog()
        try:
            det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            faces = det.get("FaceDetails") or []
            faces = sorted(
                faces, key=lambda f: f["BoundingBox"]["Left"]
            )  # left=Sally dark, right=Dorothy blonde typically
            # map by position for this known plate
            for idx, fd in enumerate(faces[:2]):
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.5)
                if not crop:
                    continue
                # left face → sally, right → dorothy (Principal distinction plate)
                slug = "sally-dorsey" if idx == 0 else "dorothy-crowder"
                enroll_seed(crop, f"{slug}__distseed{idx+1}")
                print(f"  enroll distinction face → {slug}", flush=True)
        except Exception as exc:
            print(f"  distinction enroll fail: {exc}", flush=True)

    report["enroll"] = enroll_log

    # Write principal seeds as face-crop Reference files first
    single_refs: dict[str, list[dict]] = {s: [] for s in MAIN_FOUR}
    hashes: dict[str, list[int]] = {s: [] for s in MAIN_FOUR}
    times: dict[str, list[float]] = {s: [] for s in MAIN_FOUR}
    md5s: dict[str, set[str]] = {s: set() for s in MAIN_FOUR}

    for slug in MAIN_FOUR:
        for jpeg in seeds.get(slug) or []:
            # face crop largest face
            client = rekog()
            try:
                det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
                faces = det.get("FaceDetails") or []
            except Exception:
                faces = []
            crop = None
            if faces:
                faces = sorted(
                    faces,
                    key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"],
                    reverse=True,
                )
                crop = crop_face(jpeg, faces[0]["BoundingBox"], pad=0.5)
            payload = crop or jpeg
            if is_posterish(payload):
                continue
            md = hashlib.md5(payload).hexdigest()
            if md in md5s[slug]:
                continue
            n = len(single_refs[slug]) + 1
            path = write_single_ref(slug, payload, n, {"source": "principal_seed"})
            single_refs[slug].append(
                {
                    "path": path.name,
                    "source": "principal_seed",
                    "similarity": 100.0,
                    "kind": "single_face_crop",
                    "bytes": len(payload),
                }
            )
            md5s[slug].add(md)
            hashes[slug].append(ahash(payload))
            times[slug].append(-999.0)  # seeds don't consume film spacing
            print(f"  seed ref {path.name}", flush=True)

    # preserve Principal women distinction as Distinction-Reference01
    dist_path = PREVIEW / "Sally-Dorsey-Dorothy-Crowder-Profile-Distinction-Reference1.jpg"
    distinction_refs: list[dict] = []
    if dist_path.exists():
        # already kept; also copy to numbered scheme
        data = to_jpeg(path=dist_path)
        ddest = write_distinction(frozenset({"sally-dorsey", "dorothy-crowder"}), data, 1)
        distinction_refs.append(
            {
                "path": ddest.name,
                "pair": ["sally-dorsey", "dorothy-crowder"],
                "source": "principal",
                "kind": "distinction",
            }
        )
        print(f"  distinction {ddest.name}", flush=True)

    # 3) full film sample
    ff = ffmpeg_bin()
    url = s3c().generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE_KEY}, ExpiresIn=10800
    )
    try:
        probe = subprocess.run(
            [
                ffprobe_bin(ff),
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
    step = duration / (SAMPLES + 1)
    print(f"film duration={duration:.1f}s step={step:.1f}s samples={SAMPLES}", flush=True)

    film_hits = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(SAMPLES):
            t = step * (i + 1)
            # stop if all chars at soft max
            if all(len(single_refs[s]) >= SOFT_MAX_PER_CHAR for s in MAIN_FOUR):
                print("all chars at soft max — stop film scan", flush=True)
                break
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
                jpeg = to_jpeg(path=out)
            except Exception:
                continue
            if is_posterish(jpeg):
                continue

            hits = match_all_faces(jpeg)
            if not hits:
                if (i + 1) % 40 == 0:
                    print(
                        f"  …{i+1}/{SAMPLES} t={t:.0f}s singles={[len(single_refs[s]) for s in MAIN_FOUR]} dist={len(distinction_refs)}",
                        flush=True,
                    )
                continue

            film_hits += 1
            hit_slugs = {h["slug"] for h in hits}

            # Distinction: two principals of a known pair both present
            for pair, label in DISTINCTION_PAIRS.items():
                if pair.issubset(hit_slugs):
                    pair_hits = [h for h in hits if h["slug"] in pair]
                    union = crop_union(jpeg, [h["bbox"] for h in pair_hits], pad=0.3)
                    if not union:
                        continue
                    # diversity on distinction set
                    if any(
                        ham(ahash(union), ahash(to_jpeg(path=PREVIEW / d["path"]))) <= 8
                        for d in distinction_refs
                        if (PREVIEW / d["path"]).exists()
                        and set(d.get("pair") or []) == set(pair)
                    ):
                        continue
                    n = sum(1 for d in distinction_refs if set(d.get("pair") or []) == set(pair)) + 1
                    if n > 12:
                        continue
                    # also min time if we tracked
                    path = write_distinction(pair, union, n)
                    distinction_refs.append(
                        {
                            "path": path.name,
                            "pair": sorted(pair),
                            "timecode_sec": round(t, 2),
                            "similarities": {h["slug"]: h["similarity"] for h in pair_hits},
                            "kind": "distinction",
                            "source": "film",
                        }
                    )
                    print(
                        f"  DIST t={t:.0f}s {label} sims={[round(h['similarity'],1) for h in pair_hits]} → {path.name}",
                        flush=True,
                    )

            # Single face crops per hit
            for h in hits:
                slug = h["slug"]
                if len(single_refs[slug]) >= SOFT_MAX_PER_CHAR:
                    continue
                crop = h["crop"]
                if not diverse_enough(crop, t, hashes=hashes[slug], times=times[slug]):
                    continue
                md = hashlib.md5(crop).hexdigest()
                if md in md5s[slug]:
                    continue
                n = len(single_refs[slug]) + 1
                path = write_single_ref(
                    slug,
                    crop,
                    n,
                    {"timecode": t, "sim": h["similarity"]},
                )
                single_refs[slug].append(
                    {
                        "path": path.name,
                        "timecode_sec": round(t, 2),
                        "similarity": h["similarity"],
                        "kind": "single_face_crop",
                        "source": "film",
                        "gender": h.get("gender"),
                        "bytes": len(crop),
                    }
                )
                md5s[slug].add(md)
                hashes[slug].append(ahash(crop))
                times[slug].append(t)
                # strengthen collection with new crop
                try:
                    enroll_seed(crop, f"{slug}__film{n:02d}")
                except Exception:
                    pass
                print(
                    f"  + {slug} t={t:.0f}s sim={h['similarity']:.1f} → {path.name}",
                    flush=True,
                )

    # 4) also scan scene thumbs (real film frames only) for more diversity
    print("scanning scene thumbs…", flush=True)
    from app.agent_curation.rekognition_faces import load_image_jpeg_bytes

    keys = []
    token = None
    while len(keys) < 400:
        kwargs: dict[str, Any] = {"Bucket": BUCKET, "Prefix": "fan/thumbs/", "MaxKeys": 200}
        if token:
            kwargs["ContinuationToken"] = token
        resp = s3c().list_objects_v2(**kwargs)
        for obj in resp.get("Contents") or []:
            k = obj["Key"]
            kl = k.lower()
            if not kl.endswith((".webp", ".jpg", ".jpeg", ".png")):
                continue
            if any(b in kl for b in BAD_KEY):
                continue
            if "scene-" not in kl:
                continue
            keys.append(k)
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")
    print(f"  scene thumbs={len(keys)}", flush=True)
    for key in keys:
        if all(len(single_refs[s]) >= SOFT_MAX_PER_CHAR for s in MAIN_FOUR):
            break
        raw = load_image_jpeg_bytes(bucket=BUCKET, key=key)
        if not raw:
            continue
        jpeg = to_jpeg(raw=raw)
        if is_posterish(jpeg):
            continue
        hits = match_all_faces(jpeg)
        hit_slugs = {h["slug"] for h in hits}
        for pair in DISTINCTION_PAIRS:
            if pair.issubset(hit_slugs):
                pair_hits = [h for h in hits if h["slug"] in pair]
                union = crop_union(jpeg, [h["bbox"] for h in pair_hits], pad=0.3)
                if not union:
                    continue
                n = sum(1 for d in distinction_refs if set(d.get("pair") or []) == set(pair)) + 1
                if n > 12:
                    continue
                path = write_distinction(pair, union, n)
                distinction_refs.append(
                    {
                        "path": path.name,
                        "pair": sorted(pair),
                        "source_key": key,
                        "kind": "distinction",
                        "source": "thumb",
                        "similarities": {h["slug"]: h["similarity"] for h in pair_hits},
                    }
                )
                print(f"  DIST thumb {path.name}", flush=True)
        for h in hits:
            slug = h["slug"]
            if len(single_refs[slug]) >= SOFT_MAX_PER_CHAR:
                continue
            # use synthetic time from scene number for spacing
            m = re.search(r"scene-(\d+)", key, re.I)
            t_syn = float(m.group(1)) * 30.0 if m else 0.0
            crop = h["crop"]
            if not diverse_enough(crop, t_syn, hashes=hashes[slug], times=times[slug], min_sec=15.0):
                continue
            md = hashlib.md5(crop).hexdigest()
            if md in md5s[slug]:
                continue
            n = len(single_refs[slug]) + 1
            path = write_single_ref(slug, crop, n, {"source": key})
            single_refs[slug].append(
                {
                    "path": path.name,
                    "source_key": key,
                    "similarity": h["similarity"],
                    "kind": "single_face_crop",
                    "source": "thumb",
                    "bytes": len(crop),
                }
            )
            md5s[slug].add(md)
            hashes[slug].append(ahash(crop))
            times[slug].append(t_syn)
            print(f"  + {slug} thumb sim={h['similarity']:.1f} → {path.name}", flush=True)

    report["film_frames_with_hits"] = film_hits
    report["singles"] = {s: single_refs[s] for s in MAIN_FOUR}
    report["counts"] = {s: len(single_refs[s]) for s in MAIN_FOUR}
    report["distinction"] = distinction_refs
    report["distinction_count"] = len(distinction_refs)
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["total_singles"] = sum(report["counts"].values())
    idx = PREVIEW / "IDENTITY-FULLFILM-PASS.json"
    idx.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "counts": report["counts"],
                "total_singles": report["total_singles"],
                "distinction": report["distinction_count"],
            },
            indent=2,
        ),
        flush=True,
    )
    print(f"wrote {idx}", flush=True)
    # success if each char has at least a few high-conf refs
    ok = all(report["counts"].get(s, 0) >= 5 for s in MAIN_FOUR)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
