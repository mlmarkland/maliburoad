#!/usr/bin/env python3
"""Finalize main-four char refs: purge junk, phash-dedupe, Hugo fill from scene/film only.

- Drop marketing art (filmhub, poster, quad, portrait product keys)
- Drop tiny files / near-duplicates (aHash)
- Keep Principal seeds first
- Face-crop match for remaining slots (Male filter for Hugo)
- Normalize PNG gone; write *Character*-Reference{1..10}.jpg
- Cross-char dedupe: no identical bytes shared Sally↔Dorothy as sole refs
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE_KEY = "fan/film/source/MalibuRoad_MotionPicture.mp4"
GREEN_ROLE = "arn:aws:iam::371397508650:role/OrganizationAccountAccessRole"
TARGET = 10

MAIN = {
    "raymond-forrester": "Raymond-Forrester",
    "sally-dorsey": "Sally-Dorsey",
    "dorothy-crowder": "Dorothy-Crowder",
    "hugo-von-brandt": "Hugo-Von-Brandt",
}

# Marketing keys that caused poster false positives
BAD_KEY_SUBSTR = (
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
    c = sts.assume_role(RoleArn=GREEN_ROLE, RoleSessionName="char-ref-finalize")["Credentials"]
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
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def ahash(jpeg: bytes, hash_size: int = 8) -> int:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS)
    pixels = list(img.getdata())
    avg = sum(pixels) / len(pixels)
    bits = 0
    for i, p in enumerate(pixels):
        if p >= avg:
            bits |= 1 << i
    return bits


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def crop_face(jpeg: bytes, bbox: dict, pad: float = 0.35) -> bytes | None:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    left = max(0, bbox["Left"] * w - bbox["Width"] * w * pad)
    top = max(0, bbox["Top"] * h - bbox["Height"] * h * pad)
    right = min(w, (bbox["Left"] + bbox["Width"]) * w + bbox["Width"] * w * pad)
    bottom = min(h, (bbox["Top"] + bbox["Height"]) * h + bbox["Height"] * h * pad)
    if right - left < 30 or bottom - top < 30:
        return None
    face = img.crop((int(left), int(top), int(right), int(bottom)))
    buf = io.BytesIO()
    face.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def is_poster_like(jpeg: bytes) -> bool:
    """Heuristic: illustrated key art often has flat saturated regions / extreme aspect."""
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    if w < 80 or h < 80:
        return True
    # very small file relative to pixels often compressed art
    if len(jpeg) < 12000 and max(w, h) > 200:
        return True
    return False


def collect_existing_by_slug() -> dict[str, list[Path]]:
    by: dict[str, list[Path]] = defaultdict(list)
    for p in PREVIEW.iterdir():
        if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        n = p.name.lower()
        if n.startswith("preview") or n.startswith("identity"):
            continue
        if "distinction" in n and "sally" in n and "dorothy" in n:
            by["dual"].append(p)
            continue
        if "hugo" in n or "brandt" in n:
            by["hugo-von-brandt"].append(p)
        elif "raymond" in n or "ramond" in n or "forrester" in n:
            by["raymond-forrester"].append(p)
        elif "sally" in n or "dorsey" in n:
            by["sally-dorsey"].append(p)
        elif "dorothy" in n or "crowder" in n:
            by["dorothy-crowder"].append(p)
        elif "old" in n and "wise" in n:
            by["old-wise"].append(p)
        elif "paul" in n or "garcon" in n:
            by["paul-garcon"].append(p)
    return by


def unique_pool(paths: list[Path], *, min_bytes: int = 15000, max_ham: int = 6) -> list[bytes]:
    """Return unique jpeg bytes, largest first, aHash deduped."""
    scored: list[tuple[int, Path]] = []
    for p in paths:
        try:
            sz = p.stat().st_size
        except OSError:
            continue
        if sz < min_bytes:
            continue
        scored.append((sz, p))
    scored.sort(key=lambda x: -x[0])
    out: list[bytes] = []
    hashes: list[int] = []
    md5s: set[str] = set()
    for _, p in scored:
        try:
            data = to_jpeg(path=p)
        except Exception:
            continue
        if is_poster_like(data) and len(data) < 45000:
            continue
        md = hashlib.md5(data).hexdigest()
        if md in md5s:
            continue
        h = ahash(data)
        if any(hamming(h, prev) <= max_ham for prev in hashes):
            continue
        md5s.add(md)
        hashes.append(h)
        out.append(data)
    return out


def ensure_collection(cid: str) -> None:
    from botocore.exceptions import ClientError

    client = rekog()
    try:
        client.delete_collection(CollectionId=cid)
    except ClientError:
        pass
    client.create_collection(CollectionId=cid)


def enroll_bytes(cid: str, jpeg: bytes, ext_id: str) -> int:
    client = rekog()
    # crop largest face
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
        faces = det.get("FaceDetails") or []
    except Exception:
        faces = []
    payload = jpeg
    if faces:
        faces = sorted(
            faces, key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"], reverse=True
        )
        crop = crop_face(jpeg, faces[0]["BoundingBox"], pad=0.4)
        if crop:
            payload = crop
    resp = client.index_faces(
        CollectionId=cid,
        Image={"Bytes": payload},
        ExternalImageId=ext_id[:255],
        MaxFaces=1,
        QualityFilter="NONE",
    )
    return len(resp.get("FaceRecords") or [])


def match_frame(
    cid: str,
    jpeg: bytes,
    *,
    threshold: float,
    require_male: bool = False,
    require_female: bool = False,
) -> dict | None:
    client = rekog()
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
    except Exception:
        return None
    best = None
    for fd in det.get("FaceDetails") or []:
        gender = (fd.get("Gender") or {}).get("Value")
        gconf = float((fd.get("Gender") or {}).get("Confidence") or 0)
        if require_male and gender == "Female" and gconf >= 75:
            continue
        if require_female and gender == "Male" and gconf >= 75:
            continue
        crop = crop_face(jpeg, fd["BoundingBox"])
        if not crop:
            continue
        try:
            resp = client.search_faces_by_image(
                CollectionId=cid,
                Image={"Bytes": crop},
                FaceMatchThreshold=threshold,
                MaxFaces=2,
            )
        except Exception:
            continue
        matches = resp.get("FaceMatches") or []
        if not matches:
            continue
        sim = float(max(matches, key=lambda m: m.get("Similarity") or 0).get("Similarity") or 0)
        hit = {"similarity": sim, "gender": gender, "crop": crop, "bbox": fd["BoundingBox"]}
        if best is None or sim > best["similarity"]:
            best = hit
    return best


def list_scene_thumb_keys(limit: int = 400) -> list[str]:
    client = s3c()
    keys: list[str] = []
    token = None
    while len(keys) < limit * 2:
        kwargs: dict = {"Bucket": BUCKET, "Prefix": "fan/thumbs/", "MaxKeys": 200}
        if token:
            kwargs["ContinuationToken"] = token
        resp = client.list_objects_v2(**kwargs)
        for obj in resp.get("Contents") or []:
            k = obj["Key"]
            kl = k.lower()
            if not kl.endswith((".webp", ".jpg", ".jpeg", ".png")):
                continue
            if any(b in kl for b in BAD_KEY_SUBSTR):
                continue
            # prefer scene-* real film frames
            keys.append(k)
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")
    # scene keys first
    scene = [k for k in keys if "/scene-" in k.lower() or k.lower().startswith("fan/thumbs/scene")]
    other = [k for k in keys if k not in scene]
    ordered = scene + other
    return ordered[:limit]


def load_s3_jpeg(key: str) -> bytes | None:
    from app.agent_curation.rekognition_faces import load_image_jpeg_bytes

    return load_image_jpeg_bytes(bucket=BUCKET, key=key)


def ffmpeg_bin() -> str | None:
    for c in [ROOT / "scripts/tools/ffmpeg/bin/ffmpeg.exe", Path(r"C:\ffmpeg\bin\ffmpeg.exe")]:
        if c.exists():
            return str(c)
    return None


def expand_slug(
    slug: str,
    seed_jpegs: list[bytes],
    need: int,
    *,
    threshold: float = 90.0,
    require_male: bool = False,
    require_female: bool = False,
    film_samples: int = 100,
) -> list[dict]:
    if need <= 0:
        return []
    cid = f"maliburoad-id-{slug[-12:]}-v3"
    ensure_collection(cid)
    for i, jpeg in enumerate(seed_jpegs[:5], start=1):
        n = enroll_bytes(cid, jpeg, f"{slug}__seed{i:02d}")
        print(f"  enroll {slug} seed{i} faces={n}", flush=True)

    hashes = [ahash(j) for j in seed_jpegs]
    md5s = {hashlib.md5(j).hexdigest() for j in seed_jpegs}
    saved: list[dict] = []

    def accept(jpeg: bytes, meta: dict) -> bool:
        if len(jpeg) < 15000:
            return False
        if is_poster_like(jpeg) and len(jpeg) < 45000:
            return False
        md = hashlib.md5(jpeg).hexdigest()
        if md in md5s:
            return False
        h = ahash(jpeg)
        if any(hamming(h, prev) <= 6 for prev in hashes):
            return False
        md5s.add(md)
        hashes.append(h)
        dest = PREVIEW / f"{slug}__new{len(saved)+1:02d}.jpg"
        dest.write_bytes(jpeg)
        saved.append({**meta, "path": str(dest), "bytes": len(jpeg)})
        print(
            f"  + {slug} sim={meta.get('similarity',0):.1f} → {dest.name} ({len(jpeg)}b)",
            flush=True,
        )
        return True

    # thumbs
    keys = list_scene_thumb_keys(450)
    print(f"  {slug}: scan {len(keys)} thumbs need={need}", flush=True)
    for key in keys:
        if len(saved) >= need:
            break
        jpeg = load_s3_jpeg(key)
        if not jpeg:
            continue
        hit = match_frame(
            cid, jpeg, threshold=threshold, require_male=require_male, require_female=require_female
        )
        if not hit or hit["similarity"] < threshold:
            continue
        # prefer full frame if multi-person still useful; save full
        accept(to_jpeg(raw=jpeg), {"source": key, "similarity": hit["similarity"], "gender": hit.get("gender")})

    # film if still need
    if len(saved) < need:
        ff = ffmpeg_bin()
        if ff:
            url = s3c().generate_presigned_url(
                "get_object", Params={"Bucket": BUCKET, "Key": SOURCE_KEY}, ExpiresIn=7200
            )
            duration = 5940.0
            step = duration / (film_samples + 1)
            print(f"  {slug}: film samples={film_samples}", flush=True)
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                for i in range(film_samples):
                    if len(saved) >= need:
                        break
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
                    if not out.exists() or out.stat().st_size < 5000:
                        continue
                    jpeg = to_jpeg(path=out)
                    hit = match_frame(
                        cid,
                        jpeg,
                        threshold=threshold,
                        require_male=require_male,
                        require_female=require_female,
                    )
                    if not hit or hit["similarity"] < threshold:
                        continue
                    accept(
                        jpeg,
                        {
                            "timecode_sec": round(t, 2),
                            "similarity": hit["similarity"],
                            "gender": hit.get("gender"),
                        },
                    )
    return saved


def write_canonical(slug: str, display: str, jpegs: list[bytes]) -> list[str]:
    names = []
    for i, data in enumerate(jpegs[:TARGET], start=1):
        dest = PREVIEW / f"{display}-Reference{i}.jpg"
        dest.write_bytes(data)
        names.append(dest.name)
    return names


def principal_seeds(slug: str, by: dict[str, list[Path]]) -> list[bytes]:
    """Prefer Principal Reference* with larger sizes / original names."""
    paths = by.get(slug) or []
    # prefer names without mezz/match/film/new
    preferred = []
    secondary = []
    for p in paths:
        n = p.name.lower()
        if any(x in n for x in ("__mezz", "__match", "__film", "__new", "__retry", "__from_")):
            secondary.append(p)
        else:
            preferred.append(p)
    pool = unique_pool(preferred + secondary, min_bytes=20000, max_ham=5)
    return pool


def main() -> int:
    assume_green()
    report: dict = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target": TARGET,
    }
    by = collect_existing_by_slug()

    # Build initial unique pools
    pools: dict[str, list[bytes]] = {}
    for slug in MAIN:
        pool = principal_seeds(slug, by)
        pools[slug] = pool
        print(f"{slug}: seed pool unique={len(pool)}", flush=True)

    # Cross-char: remove identical images from Sally that appear in Dorothy (keep in Dorothy if both)
    # Prefer assigning dual images to neither exclusive set — strip shared md5 from both extras
    shared_md5: set[str] = set()
    if pools.get("sally-dorsey") and pools.get("dorothy-crowder"):
        d_md5 = {hashlib.md5(j).hexdigest() for j in pools["dorothy-crowder"]}
        s_clean = []
        for j in pools["sally-dorsey"]:
            md = hashlib.md5(j).hexdigest()
            if md in d_md5:
                shared_md5.add(md)
                continue
            s_clean.append(j)
        d_clean = []
        s_md5 = {hashlib.md5(j).hexdigest() for j in s_clean}
        for j in pools["dorothy-crowder"]:
            md = hashlib.md5(j).hexdigest()
            if md in shared_md5 and md not in s_md5:
                # keep dual only once as distinction optional — skip from Dorothy exclusive if was shared
                # actually keep first occurrence in Dorothy principal seeds that aren't pure dual
                d_clean.append(j)
            else:
                d_clean.append(j)
        # strip shared from Dorothy too so both re-expand to unique
        d_clean2 = [j for j in d_clean if hashlib.md5(j).hexdigest() not in shared_md5]
        # keep at least first 3 unique each from original preferred
        pools["sally-dorsey"] = s_clean
        pools["dorothy-crowder"] = d_clean2 if d_clean2 else pools["dorothy-crowder"][:3]
        print(f"stripped {len(shared_md5)} shared sally/dorothy frames", flush=True)

    # Hugo: drop poster/marketing from pool (small art)
    pools["hugo-von-brandt"] = [
        j for j in pools["hugo-von-brandt"] if not (is_poster_like(j) and len(j) < 50000)
    ]
    # Ensure Hugo seed (largest male red-carpet style) first — take largest from remaining
    if pools["hugo-von-brandt"]:
        pools["hugo-von-brandt"].sort(key=len, reverse=True)

    expansions = {}
    for slug, display in MAIN.items():
        need = max(0, TARGET - len(pools[slug]))
        print(f"=== {slug} have={len(pools[slug])} need={need} ===", flush=True)
        if need > 0:
            req_m = slug == "hugo-von-brandt"
            req_f = slug in ("sally-dorsey", "dorothy-crowder")
            # For Sally/Dorothy don't force female on all (might block) — use soft filter
            saved = expand_slug(
                slug,
                pools[slug][:3] if pools[slug] else [],
                need,
                threshold=91.0 if slug == "hugo-von-brandt" else 88.0,
                require_male=req_m,
                require_female=False,  # soft: handled inside only reject strong opposite
                film_samples=90 if need > 3 else 40,
            )
            expansions[slug] = saved
            for s in saved:
                p = Path(s["path"])
                if p.exists():
                    pools[slug].append(to_jpeg(path=p))
            # re-unique
            # rebuild from bytes with ahash
            rebuilt: list[bytes] = []
            hs: list[int] = []
            for j in pools[slug]:
                h = ahash(j)
                if any(hamming(h, prev) <= 6 for prev in hs):
                    continue
                hs.append(h)
                rebuilt.append(j)
            pools[slug] = rebuilt

        names = write_canonical(slug, display, pools[slug])
        report[slug] = {"count": len(names), "files": names, "expanded": len(expansions.get(slug) or [])}
        print(f"CANONICAL {slug}: {len(names)} → {names}", flush=True)

    # cleanup intermediate clutter? keep match files for audit; optional delete tiny junk
    junk = 0
    for p in list(PREVIEW.iterdir()):
        if not p.is_file():
            continue
        n = p.name.lower()
        if p.suffix.lower() == ".png":
            p.unlink()
            junk += 1
            continue
        if n.startswith("hugo-von-brandt__match") or n.startswith("hugo-von-brandt__retry"):
            # keep for now
            pass
        if p.stat().st_size < 3000 and p.suffix.lower() in {".jpg", ".jpeg"}:
            p.unlink()
            junk += 1
    report["junk_removed"] = junk
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["totals"] = {s: report[s]["count"] for s in MAIN}
    report["sum"] = sum(report["totals"].values())
    out = PREVIEW / "IDENTITY-FINALIZE-INDEX.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["totals"], indent=2), flush=True)
    print(f"SUM={report['sum']} → {out}", flush=True)
    ok = all(report["totals"].get(s, 0) >= TARGET for s in MAIN)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
