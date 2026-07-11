#!/usr/bin/env python3
"""Fill remaining Reference slots for main four; purge poster-like Hugo frames."""
from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))
PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
BUCKET = "maliburoad-creatives-source-371397508650"
SOURCE = "fan/film/source/MalibuRoad_MotionPicture.mp4"
GREEN_ROLE = "arn:aws:iam::371397508650:role/OrganizationAccountAccessRole"
TARGET = 10

from PIL import Image  # noqa: E402


def assume_green() -> None:
    import boto3

    if os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SESSION_TOKEN"):
        return
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "markland-deploy"))
    sts = session.client("sts")
    c = sts.assume_role(RoleArn=GREEN_ROLE, RoleSessionName="char-ref-fill-last")["Credentials"]
    os.environ["AWS_ACCESS_KEY_ID"] = c["AccessKeyId"]
    os.environ["AWS_SECRET_ACCESS_KEY"] = c["SecretAccessKey"]
    os.environ["AWS_SESSION_TOKEN"] = c["SessionToken"]
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ.pop("AWS_PROFILE", None)


def to_jpeg(path: Path | None = None, raw: bytes | None = None, max_edge: int = 1400) -> bytes:
    if path is not None:
        raw = path.read_bytes()
    assert raw is not None
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = img.size
    s = min(1.0, max_edge / max(w, h))
    if s < 1:
        img = img.resize((int(w * s), int(h * s)), Image.Resampling.LANCZOS)
    b = io.BytesIO()
    img.save(b, format="JPEG", quality=90)
    return b.getvalue()


def ahash(jpeg: bytes, hs: int = 8) -> int:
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


def crop(jpeg: bytes, bbox: dict, pad: float = 0.35) -> bytes | None:
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    L = max(0, bbox["Left"] * w - bbox["Width"] * w * pad)
    T = max(0, bbox["Top"] * h - bbox["Height"] * h * pad)
    R = min(w, (bbox["Left"] + bbox["Width"]) * w + bbox["Width"] * w * pad)
    B = min(h, (bbox["Top"] + bbox["Height"]) * h + bbox["Height"] * h * pad)
    if R - L < 30 or B - T < 30:
        return None
    face = img.crop((int(L), int(T), int(R), int(B)))
    b = io.BytesIO()
    face.save(b, format="JPEG", quality=92)
    return b.getvalue()


def is_posterish(jpeg: bytes) -> bool:
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    if len(jpeg) < 45000 and max(w, h) <= 900:
        # check color saturation variance - posters often highly saturated
        # sample pixels
        small = img.resize((64, 64))
        pixels = list(small.getdata())
        # high proportion of pure-ish oranges/reds in key art
        warm = sum(1 for r, g, b in pixels if r > 180 and g > 60 and b < 100)
        if warm > 64 * 64 * 0.25:
            return True
    if len(jpeg) < 15000:
        return True
    return False


def load_canonical(display: str) -> list[tuple[Path, bytes]]:
    out = []
    for i in range(1, 20):
        p = PREVIEW / f"{display}-Reference{i}.jpg"
        if p.exists():
            out.append((p, to_jpeg(path=p)))
    return out


def renumber(display: str, jpegs: list[bytes]) -> list[str]:
    # remove old numbered beyond
    for i in range(1, 30):
        p = PREVIEW / f"{display}-Reference{i}.jpg"
        if p.exists():
            p.unlink()
    names = []
    for i, data in enumerate(jpegs[:TARGET], start=1):
        dest = PREVIEW / f"{display}-Reference{i}.jpg"
        dest.write_bytes(data)
        names.append(dest.name)
    return names


