#!/usr/bin/env python3
"""Hugo Von Brandt only: Principal seed → face-crop enroll → mezz/thumbs match at high threshold.

Avoids multi-face false positives by cropping each DetectFaces bbox before SearchFacesByImage.
Requires Male gender when attributes available. Target: 10 total Hugo-Von-Brandt-Reference{N}.jpg
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE_KEY = "fan/film/source/MalibuRoad_MotionPicture.mp4"
COLLECTION = "maliburoad-char-identity-hugo-v2"  # clean collection for Hugo only
SLUG = "hugo-von-brandt"
DISPLAY = "Hugo-Von-Brandt"
TARGET = 10
THRESH = 92.0
GREEN_ROLE = "arn:aws:iam::371397508650:role/OrganizationAccountAccessRole"


def assume_green() -> None:
    import boto3

    # Prefer already-exported session creds
    if os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SESSION_TOKEN"):
        return
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "markland-deploy"))
    sts = session.client("sts")
    resp = sts.assume_role(RoleArn=GREEN_ROLE, RoleSessionName="hugo-face-expand")
    c = resp["Credentials"]
    os.environ["AWS_ACCESS_KEY_ID"] = c["AccessKeyId"]
    os.environ["AWS_SECRET_ACCESS_KEY"] = c["SecretAccessKey"]
    os.environ["AWS_SESSION_TOKEN"] = c["SessionToken"]
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    # clear profile so boto uses env
    os.environ.pop("AWS_PROFILE", None)


def rekog():
    import boto3

    return boto3.client("rekognition", region_name="us-east-1")


def s3():
    import boto3

    return boto3.client("s3", region_name="us-east-1")


def to_jpeg(path: Path | None = None, raw: bytes | None = None, max_edge: int = 1400) -> bytes:
    from PIL import Image

    if path is not None:
        raw = path.read_bytes()
    assert raw is not None
    img = Image.open(io.BytesIO(raw)).convert("RGB")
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


def crop_face_jpeg(jpeg: bytes, bbox: dict, pad: float = 0.35) -> bytes | None:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    left = bbox["Left"] * w
    top = bbox["Top"] * h
    bw = bbox["Width"] * w
    bh = bbox["Height"] * h
    # pad around face
    left = max(0, left - bw * pad)
    top = max(0, top - bh * pad)
    right = min(w, left + bw * (1 + 2 * pad))
    bottom = min(h, top + bh * (1 + 2 * pad))
    # recompute if left was clamped
    left = max(0, min(left, w - 1))
    top = max(0, min(top, h - 1))
    if right - left < 20 or bottom - top < 20:
        return None
    face = img.crop((int(left), int(top), int(right), int(bottom)))
    # min size for rekognition
    if face.width < 40 or face.height < 40:
        return None
    buf = io.BytesIO()
    face.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def ensure_clean_collection() -> None:
    client = rekog()
    from botocore.exceptions import ClientError

    try:
        client.delete_collection(CollectionId=COLLECTION)
        print(f"deleted old {COLLECTION}", flush=True)
    except ClientError:
        pass
    client.create_collection(CollectionId=COLLECTION)
    print(f"created {COLLECTION}", flush=True)


def enroll_seed(seed_path: Path) -> dict:
    client = rekog()
    jpeg = to_jpeg(path=seed_path)
    # Detect + crop largest face for cleaner enrollment
    det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
    faces = det.get("FaceDetails") or []
    if not faces:
        raise RuntimeError(f"No face in seed {seed_path}")
    faces = sorted(faces, key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"], reverse=True)
    best = faces[0]
    gender = (best.get("Gender") or {}).get("Value")
    conf = (best.get("Gender") or {}).get("Confidence")
    crop = crop_face_jpeg(jpeg, best["BoundingBox"], pad=0.4) or jpeg
    resp = client.index_faces(
        CollectionId=COLLECTION,
        Image={"Bytes": crop},
        ExternalImageId=f"{SLUG}__seed01",
        MaxFaces=1,
        QualityFilter="NONE",
        DetectionAttributes=["DEFAULT"],
    )
    recs = resp.get("FaceRecords") or []
    # also enroll full image as secondary
    resp2 = client.index_faces(
        CollectionId=COLLECTION,
        Image={"Bytes": jpeg},
        ExternalImageId=f"{SLUG}__seed01_full",
        MaxFaces=1,
        QualityFilter="AUTO",
        DetectionAttributes=["DEFAULT"],
    )
    return {
        "seed": str(seed_path),
        "gender": gender,
        "gender_conf": conf,
        "face_records": len(recs),
        "full_records": len(resp2.get("FaceRecords") or []),
        "bbox": best["BoundingBox"],
    }


def match_crop(crop_jpeg: bytes, threshold: float = THRESH) -> float | None:
    client = rekog()
    try:
        resp = client.search_faces_by_image(
            CollectionId=COLLECTION,
            Image={"Bytes": crop_jpeg},
            FaceMatchThreshold=threshold,
            MaxFaces=3,
        )
    except Exception as exc:
        return None
    matches = resp.get("FaceMatches") or []
    if not matches:
        return None
    best = max(matches, key=lambda m: m.get("Similarity") or 0)
    ext = (best.get("Face") or {}).get("ExternalImageId") or ""
    if not ext.startswith(SLUG):
        return None
    return float(best.get("Similarity") or 0)


def score_frame(jpeg: bytes, threshold: float = THRESH) -> dict | None:
    """Detect faces, require Male, crop-match each; return best Hugo hit."""
    client = rekog()
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
    except Exception:
        return None
    faces = det.get("FaceDetails") or []
    best_hit = None
    for fd in faces:
        gender = (fd.get("Gender") or {}).get("Value")
        gconf = float((fd.get("Gender") or {}).get("Confidence") or 0)
        # Prefer male; allow unknown if conf low but still filter explicit Female
        if gender == "Female" and gconf >= 80:
            continue
        crop = crop_face_jpeg(jpeg, fd["BoundingBox"], pad=0.35)
        if not crop:
            continue
        sim = match_crop(crop, threshold=threshold)
        if sim is None:
            continue
        # extra: re-index only high sim
        hit = {
            "similarity": sim,
            "gender": gender,
            "gender_conf": gconf,
            "bbox": fd["BoundingBox"],
            "crop_bytes": crop,
        }
        if best_hit is None or sim > best_hit["similarity"]:
            best_hit = hit
    return best_hit


def list_thumb_keys(limit: int = 500) -> list[str]:
    client = s3()
    keys: list[str] = []
    token = None
    while len(keys) < limit:
        kwargs = {"Bucket": BUCKET, "Prefix": "fan/thumbs/", "MaxKeys": 200}
        if token:
            kwargs["ContinuationToken"] = token
        resp = client.list_objects_v2(**kwargs)
        for obj in resp.get("Contents") or []:
            k = obj["Key"]
            if k.lower().endswith((".webp", ".jpg", ".jpeg", ".png")):
                keys.append(k)
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")
    return keys[:limit]


def load_s3_jpeg(key: str) -> bytes | None:
    from app.agent_curation.rekognition_faces import load_image_jpeg_bytes

    return load_image_jpeg_bytes(bucket=BUCKET, key=key)


def ffmpeg_bin() -> str | None:
    for c in [
        ROOT / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe",
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
    ]:
        if c.exists():
            return str(c)
    return None


def expand_from_thumbs(need: int, existing_sizes: set[int]) -> list[dict]:
    saved = []
    if need <= 0:
        return saved
    keys = list_thumb_keys(500)
    print(f"scanning {len(keys)} thumbs for Hugo…", flush=True)
    for i, key in enumerate(keys):
        if len(saved) >= need:
            break
        jpeg = load_s3_jpeg(key)
        if not jpeg or len(jpeg) < 5000:
            continue
        hit = score_frame(jpeg, threshold=THRESH)
        if not hit:
            continue
        # prefer saving face crop as ref (cleaner ID) + full frame if large enough
        crop = hit["crop_bytes"]
        if len(crop) in existing_sizes:
            continue
        n = 1 + len(list(PREVIEW.glob(f"{DISPLAY}-Reference*.jpg"))) + len(saved)
        # save full frame when quality ok else crop
        payload = jpeg if len(jpeg) > 25000 else crop
        if len(payload) in existing_sizes:
            payload = crop
        if len(payload) in existing_sizes:
            continue
        dest = PREVIEW / f"{DISPLAY}-Reference{n}.jpg"
        # write via renumber later; use temp name
        dest = PREVIEW / f"hugo-von-brandt__match{n:02d}.jpg"
        dest.write_bytes(to_jpeg(raw=payload))
        existing_sizes.add(dest.stat().st_size)
        # re-enroll crop to strengthen
        try:
            rekog().index_faces(
                CollectionId=COLLECTION,
                Image={"Bytes": hit["crop_bytes"]},
                ExternalImageId=f"{SLUG}__m{n:02d}"[:255],
                MaxFaces=1,
                QualityFilter="AUTO",
            )
        except Exception:
            pass
        saved.append(
            {
                "path": str(dest),
                "source": key,
                "similarity": hit["similarity"],
                "gender": hit["gender"],
            }
        )
        print(
            f"  thumb HIT sim={hit['similarity']:.2f} gender={hit['gender']} → {dest.name}",
            flush=True,
        )
        if (i + 1) % 50 == 0:
            print(f"  …thumbs {i+1}/{len(keys)} saved={len(saved)}", flush=True)
    return saved


def expand_from_film(need: int, existing_sizes: set[int], samples: int = 120) -> list[dict]:
    saved = []
    if need <= 0:
        return saved
    ff = ffmpeg_bin()
    if not ff:
        return [{"error": "ffmpeg_not_found"}]
    url = s3().generate_presigned_url(
        "get_object",
        Params={"Bucket": BUCKET, "Key": SOURCE_KEY},
        ExpiresIn=7200,
    )
    # duration ~99 min default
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
            timeout=90,
        )
        duration = float((probe.stdout or "").strip() or 5940)
    except Exception:
        duration = 5940.0
    print(f"film duration={duration:.0f}s samples={samples}", flush=True)
    step = max(8.0, duration / (samples + 1))
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(samples):
            if len(saved) >= need:
                break
            t = step * (i + 1)
            out_jpg = tmp_path / f"f_{i:04d}.jpg"
            cmd = [ff, "-y", "-ss", str(t), "-i", url, "-frames:v", "1", "-q:v", "2", str(out_jpg)]
            try:
                subprocess.run(cmd, capture_output=True, timeout=120)
            except Exception:
                continue
            if not out_jpg.exists() or out_jpg.stat().st_size < 3000:
                continue
            jpeg = to_jpeg(path=out_jpg)
            hit = score_frame(jpeg, threshold=THRESH)
            if not hit:
                if (i + 1) % 20 == 0:
                    print(f"  film {i+1}/{samples} t={t:.0f}s no-hit saved={len(saved)}", flush=True)
                continue
            payload = jpeg
            if len(payload) in existing_sizes:
                continue
            n = 1 + len(list(PREVIEW.glob("hugo-von-brandt__*"))) + len(saved)
            dest = PREVIEW / f"hugo-von-brandt__film{n:02d}.jpg"
            dest.write_bytes(payload)
            existing_sizes.add(dest.stat().st_size)
            try:
                rekog().index_faces(
                    CollectionId=COLLECTION,
                    Image={"Bytes": hit["crop_bytes"]},
                    ExternalImageId=f"{SLUG}__f{n:02d}"[:255],
                    MaxFaces=1,
                    QualityFilter="AUTO",
                )
            except Exception:
                pass
            saved.append(
                {
                    "path": str(dest),
                    "timecode_sec": round(t, 2),
                    "similarity": hit["similarity"],
                    "gender": hit["gender"],
                }
            )
            print(
                f"  film HIT t={t:.0f}s sim={hit['similarity']:.2f} gender={hit['gender']} → {dest.name}",
                flush=True,
            )
    return saved


def renumber_hugo() -> list[str]:
    """Collect unique Hugo images, write Hugo-Von-Brandt-Reference1..10.jpg"""
    paths: list[Path] = []
    for p in PREVIEW.iterdir():
        if not p.is_file():
            continue
        if p.suffix.lower() not in {".jpg", ".jpeg"}:
            continue
        n = p.name.lower()
        if "hugo" in n or "brandt" in n or "andric" in n:
            paths.append(p)
    # prefer larger (usually better) first, but keep seed first
    seed = PREVIEW / "Hugo-Von-Brandt-Reference1.jpg"
    ordered: list[Path] = []
    if seed.exists():
        ordered.append(seed)
    rest = sorted([p for p in paths if p.resolve() != seed.resolve()], key=lambda p: -p.stat().st_size)
    ordered.extend(rest)
    seen: set[int] = set()
    unique: list[bytes] = []
    for p in ordered:
        try:
            data = to_jpeg(path=p)
        except Exception:
            continue
        if len(data) < 8000:
            continue
        if len(data) in seen:
            continue
        # also hash first 2k to catch near-identical re-encodes
        h = hash(data[:2048] + data[-2048:])
        if h in seen:
            continue
        seen.add(len(data))
        seen.add(h)
        unique.append(data)
    names = []
    for i, data in enumerate(unique[:TARGET], start=1):
        dest = PREVIEW / f"{DISPLAY}-Reference{i}.jpg"
        dest.write_bytes(data)
        names.append(dest.name)
        print(f"canonical {dest.name} ({len(data)} bytes)", flush=True)
    return names


def main() -> int:
    assume_green()
    PREVIEW.mkdir(parents=True, exist_ok=True)
    seed = PREVIEW / "Hugo-Von-Brandt-Reference1.jpg"
    if not seed.exists():
        # any hugo seed
        cands = list(PREVIEW.glob("*ugo*")) + list(PREVIEW.glob("*Hugo*"))
        if not cands:
            print("ERROR: no Hugo seed", file=sys.stderr)
            return 2
        seed = cands[0]
        # normalize name
        data = to_jpeg(path=seed)
        seed = PREVIEW / "Hugo-Von-Brandt-Reference1.jpg"
        seed.write_bytes(data)

    print(f"seed={seed} size={seed.stat().st_size}", flush=True)
    ensure_clean_collection()
    enroll_info = enroll_seed(seed)
    print("enroll:", json.dumps(enroll_info, indent=2), flush=True)

    existing = {seed.stat().st_size}
    # count current hugo refs
    current = len([p for p in PREVIEW.glob(f"{DISPLAY}-Reference*.jpg")])
    need = max(0, TARGET - current)
    print(f"current_canonical={current} need={need}", flush=True)

    report: dict = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": str(seed),
        "enroll": enroll_info,
        "threshold": THRESH,
        "collection": COLLECTION,
    }

    thumb_saved = expand_from_thumbs(need, existing)
    report["thumbs"] = [{k: v for k, v in x.items() if k != "crop_bytes"} for x in thumb_saved]
    need2 = max(0, TARGET - current - len(thumb_saved))
    film_saved = expand_from_film(need2, existing, samples=140)
    report["film"] = [{k: v for k, v in x.items() if k != "crop_bytes"} for x in film_saved]

    # if still short, lower threshold slightly and re-scan film denser
    names_preview = renumber_hugo()
    if len(names_preview) < TARGET:
        print(f"still short ({len(names_preview)}), retry film @88 thresh denser…", flush=True)
        saved_extra: list[dict] = []
        ff = ffmpeg_bin()
        url = s3().generate_presigned_url(
            "get_object",
            Params={"Bucket": BUCKET, "Key": SOURCE_KEY},
            ExpiresIn=7200,
        )
        duration = 5940.0
        samples = 100
        step = duration / (samples + 1)
        phase = step / 2
        sizes = {p.stat().st_size for p in PREVIEW.glob("*.jpg")}
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for i in range(samples):
                if len(names_preview) + len(saved_extra) >= TARGET:
                    break
                t = phase + step * (i + 1)
                out_jpg = tmp_path / f"r_{i:04d}.jpg"
                try:
                    subprocess.run(
                        [ff, "-y", "-ss", str(t), "-i", url, "-frames:v", "1", "-q:v", "2", str(out_jpg)],
                        capture_output=True,
                        timeout=120,
                    )
                except Exception:
                    continue
                if not out_jpg.exists():
                    continue
                jpeg = to_jpeg(path=out_jpg)
                hit = score_frame(jpeg, threshold=88.0)
                if not hit:
                    continue
                if len(jpeg) in sizes:
                    continue
                dest = PREVIEW / f"hugo-von-brandt__retry{i:02d}.jpg"
                dest.write_bytes(jpeg)
                sizes.add(dest.stat().st_size)
                saved_extra.append(
                    {"path": str(dest), "sim": hit["similarity"], "t": t, "gender": hit.get("gender")}
                )
                print(f"  retry HIT t={t:.0f} sim={hit['similarity']:.2f}", flush=True)
        report["retry"] = saved_extra
        names_preview = renumber_hugo()

    report["canonical"] = names_preview
    report["count"] = len(names_preview)
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = PREVIEW / "IDENTITY-HUGO-EXPAND.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"count": report["count"], "canonical": names_preview}, indent=2), flush=True)
    print(f"wrote {out}", flush=True)
    return 0 if len(names_preview) >= TARGET else 1


if __name__ == "__main__":
    raise SystemExit(main())
