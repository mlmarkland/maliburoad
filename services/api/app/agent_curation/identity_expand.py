"""Principal-seed identity expansion — product pipeline (agent-curation AC identity).

Pipeline (E):
  1. Cast SSOT = cast-bible.json (all named characters / actors).
  2. Load seeds from local char-ref-preview (Principal drops + prior singles).
  3. Normalize: PNG→JPEG, EXIF transpose, reject marketing/poster key-art.
  4. Enroll face crops into Rekognition collection.
  5. Full-film grid + scene thumbs: per-face crop SearchFacesByImage @ high conf.
  6. Write two ref kinds (local only until promote):
       - **single** `{Display}-ReferenceNN.jpg` — face crop of ONE character.
       - **distinction** `{A}-{B}-Distinction-ReferenceNN.jpg` — two principals
         co-present (relative ID when clothing/wigs/tuxedos collide).
  7. No fixed count of 10 — soft max + temporal diversity + aHash.

Refs stay under infra/green/char-ref-preview (not auto-promoted to Tier A/B).
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import subprocess
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants / architecture
# ---------------------------------------------------------------------------

COLLECTION_ID = "maliburoad-char-identity"
BUCKET_DEFAULT = "maliburoad-creatives-source-371397508650"
SOURCE_KEY_DEFAULT = "fan/film/source/MalibuRoad_MotionPicture.mp4"

MATCH_THRESHOLD = 85.0
HIGH_CONF_THRESHOLD = 96.0
SOFT_MAX_REFS_PER_CHAR = 24
MIN_SECONDS_BETWEEN_REFS = 25.0
DEFAULT_FILM_SAMPLES = 280

REF_KIND_SINGLE = "single_face_crop"
REF_KIND_DISTINCTION = "distinction"

# First-class distinction pairs (relative ID)
DISTINCTION_PAIRS: tuple[frozenset[str], ...] = (
    frozenset({"sally-dorsey", "dorothy-crowder"}),
    frozenset({"raymond-forrester", "hugo-von-brandt"}),
)
DISTINCTION_LABELS: dict[frozenset[str], str] = {
    frozenset({"sally-dorsey", "dorothy-crowder"}): "Sally-Dorsey-Dorothy-Crowder",
    frozenset({"raymond-forrester", "hugo-von-brandt"}): "Raymond-Forrester-Hugo-Von-Brandt",
}

BAD_SOURCE_SUBSTR = (
    "filmhub",
    "poster",
    "quad",
    "portrait-filmhub",
    "malibu-road-portrait",
    "malibu-road-quad",
    "title-card",
    "key-art",
)

# Legacy alias — first-four principals (flags may still pass these)
MAIN_FOUR = (
    "raymond-forrester",
    "sally-dorsey",
    "dorothy-crowder",
    "hugo-von-brandt",
)

_NAME_ALIASES = {
    "ramond-forrester": "raymond-forrester",
    "raymondforrester": "raymond-forrester",
    "paul-gar-on": "paul-garcon",  # pre-NFKD slugify of Garçon
    "paul-garçon": "paul-garcon",
    "labiance": "labianca",
    "labianca": "labianca",
    "la-bianca": "labianca",
    "harlod-gern": "harold-gern",
    "dorotty-crowder": "dorothy-crowder",
    "convicted-murdererer": "convicted-murderer",
    "convicted-murder": "convicted-murderer",
    "complainant-at-sherris-office": "complainant-at-sheriffs-station",
    "complainant-at-sherrifs-office": "complainant-at-sheriffs-station",
    "robert-malark": "robert-malark",
    "jeremy-craven": "robert-malark",  # actor → character (cue searches)
}


def external_id_for_crop(slug: str, crop_bytes: bytes, *, kind: str = "face") -> str:
    """Stable Rekognition ExternalImageId: slug__kind_md5 — re-enroll safe on renames."""
    h = hashlib.md5(crop_bytes).hexdigest()[:10]
    safe_kind = re.sub(r"[^a-zA-Z0-9_-]", "", kind)[:24] or "face"
    return f"{slug}__{safe_kind}_{h}"[:255]


def default_preview_dir() -> Path:
    from app.agent_curation.paths import repo_root

    root = repo_root()
    if root is not None:
        return root / "infra" / "green" / "char-ref-preview"
    return Path("/tmp/char-ref-preview")


DEFAULT_PREVIEW = Path(r"C:\dev\maliburoad\infra\green\char-ref-preview")


# ---------------------------------------------------------------------------
# Cast bible + naming
# ---------------------------------------------------------------------------


def load_cast_slugs() -> list[dict[str, Any]]:
    """All named cast from bible: [{slug, display_name, actor_name, principal}]."""
    try:
        from app.ops.characters import load_cast_bible
        from app.ops.character_utils import slugify_character_name
    except Exception:
        # fallback: package-relative bible
        return _load_cast_slugs_fallback()

    bible = load_cast_bible()
    out: list[dict[str, Any]] = []
    for entry in bible.get("cast") or []:
        name = (entry.get("display_name") or "").strip()
        if not name or name.lower() == "extra":
            continue
        slug = slugify_character_name(name)
        out.append(
            {
                "slug": slug,
                "display_name": name,
                "actor_name": (entry.get("actor_name") or "").strip(),
                "principal": bool(entry.get("principal")),
            }
        )
    return out


def _load_cast_slugs_fallback() -> list[dict[str, Any]]:
    from app.agent_curation.paths import package_root, repo_root

    candidates = [
        package_root() / "data" / "cast-bible.json",
    ]
    root = repo_root()
    if root:
        candidates.insert(0, root / "data" / "cast-bible.json")
    for p in candidates:
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            out = []
            for entry in data.get("cast") or []:
                name = (entry.get("display_name") or "").strip()
                if not name:
                    continue
                slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
                out.append(
                    {
                        "slug": slug,
                        "display_name": name,
                        "actor_name": (entry.get("actor_name") or "").strip(),
                        "principal": bool(entry.get("principal")),
                    }
                )
            return out
    return []


def display_from_slug(slug: str) -> str:
    return "-".join(part.capitalize() for part in slug.split("-") if part)


def slug_from_filename(name: str) -> str | None:
    """Map a preview filename to a character slug (or dual-*)."""
    base = Path(name).stem.lower()
    if "distinction" in base:
        # dual label if two known names present
        if "sally" in base and "dorothy" in base:
            return "dual-sally-dorothy"
        if "raymond" in base and "hugo" in base:
            return "dual-raymond-hugo"
        return "dual-unknown"
    base = re.sub(r"[-_]?reference[-_]?\d+", "", base, flags=re.I)
    base = re.sub(r"[-_]?primary$", "", base, flags=re.I)
    base = re.sub(r"[-_]?alt\d+$", "", base, flags=re.I)
    base = re.sub(r"[-_]?ref\d+$", "", base, flags=re.I)
    base = base.replace("_", "-").strip("-")
    base = _NAME_ALIASES.get(base, base)
    # match against known cast
    cast = {c["slug"]: c for c in load_cast_slugs()}
    if base in cast:
        return base
    for slug in cast:
        if slug in base or base in slug:
            return slug
    # heuristic fallbacks for common principals
    if "forrester" in base or "raymond" in base or "ramond" in base:
        return "raymond-forrester"
    if "sally" in base or "dorsey" in base:
        return "sally-dorsey"
    if "dorothy" in base or "crowder" in base:
        return "dorothy-crowder"
    if "hugo" in base or "brandt" in base or "andric" in base:
        return "hugo-von-brandt"
    if "old" in base and "wise" in base:
        return "old-wise"
    if "paul" in base or "garcon" in base or "garçon" in base:
        return "paul-garcon"
    return None


# back-compat alias
_slug_from_filename = slug_from_filename


# ---------------------------------------------------------------------------
# Image normalize / crop / hash
# ---------------------------------------------------------------------------


def to_jpeg_bytes(
    path: Path | None = None,
    raw: bytes | None = None,
    *,
    max_bytes: int = 4_500_000,
    max_edge: int = 1400,
) -> bytes:
    """JPEG under Rekognition 5MB; EXIF-transpose for Principal phone seeds."""
    from PIL import Image, ImageOps

    if path is not None:
        raw = path.read_bytes()
    assert raw is not None
    img = Image.open(io.BytesIO(raw))
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass
    img = img.convert("RGB")
    w, h = img.size
    scale = min(1.0, max_edge / max(w, h))
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    quality = 88
    while quality >= 50:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        data = buf.getvalue()
        if len(data) <= max_bytes:
            return data
        w, h = img.size
        img = img.resize((int(w * 0.85), int(h * 0.85)), Image.Resampling.LANCZOS)
        quality -= 8
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=50)
    return buf.getvalue()


# back-compat
_to_jpeg_bytes = lambda path, **kw: to_jpeg_bytes(path=path, **kw)  # noqa: E731


def ahash(jpeg: bytes, hash_size: int = 8) -> int:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("L").resize(
        (hash_size, hash_size), Image.Resampling.LANCZOS
    )
    pixels = list(img.getdata())
    avg = sum(pixels) / len(pixels)
    bits = 0
    for i, p in enumerate(pixels):
        if p >= avg:
            bits |= 1 << i
    return bits


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def is_posterish(jpeg: bytes) -> bool:
    """Heuristic reject for illustrated key-art / posters."""
    from PIL import Image

    if len(jpeg) < 10000:
        return True
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    if len(jpeg) < 50000 and max(w, h) <= 1000:
        small = img.resize((48, 48))
        px = list(small.getdata())
        warm = sum(1 for r, g, b in px if r > 180 and g > 50 and b < 110)
        if warm > 48 * 48 * 0.28:
            return True
    return False


def is_grayscale_frame(jpeg: bytes, *, max_chroma: float = 18.0, max_mean_sat: float = 0.10) -> bool:
    """True if frame is effectively B&W (1960 act sequences).

    Uses HSV mean saturation (primary) plus RGB channel delta (secondary).
    max_chroma kept for back-compat callers; saturation is authoritative.
    """
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB").resize((96, 96))
    # HSV saturation channel mean in [0,1]
    hsv = img.convert("HSV")
    sat = list(hsv.getchannel("S").getdata())
    if not sat:
        return False
    mean_sat = (sum(sat) / len(sat)) / 255.0
    if mean_sat > max_mean_sat:
        return False
    px = list(img.getdata())
    chroma = sum(abs(r - g) + abs(g - b) + abs(r - b) for r, g, b in px) / (3.0 * len(px))
    return chroma <= max(max_chroma, 14.0)


def crop_face(jpeg: bytes, bbox: dict[str, float], pad: float = 0.45) -> bytes | None:
    from PIL import Image

    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    bw, bh = bbox["Width"] * w, bbox["Height"] * h
    left = max(0.0, bbox["Left"] * w - bw * pad)
    top = max(0.0, bbox["Top"] * h - bh * pad)
    right = min(float(w), (bbox["Left"] + bbox["Width"]) * w + bw * pad)
    bottom = min(float(h), (bbox["Top"] + bbox["Height"]) * h + bh * pad)
    if right - left < 40 or bottom - top < 40:
        return None
    face = img.crop((int(left), int(top), int(right), int(bottom)))
    if face.width < 48 or face.height < 48:
        return None
    buf = io.BytesIO()
    face.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def crop_union(jpeg: bytes, bboxes: list[dict[str, float]], pad: float = 0.3) -> bytes | None:
    from PIL import Image

    if not bboxes:
        return None
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    w, h = img.size
    left = min(b["Left"] for b in bboxes) * w
    top = min(b["Top"] for b in bboxes) * h
    right = max(b["Left"] + b["Width"] for b in bboxes) * w
    bottom = max(b["Top"] + b["Height"] for b in bboxes) * h
    pw, ph = (right - left) * pad, (bottom - top) * pad
    left, top = max(0.0, left - pw), max(0.0, top - ph)
    right, bottom = min(float(w), right + pw), min(float(h), bottom + ph)
    if right - left < 60 or bottom - top < 60:
        return None
    region = img.crop((int(left), int(top), int(right), int(bottom)))
    buf = io.BytesIO()
    region.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Rekognition helpers
# ---------------------------------------------------------------------------


def _rekog(region: str = "us-east-1"):
    import boto3

    return boto3.client("rekognition", region_name=region)


def ensure_collection(collection_id: str = COLLECTION_ID, *, reset: bool = False) -> str:
    from botocore.exceptions import ClientError

    client = _rekog()
    if reset:
        try:
            client.delete_collection(CollectionId=collection_id)
        except ClientError:
            pass
        client.create_collection(CollectionId=collection_id)
        return collection_id
    try:
        client.describe_collection(CollectionId=collection_id)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
            raise
        client.create_collection(CollectionId=collection_id)
    return collection_id


def enroll_face_crop(
    jpeg: bytes,
    *,
    external_image_id: str,
    collection_id: str = COLLECTION_ID,
) -> dict[str, Any]:
    """Detect largest face, crop, IndexFaces. Returns face_count + optional error."""
    client = _rekog()
    payload = jpeg
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
        faces = det.get("FaceDetails") or []
        if faces:
            faces = sorted(
                faces,
                key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"],
                reverse=True,
            )
            crop = crop_face(jpeg, faces[0]["BoundingBox"], pad=0.5)
            if crop:
                payload = crop
    except Exception as exc:
        logger.debug("DetectFaces before enroll: %s", exc)
    try:
        resp = client.index_faces(
            CollectionId=collection_id,
            Image={"Bytes": payload},
            ExternalImageId=external_image_id[:255],
            MaxFaces=1,
            QualityFilter="NONE",
            DetectionAttributes=["DEFAULT"],
        )
        n = len(resp.get("FaceRecords") or [])
        return {"face_count": n, "external_image_id": external_image_id, "crop_bytes": len(payload)}
    except Exception as exc:
        logger.warning("IndexFaces failed %s: %s", external_image_id, exc)
        return {"face_count": 0, "error": str(exc), "external_image_id": external_image_id}


def match_faces_in_frame(
    jpeg: bytes,
    *,
    collection_id: str = COLLECTION_ID,
    threshold: float = HIGH_CONF_THRESHOLD,
    known_slugs: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Detect each face → crop → SearchFacesByImage. One best hit per slug."""
    client = _rekog()
    known = set(known_slugs or [])
    try:
        det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
    except Exception:
        return []
    hits: list[dict[str, Any]] = []
    for fd in det.get("FaceDetails") or []:
        bbox = fd["BoundingBox"]
        crop = crop_face(jpeg, bbox, pad=0.45)
        if not crop:
            continue
        try:
            resp = client.search_faces_by_image(
                CollectionId=collection_id,
                Image={"Bytes": crop},
                FaceMatchThreshold=threshold,
                MaxFaces=3,
            )
        except Exception:
            continue
        matches = resp.get("FaceMatches") or []
        if not matches:
            continue
        best = max(matches, key=lambda m: m.get("Similarity") or 0)
        sim = float(best.get("Similarity") or 0)
        if sim < threshold:
            continue
        ext = (best.get("Face") or {}).get("ExternalImageId") or ""
        slug = ext.split("__")[0] if ext else ""
        slug = _NAME_ALIASES.get(slug, slug)
        if known and slug not in known:
            # allow prefix match for seed ids
            if not any(slug == k or slug.startswith(k) for k in known):
                continue
        hits.append(
            {
                "slug": slug,
                "similarity": sim,
                "bbox": bbox,
                "crop": crop,
                "gender": (fd.get("Gender") or {}).get("Value"),
                "external_image_id": ext,
            }
        )
    by_slug: dict[str, dict[str, Any]] = {}
    for h in hits:
        prev = by_slug.get(h["slug"])
        if prev is None or h["similarity"] > prev["similarity"]:
            by_slug[h["slug"]] = h
    return list(by_slug.values())