def fill_slug(slug: str, display: str, need: int, *, threshold: float = 87.0, male: bool = False) -> int:
    import boto3

    rek = boto3.client("rekognition", region_name="us-east-1")
    s3 = boto3.client("s3", region_name="us-east-1")
    ff = str(ROOT / "scripts/tools/ffmpeg/bin/ffmpeg.exe")
    seeds = load_canonical(display)
    if not seeds:
        print("no seeds", display)
        return 0
    jpeg_seeds = [j for _, j in seeds]
    cid = f"maliburoad-fill-{slug[-10:]}-y"
    try:
        rek.delete_collection(CollectionId=cid)
    except Exception:
        pass
    rek.create_collection(CollectionId=cid)
    for i, j in enumerate(jpeg_seeds[:5], 1):
        try:
            det = rek.detect_faces(Image={"Bytes": j}, Attributes=["DEFAULT"])
            faces = det.get("FaceDetails") or []
            payload = j
            if faces:
                faces = sorted(
                    faces,
                    key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"],
                    reverse=True,
                )
                c = crop(j, faces[0]["BoundingBox"], 0.4)
                if c:
                    payload = c
            rek.index_faces(
                CollectionId=cid,
                Image={"Bytes": payload},
                ExternalImageId=f"{slug}s{i}",
                MaxFaces=1,
                QualityFilter="NONE",
            )
        except Exception as e:
            print("enroll err", e)
    hashes = [ahash(j) for j in jpeg_seeds]
    md5s = {hashlib.md5(j).hexdigest() for j in jpeg_seeds}
    added = 0
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": SOURCE}, ExpiresIn=7200
    )
    duration = 5940.0
    samples = 160
    step = duration / (samples + 1)
    phase = 17.0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(samples):
            if added >= need:
                break
            t = phase + step * (i + 1)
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
            if is_posterish(jpeg):
                continue
            try:
                det = rek.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            except Exception:
                continue
            best = None
            for fd in det.get("FaceDetails") or []:
                g = (fd.get("Gender") or {}).get("Value")
                gc = float((fd.get("Gender") or {}).get("Confidence") or 0)
                if male and g == "Female" and gc >= 75:
                    continue
                c = crop(jpeg, fd["BoundingBox"])
                if not c:
                    continue
                try:
                    r = rek.search_faces_by_image(
                        CollectionId=cid,
                        Image={"Bytes": c},
                        FaceMatchThreshold=threshold,
                        MaxFaces=2,
                    )
                except Exception:
                    continue
                ms = r.get("FaceMatches") or []
                if not ms:
                    continue
                sim = float(max(ms, key=lambda m: m.get("Similarity") or 0).get("Similarity") or 0)
                if best is None or sim > best[0]:
                    best = (sim, g)
            if not best or best[0] < threshold:
                continue
            md = hashlib.md5(jpeg).hexdigest()
            if md in md5s:
                continue
            h = ahash(jpeg)
            if any(ham(h, p) <= 4 for p in hashes):
                continue
            if len(jpeg) < 12000:
                continue
            n = len(jpeg_seeds) + added + 1
            dest = PREVIEW / f"{display}-Reference{n}.jpg"
            dest.write_bytes(jpeg)
            md5s.add(md)
            hashes.append(h)
            added += 1
            print(
                f"+ {display} Ref{n} t={t:.0f}s sim={best[0]:.1f} gender={best[1]} size={len(jpeg)}",
                flush=True,
            )
    return added


def clean_hugo() -> None:
    """Drop posterish Hugo refs and renumber; fill if short."""
    items = load_canonical("Hugo-Von-Brandt")
    kept: list[bytes] = []
    hashes: list[int] = []
    for p, j in items:
        if is_posterish(j):
            print(f"DROP posterish {p.name} ({len(j)}b)", flush=True)
            continue
        h = ahash(j)
        if any(ham(h, prev) <= 5 for prev in hashes):
            print(f"DROP near-dup {p.name}", flush=True)
            continue
        hashes.append(h)
        kept.append(j)
    print(f"Hugo kept {len(kept)}/{len(items)}", flush=True)
    renumber("Hugo-Von-Brandt", kept)
    if len(kept) < TARGET:
        need = TARGET - len(kept)
        print(f"Hugo fill need={need}", flush=True)
        fill_slug("hugo-von-brandt", "Hugo-Von-Brandt", need, threshold=90.0, male=True)
        # renumber again from disk
        items2 = load_canonical("Hugo-Von-Brandt")
        jpegs = []
        hs: list[int] = []
        for _, j in items2:
            if is_posterish(j):
                continue
            h = ahash(j)
            if any(ham(h, prev) <= 5 for prev in hs):
                continue
            hs.append(h)
            jpegs.append(j)
        renumber("Hugo-Von-Brandt", jpegs)


def main() -> int:
    assume_green()
    clean_hugo()

    for display, slug, male in [
        ("Raymond-Forrester", "raymond-forrester", True),
        ("Dorothy-Crowder", "dorothy-crowder", False),
        ("Sally-Dorsey", "sally-dorsey", False),
    ]:
        n = len(load_canonical(display))
        need = max(0, TARGET - n)
        print(f"=== {display} have={n} need={need} ===", flush=True)
        if need:
            fill_slug(slug, display, need, threshold=86.0, male=male)
        # renumber unique
        items = load_canonical(display)
        jpegs = []
        hs: list[int] = []
        for _, j in items:
            h = ahash(j)
            if any(ham(h, prev) <= 4 for prev in hs):
                continue
            hs.append(h)
            jpegs.append(j)
        names = renumber(display, jpegs)
        print(f"CANONICAL {display}: {len(names)}", flush=True)

    # final tally
    totals = {}
    for d in ["Raymond-Forrester", "Sally-Dorsey", "Dorothy-Crowder", "Hugo-Von-Brandt"]:
        totals[d] = len(list(PREVIEW.glob(f"{d}-Reference*.jpg")))
    print("TOTALS", totals, "sum", sum(totals.values()), flush=True)
    # PNG check
    pngs = list(PREVIEW.glob("*.png"))
    print("PNGs remaining", len(pngs), flush=True)
    return 0 if all(v >= TARGET for v in totals.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