# ---------------------------------------------------------------------------
# Seed load / normalize
# ---------------------------------------------------------------------------


def load_seed_paths(preview_dir: Path) -> dict[str, list[Path]]:
    """Group existing images by character slug (skips pure distinction duals for seed enroll)."""
    by: dict[str, list[Path]] = defaultdict(list)
    if not preview_dir.exists():
        return {}
    for path in sorted(preview_dir.iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        if path.name.upper().startswith("PREVIEW") or path.name.upper().startswith("IDENTITY"):
            continue
        if path.name.upper().startswith("README"):
            continue
        slug = slug_from_filename(path.name)
        if not slug or slug.startswith("dual-"):
            continue
        by[slug].append(path)
    return dict(by)


def normalize_preview_folder(preview_dir: Path) -> dict[str, list[Path]]:
    """PNG→JPG siblings; group by slug. Back-compat entry for older callers."""
    by_char: dict[str, list[Path]] = defaultdict(list)
    if not preview_dir.exists():
        return {}
    for path in sorted(preview_dir.iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        if path.name.upper().startswith("PREVIEW"):
            continue
        slug = slug_from_filename(path.name)
        if not slug or slug.startswith("dual-"):
            if "sally" in path.name.lower() and "dorothy" in path.name.lower():
                try:
                    jpeg = to_jpeg_bytes(path=path)
                    dest = preview_dir / "Sally-Dorsey-Dorothy-Crowder-Distinction-Reference01.jpg"
                    if not dest.exists():
                        dest.write_bytes(jpeg)
                except Exception:
                    pass
            continue
        try:
            jpeg = to_jpeg_bytes(path=path)
        except Exception:
            continue
        if path.suffix.lower() in {".png", ".webp"}:
            jpg_path = preview_dir / f"{slug}__from_{path.stem}.jpg"
            jpg_path.write_bytes(jpeg)
            by_char[slug].append(jpg_path)
            try:
                path.unlink()
            except OSError:
                pass
        else:
            by_char[slug].append(path)
    return dict(by_char)


# ---------------------------------------------------------------------------
# Diversity gate
# ---------------------------------------------------------------------------


def diverse_enough(
    jpeg: bytes,
    t: float,
    *,
    hashes: list[int],
    times: list[float],
    min_sec: float = MIN_SECONDS_BETWEEN_REFS,
    max_ham: int = 8,
) -> bool:
    if any(abs(t - tt) < min_sec for tt in times if tt >= 0):
        return False
    h = ahash(jpeg)
    if any(hamming(h, prev) <= max_ham for prev in hashes):
        return False
    return True


# ---------------------------------------------------------------------------
# Film / thumbs expand
# ---------------------------------------------------------------------------


def _ffmpeg_bin() -> str | None:
    import os
    from app.agent_curation.paths import repo_root

    env = (os.environ.get("FFMPEG_PATH") or "").strip()
    candidates: list[Path] = []
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path("/var/task/bin/ffmpeg"),  # green API Lambda package
            Path("/opt/bin/ffmpeg"),
            Path(r"C:\dev\maliburoad\scripts\tools\ffmpeg\bin\ffmpeg.exe"),
            Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
        ]
    )
    root = repo_root()
    if root:
        candidates.insert(0, root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe")
    for c in candidates:
        if c.exists():
            return str(c)
    # PATH lookup
    import shutil

    which = shutil.which("ffmpeg")
    return which


def _list_scene_thumb_keys(bucket: str, limit: int = 500) -> list[str]:
    import boto3

    s3 = boto3.client("s3", region_name="us-east-1")
    keys: list[str] = []
    token = None
    while len(keys) < limit * 2:
        kwargs: dict[str, Any] = {"Bucket": bucket, "Prefix": "fan/thumbs/", "MaxKeys": 200}
        if token:
            kwargs["ContinuationToken"] = token
        resp = s3.list_objects_v2(**kwargs)
        for obj in resp.get("Contents") or []:
            k = obj["Key"]
            kl = k.lower()
            if not kl.endswith((".webp", ".jpg", ".jpeg", ".png")):
                continue
            if any(b in kl for b in BAD_SOURCE_SUBSTR):
                continue
            keys.append(k)
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")
    scene = [k for k in keys if "scene-" in k.lower()]
    other = [k for k in keys if k not in scene]
    return (scene + other)[:limit]


def _load_s3_jpeg(bucket: str, key: str) -> bytes | None:
    try:
        from app.agent_curation.rekognition_faces import load_image_jpeg_bytes

        return load_image_jpeg_bytes(bucket=bucket, key=key)
    except Exception:
        return None


def _write_single(
    preview_dir: Path,
    slug: str,
    crop_jpeg: bytes,
    n: int,
) -> Path:
    display = display_from_slug(slug)
    dest = preview_dir / f"{display}-Reference{n:02d}.jpg"
    dest.write_bytes(crop_jpeg)
    return dest


def _write_distinction(
    preview_dir: Path,
    pair: frozenset[str],
    jpeg: bytes,
    n: int,
) -> Path:
    label = DISTINCTION_LABELS.get(pair) or "-".join(
        display_from_slug(s) for s in sorted(pair)
    )
    dest = preview_dir / f"{label}-Distinction-Reference{n:02d}.jpg"
    dest.write_bytes(jpeg)
    return dest


def expand_full_film(
    *,
    preview_dir: Path,
    enrolled_slugs: list[str],
    singles: dict[str, list[dict[str, Any]]],
    hashes: dict[str, list[int]],
    times: dict[str, list[float]],
    md5s: dict[str, set[str]],
    distinctions: list[dict[str, Any]],
    collection_id: str,
    threshold: float,
    soft_max: int,
    min_seconds: float,
    samples: int,
    bucket: str,
    source_key: str,
    film_start_frac: float = 0.0,
    film_end_frac: float = 1.0,
    require_grayscale: bool = False,
    sample_offset: int = 0,
    max_samples_this_run: int | None = None,
) -> dict[str, Any]:
    """Sample film in [start_frac, end_frac] of duration; face-crop singles + distinction.

    Third act / last third: film_start_frac=2/3, film_end_frac=1.0.
    Middle act: 1/3 .. 2/3. B&W-only: require_grayscale=True (any window).

    Chunking (Lambda-safe): ``sample_offset`` + ``max_samples_this_run`` process a
    slice of the sample grid so each invocation stays under Lambda timeout.
    """
    ff = _ffmpeg_bin()
    if not ff:
        return {"error": "ffmpeg_not_found", "saved": 0, "next_offset": sample_offset, "done": True}

    import boto3

    s3 = boto3.client("s3", region_name="us-east-1")
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": source_key},
        ExpiresIn=10800,
    )
    probe_bin = ff.replace("ffmpeg.exe", "ffprobe.exe")
    if probe_bin == ff:
        probe_bin = ff.replace("ffmpeg", "ffprobe")
    try:
        probe = subprocess.run(
            [
                probe_bin,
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

    start_f = max(0.0, min(1.0, float(film_start_frac)))
    end_f = max(start_f + 0.01, min(1.0, float(film_end_frac)))
    t_lo = duration * start_f
    t_hi = duration * end_f
    window = max(30.0, t_hi - t_lo)
    step = max(3.0, window / (samples + 1))
    known = set(enrolled_slugs)
    saved = 0
    offset = max(0, int(sample_offset))
    limit = int(max_samples_this_run) if max_samples_this_run is not None else samples
    limit = max(1, limit)
    end_i = min(samples, offset + limit)
    stopped_soft_max = False
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i in range(offset, end_i):
            if all(len(singles.get(s) or []) >= soft_max for s in enrolled_slugs):
                stopped_soft_max = True
                break
            t = t_lo + step * (i + 1)
            if t >= t_hi:
                break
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
            if is_posterish(jpeg):
                continue
            if require_grayscale and not is_grayscale_frame(jpeg):
                continue
            hits = match_faces_in_frame(
                jpeg, collection_id=collection_id, threshold=threshold, known_slugs=known
            )
            if not hits:
                continue
            src = "film"
            if require_grayscale:
                src = "film_bw"
            elif start_f >= 0.6:
                src = "film_act3"
            elif start_f >= 0.3:
                src = "film_act2"
            saved += _accept_hits(
                hits,
                jpeg=jpeg,
                t=t,
                source=src,
                preview_dir=preview_dir,
                singles=singles,
                hashes=hashes,
                times=times,
                md5s=md5s,
                distinctions=distinctions,
                collection_id=collection_id,
                soft_max=soft_max,
                min_seconds=min_seconds,
            )
    next_offset = end_i
    done = stopped_soft_max or next_offset >= samples or all(
        len(singles.get(s) or []) >= soft_max for s in enrolled_slugs
    )
    return {
        "duration_sec": duration,
        "frames_accepted": saved,
        "ffmpeg": ff,
        "window": {"start_frac": start_f, "end_frac": end_f, "t_lo": t_lo, "t_hi": t_hi},
        "samples": samples,
        "sample_offset": offset,
        "next_offset": next_offset,
        "done": done,
        "require_grayscale": require_grayscale,
    }


def expand_scene_thumbs(
    *,
    preview_dir: Path,
    enrolled_slugs: list[str],
    singles: dict[str, list[dict[str, Any]]],
    hashes: dict[str, list[int]],
    times: dict[str, list[float]],
    md5s: dict[str, set[str]],
    distinctions: list[dict[str, Any]],
    collection_id: str,
    threshold: float,
    soft_max: int,
    min_seconds: float,
    bucket: str,
    limit: int = 500,
) -> dict[str, Any]:
    keys = _list_scene_thumb_keys(bucket, limit=limit)
    known = set(enrolled_slugs)
    accepted = 0
    for key in keys:
        if all(len(singles.get(s) or []) >= soft_max for s in enrolled_slugs):
            break
        raw = _load_s3_jpeg(bucket, key)
        if not raw:
            continue
        try:
            jpeg = to_jpeg_bytes(raw=raw)
        except Exception:
            continue
        if is_posterish(jpeg):
            continue
        hits = match_faces_in_frame(
            jpeg, collection_id=collection_id, threshold=threshold, known_slugs=known
        )
        if not hits:
            continue
        m = re.search(r"scene-(\d+)", key, re.I)
        t_syn = float(m.group(1)) * 30.0 if m else 0.0
        accepted += _accept_hits(
            hits,
            jpeg=jpeg,
            t=t_syn,
            source="thumb",
            source_key=key,
            preview_dir=preview_dir,
            singles=singles,
            hashes=hashes,
            times=times,
            md5s=md5s,
            distinctions=distinctions,
            collection_id=collection_id,
            soft_max=soft_max,
            min_seconds=max(15.0, min_seconds * 0.6),
        )
    return {"thumbs_scanned": len(keys), "frames_accepted": accepted}


def _accept_hits(
    hits: list[dict[str, Any]],
    *,
    jpeg: bytes,
    t: float,
    source: str,
    preview_dir: Path,
    singles: dict[str, list[dict[str, Any]]],
    hashes: dict[str, list[int]],
    times: dict[str, list[float]],
    md5s: dict[str, set[str]],
    distinctions: list[dict[str, Any]],
    collection_id: str,
    soft_max: int,
    min_seconds: float,
    source_key: str | None = None,
) -> int:
    accepted = 0
    hit_slugs = {h["slug"] for h in hits}

    # Distinction pairs
    for pair in DISTINCTION_PAIRS:
        if not pair.issubset(hit_slugs):
            continue
        pair_hits = [h for h in hits if h["slug"] in pair]
        union = crop_union(jpeg, [h["bbox"] for h in pair_hits], pad=0.3)
        if not union:
            continue
        n_existing = sum(1 for d in distinctions if set(d.get("pair") or []) == set(pair))
        if n_existing >= 12:
            continue
        # light diversity
        try:
            uh = ahash(union)
            if any(
                hamming(uh, ahash((preview_dir / d["path"]).read_bytes())) <= 8
                for d in distinctions
                if set(d.get("pair") or []) == set(pair) and (preview_dir / d["path"]).exists()
            ):
                continue
        except Exception:
            pass
        path = _write_distinction(preview_dir, pair, union, n_existing + 1)
        distinctions.append(
            {
                "path": path.name,
                "pair": sorted(pair),
                "kind": REF_KIND_DISTINCTION,
                "source": source,
                "source_key": source_key,
                "timecode_sec": round(t, 2) if source == "film" else None,
                "similarities": {h["slug"]: h["similarity"] for h in pair_hits},
            }
        )
        accepted += 1
        logger.info("distinction %s → %s", sorted(pair), path.name)

    for h in hits:
        slug = h["slug"]
        if slug not in singles:
            singles[slug] = []
            hashes.setdefault(slug, [])
            times.setdefault(slug, [])
            md5s.setdefault(slug, set())
        if len(singles[slug]) >= soft_max:
            continue
        crop = h["crop"]
        if not diverse_enough(
            crop, t, hashes=hashes[slug], times=times[slug], min_sec=min_seconds
        ):
            continue
        md = hashlib.md5(crop).hexdigest()
        if md in md5s[slug]:
            continue
        n = len(singles[slug]) + 1
        path = _write_single(preview_dir, slug, crop, n)
        singles[slug].append(
            {
                "path": path.name,
                "kind": REF_KIND_SINGLE,
                "source": source,
                "source_key": source_key,
                "timecode_sec": round(t, 2) if source == "film" else None,
                "similarity": h["similarity"],
                "gender": h.get("gender"),
                "bytes": len(crop),
            }
        )
        md5s[slug].add(md)
        hashes[slug].append(ahash(crop))
        times[slug].append(t)
        try:
            enroll_face_crop(
                crop,
                external_image_id=external_id_for_crop(slug, crop, kind=source),
                collection_id=collection_id,
            )
        except Exception:
            pass
        accepted += 1
        logger.info("+ %s sim=%.1f → %s", slug, h["similarity"], path.name)
    return accepted


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


def run_identity_expand(
    *,
    preview_dir: Path | None = None,
    target_per: int | None = None,  # legacy name → soft_max
    soft_max: int | None = None,
    threshold: float | None = None,
    film_samples: int = DEFAULT_FILM_SAMPLES,
    scan_film: bool = True,
    scan_thumbs: bool = True,
    collection_id: str = COLLECTION_ID,
    reset_collection: bool = False,
    bucket: str = BUCKET_DEFAULT,
    source_key: str = SOURCE_KEY_DEFAULT,
    slugs: list[str] | None = None,
    min_seconds: float = MIN_SECONDS_BETWEEN_REFS,
    film_start_frac: float = 0.0,
    film_end_frac: float = 1.0,
    require_grayscale: bool = False,
) -> dict[str, Any]:
    """Expand identity refs for cast members that have Principal/local seeds.

    ``slugs`` None = all cast bible characters that have ≥1 seed on disk.
    Soft max replaces fixed-10; default HIGH_CONF_THRESHOLD (96).
    ``film_start_frac`` / ``film_end_frac``: fraction of duration to sample
    (third act = 2/3 .. 1.0; act 2 = 1/3 .. 2/3).
    ``require_grayscale``: only B&W / low-chroma frames (1960 sequences).
    """
    preview_dir = preview_dir or default_preview_dir()
    preview_dir.mkdir(parents=True, exist_ok=True)
    soft = soft_max if soft_max is not None else (target_per if target_per is not None else SOFT_MAX_REFS_PER_CHAR)
    thresh = threshold if threshold is not None else HIGH_CONF_THRESHOLD

    cast = load_cast_slugs()
    cast_by_slug = {c["slug"]: c for c in cast}
    all_cast_slugs = [c["slug"] for c in cast]

    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "preview_dir": str(preview_dir),
        "soft_max": soft,
        "threshold": thresh,
        "film_samples": film_samples,
        "film_window": {
            "start_frac": film_start_frac,
            "end_frac": film_end_frac,
            "require_grayscale": require_grayscale,
        },
        "scan_film": scan_film,
        "scan_thumbs": scan_thumbs,
        "architecture": {
            "single": REF_KIND_SINGLE,
            "distinction": REF_KIND_DISTINCTION,
            "distinction_pairs": [sorted(p) for p in DISTINCTION_PAIRS],
            "rules": [
                "no_poster_marketing",
                "single_char_face_crop_only",
                "distinction_pairs_first_class",
                "full_film_not_same_scene_spam",
                "soft_max_not_fixed_10",
                "cast_bible_ssot",
            ],
        },
        "cast_total": len(all_cast_slugs),
    }

    # Normalize PNG leftovers
    normalize_preview_folder(preview_dir)
    seeds = load_seed_paths(preview_dir)

    # Resolve target slugs
    if slugs is None:
        target_slugs = [s for s in all_cast_slugs if seeds.get(s)]
        # always include any disk seeds not in bible (shouldn't happen)
        for s in seeds:
            if s not in target_slugs and not s.startswith("dual"):
                target_slugs.append(s)
    else:
        target_slugs = list(slugs)

    report["targets"] = target_slugs
    report["cast_without_seeds"] = [
        {"slug": c["slug"], "display_name": c["display_name"], "actor_name": c["actor_name"]}
        for c in cast
        if c["slug"] not in seeds or not seeds.get(c["slug"])
    ]

    ensure_collection(collection_id, reset=reset_collection)

    singles: dict[str, list[dict[str, Any]]] = {s: [] for s in target_slugs}
    hashes: dict[str, list[int]] = {s: [] for s in target_slugs}
    times: dict[str, list[float]] = {s: [] for s in target_slugs}
    md5s: dict[str, set[str]] = {s: set() for s in target_slugs}
    distinctions: list[dict[str, Any]] = []
    enrolled_ok: list[str] = []
    enroll_log: list[dict[str, Any]] = []

    # Enroll + materialize seed face-crops as ReferenceNN
    for slug in target_slugs:
        paths = seeds.get(slug) or []
        # prefer already-canonical Reference* first, then others by size
        paths = sorted(
            paths,
            key=lambda p: (
                0 if re.search(r"Reference\d+", p.name, re.I) else 1,
                -p.stat().st_size,
            ),
        )
        seen_md5: set[str] = set()
        seed_i = 0
        for path in paths:
            if len(singles[slug]) >= soft:
                break
            try:
                jpeg = to_jpeg_bytes(path=path)
            except Exception as exc:
                enroll_log.append({"slug": slug, "path": str(path), "error": str(exc)})
                continue
            if is_posterish(jpeg):
                enroll_log.append({"slug": slug, "path": str(path), "skipped": "posterish"})
                continue
            # face crop for storage + enroll
            client = _rekog()
            crop = None
            try:
                det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["DEFAULT"])
                faces = det.get("FaceDetails") or []
                if faces:
                    faces = sorted(
                        faces,
                        key=lambda f: f["BoundingBox"]["Width"] * f["BoundingBox"]["Height"],
                        reverse=True,
                    )
                    crop = crop_face(jpeg, faces[0]["BoundingBox"], pad=0.5)
            except Exception as exc:
                enroll_log.append({"slug": slug, "path": str(path), "detect_error": str(exc)})
            payload = crop or jpeg
            md = hashlib.md5(payload).hexdigest()
            if md in seen_md5 or md in md5s[slug]:
                continue
            seed_i += 1
            er = enroll_face_crop(
                payload,
                external_image_id=external_id_for_crop(slug, payload, kind="seed"),
                collection_id=collection_id,
            )
            enroll_log.append({"slug": slug, "path": str(path), **{k: v for k, v in er.items() if k != "crop_bytes"}})
            if er.get("face_count"):
                enrolled_ok.append(slug)
            n = len(singles[slug]) + 1
            dest = _write_single(preview_dir, slug, payload, n)
            singles[slug].append(
                {
                    "path": dest.name,
                    "kind": REF_KIND_SINGLE,
                    "source": "seed",
                    "similarity": 100.0,
                    "bytes": len(payload),
                }
            )
            seen_md5.add(md)
            md5s[slug].add(md)
            hashes[slug].append(ahash(payload))
            times[slug].append(-999.0)

    # Enroll faces from Principal women distinction plate if present
    for dist_name in (
        "Sally-Dorsey-Dorothy-Crowder-Profile-Distinction-Reference1.jpg",
        "Sally-Dorsey-Dorothy-Crowder-Distinction-Reference01.jpg",
    ):
        dist_path = preview_dir / dist_name
        if not dist_path.exists():
            continue
        try:
            jpeg = to_jpeg_bytes(path=dist_path)
            client = _rekog()
            det = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
            faces = sorted(det.get("FaceDetails") or [], key=lambda f: f["BoundingBox"]["Left"])
            for idx, fd in enumerate(faces[:2]):
                slug = "sally-dorsey" if idx == 0 else "dorothy-crowder"
                crop = crop_face(jpeg, fd["BoundingBox"], pad=0.5)
                if crop:
                    enroll_face_crop(
                        crop,
                        external_image_id=external_id_for_crop(slug, crop, kind="distseed"),
                        collection_id=collection_id,
                    )
                    enrolled_ok.append(slug)
            if not any(
                d.get("path") == "Sally-Dorsey-Dorothy-Crowder-Distinction-Reference01.jpg"
                for d in distinctions
            ):
                dest = _write_distinction(
                    preview_dir,
                    frozenset({"sally-dorsey", "dorothy-crowder"}),
                    jpeg,
                    1,
                )
                distinctions.append(
                    {
                        "path": dest.name,
                        "pair": ["dorothy-crowder", "sally-dorsey"],
                        "kind": REF_KIND_DISTINCTION,
                        "source": "principal",
                    }
                )
        except Exception as exc:
            logger.warning("distinction seed enroll: %s", exc)
        break

    enrolled_unique = sorted(set(enrolled_ok) | {s for s in target_slugs if singles.get(s)})
    report["enroll"] = {
        "collection_id": collection_id,
        "log_count": len(enroll_log),
        "enrolled_slugs": enrolled_unique,
        "errors": [e for e in enroll_log if e.get("error")],
    }

    if scan_film and enrolled_unique:
        film = expand_full_film(
            preview_dir=preview_dir,
            enrolled_slugs=enrolled_unique,
            singles=singles,
            hashes=hashes,
            times=times,
            md5s=md5s,
            distinctions=distinctions,
            collection_id=collection_id,
            threshold=thresh,
            soft_max=soft,
            min_seconds=min_seconds,
            samples=film_samples,
            bucket=bucket,
            source_key=source_key,
            film_start_frac=film_start_frac,
            film_end_frac=film_end_frac,
            require_grayscale=require_grayscale,
        )
        report["film_expand"] = {k: v for k, v in film.items() if k != "saved"}
    else:
        report["film_expand"] = {"skipped": True, "reason": "scan_film=false or no enrolled"}

    if scan_thumbs and enrolled_unique:
        thumbs = expand_scene_thumbs(
            preview_dir=preview_dir,
            enrolled_slugs=enrolled_unique,
            singles=singles,
            hashes=hashes,
            times=times,
            md5s=md5s,
            distinctions=distinctions,
            collection_id=collection_id,
            threshold=thresh,
            soft_max=soft,
            min_seconds=min_seconds,
            bucket=bucket,
        )
        report["thumb_expand"] = thumbs
    else:
        report["thumb_expand"] = {"skipped": True}

    report["counts"] = {s: len(singles.get(s) or []) for s in sorted(singles)}
    report["total_singles"] = sum(report["counts"].values())
    report["distinction"] = distinctions
    report["distinction_count"] = len(distinctions)
    report["singles"] = {
        s: [{k: v for k, v in row.items() if k != "crop"} for row in rows]
        for s, rows in singles.items()
    }
    report["cast_meta"] = {
        s: {
            "display_name": (cast_by_slug.get(s) or {}).get("display_name") or display_from_slug(s),
            "actor_name": (cast_by_slug.get(s) or {}).get("actor_name"),
            "principal": (cast_by_slug.get(s) or {}).get("principal"),
            "ref_count": len(singles.get(s) or []),
        }
        for s in sorted(singles)
    }
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    index_path = preview_dir / "IDENTITY-EXPAND-INDEX.json"
    index_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["index_path"] = str(index_path)
    return report


# ---------------------------------------------------------------------------
# Legacy helpers kept for callers/tests that import them
# ---------------------------------------------------------------------------


def enroll_principal_refs(
    by_char: dict[str, list[Path]],
    *,
    slugs: tuple[str, ...] | list[str] = MAIN_FOUR,
    collection_id: str = COLLECTION_ID,
) -> dict[str, Any]:
    ensure_collection(collection_id)
    enrolled = []
    for slug in slugs:
        for i, path in enumerate(by_char.get(slug) or [], start=1):
            try:
                jpeg = to_jpeg_bytes(path=path)
                er = enroll_face_crop(
                    jpeg,
                    external_image_id=external_id_for_crop(slug, jpeg, kind="seed"),
                    collection_id=collection_id,
                )
                enrolled.append({"slug": slug, "path": str(path), **er})
            except Exception as exc:
                enrolled.append({"slug": slug, "path": str(path), "error": str(exc)})
    return {"collection_id": collection_id, "enrolled": enrolled}


def re_enroll_from_preview(
    preview_dir: Path | None = None,
    *,
    collection_id: str = COLLECTION_ID,
    reset_collection: bool = False,
    slugs: list[str] | None = None,
) -> dict[str, Any]:
    """Re-IndexFaces from local singles using stable content-hash ExternalImageIds.

    Does **not** reset the collection unless explicitly requested. Safe post-purge
    hygiene: same crop bytes → same ExternalImageId (overwrite).
    """
    from app.agent_curation.paths import char_ref_preview_dir

    preview = preview_dir or char_ref_preview_dir()
    ensure_collection(collection_id, reset=reset_collection)
    want = set(slugs) if slugs else None
    enrolled: list[dict[str, Any]] = []
    skipped = 0
    if not preview.exists():
        return {
            "collection_id": collection_id,
            "enrolled": [],
            "skipped": 0,
            "error": "preview_missing",
        }
    for path in sorted(preview.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg"}:
            continue
        if "Distinction" in path.name or "distinction" in path.name:
            continue
        slug = slug_from_filename(path.name)
        if not slug or slug.startswith("dual-"):
            skipped += 1
            continue
        slug = _NAME_ALIASES.get(slug, slug)
        if want is not None and slug not in want:
            continue
        try:
            jpeg = to_jpeg_bytes(path=path)
            if is_posterish(jpeg):
                skipped += 1
                continue
            er = enroll_face_crop(
                jpeg,
                external_image_id=external_id_for_crop(slug, jpeg, kind="re"),
                collection_id=collection_id,
            )
            enrolled.append({"slug": slug, "path": path.name, **{k: v for k, v in er.items() if k != "crop_bytes"}})
        except Exception as exc:
            enrolled.append({"slug": slug, "path": path.name, "error": str(exc)})
    ok = sum(1 for e in enrolled if e.get("face_count"))
    return {
        "collection_id": collection_id,
        "reset": reset_collection,
        "enrolled_ok": ok,
        "attempted": len(enrolled),
        "skipped": skipped,
        "enrolled": enrolled[:50],  # cap log size
    }


def renumber_canonical(
    preview_dir: Path, slugs: tuple[str, ...] | list[str] = MAIN_FOUR
) -> dict[str, list[str]]:
    """Legacy: ensure zero-padded face-crop ReferenceNN names (no re-expand)."""
    result: dict[str, list[str]] = {}
    for slug in slugs:
        paths = []
        for p in preview_dir.iterdir():
            if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg"}:
                continue
            if slug_from_filename(p.name) == slug and "distinction" not in p.name.lower():
                paths.append(p)
        paths = sorted(paths, key=lambda p: p.name)
        names = []
        for i, p in enumerate(paths[:SOFT_MAX_REFS_PER_CHAR], start=1):
            dest = preview_dir / f"{display_from_slug(slug)}-Reference{i:02d}.jpg"
            if p.resolve() != dest.resolve():
                dest.write_bytes(to_jpeg_bytes(path=p))
            names.append(dest.name)
        result[slug] = names
    return result
