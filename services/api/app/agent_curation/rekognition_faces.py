"""AWS Rekognition face mining + Collection match for AC-3.

DetectFaces = attributes (gender/emotion/bbox).
Collection IndexFaces + SearchFacesByImage = same-person across scenes.

Rekognition accepts JPEG/PNG only. WebP thumbs convert via Pillow.
No console project required — collection created on demand via API.
"""
from __future__ import annotations

import io
import logging
import re
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION = "maliburoad-hero-faces"
MATCH_THRESHOLD = 90.0  # SearchFacesByImage FaceMatchThreshold
_SID_SAFE = re.compile(r"[^a-zA-Z0-9_.\-:]+")


def _is_jpeg_png(key: str | None) -> bool:
    if not key:
        return False
    lower = key.lower()
    return lower.endswith((".jpg", ".jpeg", ".png"))


def _is_webp(key: str | None) -> bool:
    return bool(key and key.lower().endswith(".webp"))


def _client(region: str | None = None):
    import boto3

    return boto3.client("rekognition", region_name=region or settings.aws_region or "us-east-1")


def _s3(region: str | None = None):
    import boto3

    return boto3.client("s3", region_name=region or settings.aws_region or "us-east-1")


def _parse_faces(resp: dict[str, Any], max_faces: int = 8) -> list[dict[str, Any]]:
    faces: list[dict[str, Any]] = []
    for face in (resp.get("FaceDetails") or [])[:max_faces]:
        box = face.get("BoundingBox") or {}
        emotions = face.get("Emotions") or []
        top_emotion = None
        if emotions:
            top = max(emotions, key=lambda e: float(e.get("Confidence") or 0))
            top_emotion = top.get("Type")
        faces.append(
            {
                "confidence": float(face.get("Confidence") or 0),
                "bbox": {
                    "left": box.get("Left"),
                    "top": box.get("Top"),
                    "width": box.get("Width"),
                    "height": box.get("Height"),
                },
                "age_range": face.get("AgeRange"),
                "gender": (face.get("Gender") or {}).get("Value"),
                "emotion": top_emotion,
            }
        )
    return faces


def load_image_jpeg_bytes(*, bucket: str, key: str, region: str | None = None) -> bytes | None:
    """Return JPEG bytes for Rekognition (converts WebP when needed)."""
    try:
        raw = _s3(region).get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception:
        return None
    if _is_jpeg_png(key):
        # PNG works with Rekognition; pass through. JPEG pass through.
        if key.lower().endswith(".png"):
            return raw
        return raw
    if _is_webp(key):
        try:
            from PIL import Image
        except ImportError:
            logger.warning("Pillow missing — cannot convert WebP: %s", key)
            return None
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)
        return buf.getvalue()
    return None


def detect_faces_bytes(
    jpeg_bytes: bytes,
    *,
    region: str | None = None,
    max_faces: int = 8,
) -> list[dict[str, Any]]:
    """DetectFaces on raw JPEG/PNG bytes."""
    from botocore.exceptions import ClientError

    client = _client(region)
    try:
        resp = client.detect_faces(Image={"Bytes": jpeg_bytes}, Attributes=["ALL"])
        return _parse_faces(resp, max_faces)
    except ClientError as exc:
        logger.warning("DetectFaces bytes failed: %s", exc)
        return []


def detect_faces_on_s3_object(
    *,
    bucket: str,
    key: str,
    region: str | None = None,
    max_faces: int = 8,
) -> list[dict[str, Any]]:
    """Return face summaries from an S3 image (JPEG/PNG direct; WebP via convert)."""
    from botocore.exceptions import ClientError

    jpeg = load_image_jpeg_bytes(bucket=bucket, key=key, region=region)
    if not jpeg:
        return []
    client = _client(region)
    try:
        if _is_jpeg_png(key) and not key.lower().endswith(".png"):
            # Prefer S3Object for native JPEG to avoid re-upload cost
            resp = client.detect_faces(
                Image={"S3Object": {"Bucket": bucket, "Name": key}},
                Attributes=["ALL"],
            )
        else:
            resp = client.detect_faces(Image={"Bytes": jpeg}, Attributes=["ALL"])
        return _parse_faces(resp, max_faces)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        logger.warning("Rekognition DetectFaces failed %s/%s: %s %s", bucket, key, code, exc)
        return []
    except Exception:
        logger.exception("Rekognition path failed %s/%s", bucket, key)
        return []


def ensure_collection(collection_id: str = DEFAULT_COLLECTION, *, region: str | None = None) -> str:
    """Create collection if missing. Returns collection id."""
    from botocore.exceptions import ClientError

    client = _client(region)
    try:
        client.describe_collection(CollectionId=collection_id)
        return collection_id
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
            raise
    client.create_collection(CollectionId=collection_id)
    logger.info("Created Rekognition collection %s", collection_id)
    return collection_id


def _external_id(scene_id: str, face_idx: int = 0) -> str:
    safe = _SID_SAFE.sub("-", scene_id)[:80]
    return f"{safe}__f{face_idx}"[:255]


def index_faces_for_scene(
    *,
    bucket: str,
    key: str,
    scene_id: str,
    collection_id: str = DEFAULT_COLLECTION,
    region: str | None = None,
    max_faces: int = 5,
) -> list[dict[str, Any]]:
    """Index faces from a thumb into the collection. Returns face records."""
    from botocore.exceptions import ClientError

    jpeg = load_image_jpeg_bytes(bucket=bucket, key=key, region=region)
    if not jpeg:
        return []
    client = _client(region)
    try:
        ensure_collection(collection_id, region=region)
        resp = client.index_faces(
            CollectionId=collection_id,
            Image={"Bytes": jpeg},
            ExternalImageId=_external_id(scene_id, 0),
            MaxFaces=max_faces,
            QualityFilter="AUTO",
            DetectionAttributes=["DEFAULT"],
        )
    except ClientError as exc:
        logger.warning("IndexFaces failed %s: %s", scene_id, exc)
        return []

    out: list[dict[str, Any]] = []
    for rec in resp.get("FaceRecords") or []:
        face = rec.get("Face") or {}
        out.append(
            {
                "face_id": face.get("FaceId"),
                "external_image_id": face.get("ExternalImageId"),
                "confidence": float(face.get("Confidence") or 0),
                "bbox": face.get("BoundingBox"),
            }
        )
    return out


def search_matches(
    *,
    face_id: str,
    collection_id: str = DEFAULT_COLLECTION,
    region: str | None = None,
    threshold: float = MATCH_THRESHOLD,
    max_faces: int = 20,
) -> list[dict[str, Any]]:
    from botocore.exceptions import ClientError

    client = _client(region)
    try:
        resp = client.search_faces(
            CollectionId=collection_id,
            FaceId=face_id,
            FaceMatchThreshold=threshold,
            MaxFaces=max_faces,
        )
    except ClientError as exc:
        logger.warning("SearchFaces failed %s: %s", face_id, exc)
        return []
    matches = []
    for m in resp.get("FaceMatches") or []:
        f = m.get("Face") or {}
        matches.append(
            {
                "face_id": f.get("FaceId"),
                "external_image_id": f.get("ExternalImageId"),
                "similarity": float(m.get("Similarity") or 0),
            }
        )
    return matches


def cluster_indexed_faces(
    indexed_by_scene: dict[str, list[dict[str, Any]]],
    *,
    collection_id: str = DEFAULT_COLLECTION,
    region: str | None = None,
    threshold: float = MATCH_THRESHOLD,
) -> dict[str, Any]:
    """
    Union-find style clusters from SearchFaces.
    Returns {clusters: [{cluster_id, scene_ids, face_ids}], scene_to_cluster: {...}}.
    """
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    face_to_scene: dict[str, str] = {}
    for sid, faces in indexed_by_scene.items():
        for f in faces:
            fid = f.get("face_id")
            if not fid:
                continue
            face_to_scene[fid] = sid
            parent.setdefault(fid, fid)

    for fid in list(face_to_scene.keys()):
        for m in search_matches(
            face_id=fid, collection_id=collection_id, region=region, threshold=threshold
        ):
            mid = m.get("face_id")
            if mid and mid in face_to_scene:
                union(fid, mid)

    groups: dict[str, list[str]] = {}
    for fid in face_to_scene:
        root = find(fid)
        groups.setdefault(root, []).append(fid)

    clusters = []
    scene_to_cluster: dict[str, str] = {}
    for i, (root, fids) in enumerate(sorted(groups.items(), key=lambda kv: -len(kv[1]))):
        cid = f"cluster-{i+1:03d}"
        scenes = sorted({face_to_scene[f] for f in fids})
        clusters.append({"cluster_id": cid, "scene_ids": scenes, "face_ids": fids, "size": len(scenes)})
        for s in scenes:
            # Prefer larger cluster if already mapped
            prev = scene_to_cluster.get(s)
            if not prev or len(scenes) > 1:
                scene_to_cluster[s] = cid

    return {
        "collection_id": collection_id,
        "clusters": clusters,
        "scene_to_cluster": scene_to_cluster,
        "multi_scene_clusters": sum(1 for c in clusters if c["size"] > 1),
    }


def resolve_thumb_key(scene: dict[str, Any], bucket: str, region: str | None = None) -> str | None:
    sid = scene.get("id")
    keys = [
        scene.get("thumb_key"),
        f"fan/thumbs/{sid}.jpg",
        f"fan/thumbs/{sid}.jpeg",
        f"fan/thumbs/{sid}.png",
        f"fan/thumbs/{sid}.webp",
        f"thumbs/{sid}.jpg",
        f"thumbs/{sid}.webp",
    ]
    s3 = _s3(region)
    for key in keys:
        if not key:
            continue
        if not (_is_jpeg_png(key) or _is_webp(key)):
            continue
        try:
            s3.head_object(Bucket=bucket, Key=key)
            return key
        except Exception:
            continue
    return None


def mine_hero_thumbs(
    catalog: dict[str, Any],
    *,
    bucket: str | None = None,
    limit: int = 20,
    use_collection: bool = True,
    collection_id: str = DEFAULT_COLLECTION,
) -> dict[str, Any]:
    """DetectFaces on hero thumbs; optionally IndexFaces + cluster for cross-scene match."""
    bucket = bucket or settings.creative_source_bucket or "maliburoad-creatives-source-371397508650"
    region = settings.aws_region or "us-east-1"
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")][:limit]
    results: dict[str, Any] = {
        "bucket": bucket,
        "scenes": {},
        "faces_total": 0,
        "indexed_total": 0,
        "collection_id": collection_id if use_collection else None,
        "clusters": None,
    }
    indexed_by_scene: dict[str, list[dict[str, Any]]] = {}

    if use_collection:
        try:
            ensure_collection(collection_id, region=region)
        except Exception as exc:
            logger.warning("ensure_collection failed, DetectFaces only: %s", exc)
            use_collection = False
            results["collection_error"] = str(exc)

    for scene in heroes:
        sid = scene.get("id")
        if not sid:
            continue
        used_key = resolve_thumb_key(scene, bucket, region)
        faces: list[dict[str, Any]] = []
        indexed: list[dict[str, Any]] = []
        if used_key:
            faces = detect_faces_on_s3_object(bucket=bucket, key=used_key, region=region)
            if use_collection and faces:
                indexed = index_faces_for_scene(
                    bucket=bucket,
                    key=used_key,
                    scene_id=sid,
                    collection_id=collection_id,
                    region=region,
                )
                indexed_by_scene[sid] = indexed
                results["indexed_total"] += len(indexed)

        results["scenes"][sid] = {
            "thumb_key": used_key,
            "faces": faces,
            "face_count": len(faces),
            "indexed": indexed,
        }
        results["faces_total"] += len(faces)
        ops = scene.setdefault("ops", {})
        ops["agent_face_count"] = len(faces)
        if faces:
            ops["agent_faces"] = faces[:5]
        if used_key:
            ops["agent_face_thumb"] = used_key
        if indexed:
            ops["agent_face_ids"] = [f.get("face_id") for f in indexed if f.get("face_id")]

    if use_collection and indexed_by_scene:
        try:
            cluster_info = cluster_indexed_faces(
                indexed_by_scene, collection_id=collection_id, region=region
            )
            results["clusters"] = cluster_info
            for sid, cid in (cluster_info.get("scene_to_cluster") or {}).items():
                for scene in heroes:
                    if scene.get("id") == sid:
                        scene.setdefault("ops", {})["agent_face_cluster"] = cid
                        break
        except Exception as exc:
            logger.warning("cluster_indexed_faces failed: %s", exc)
            results["cluster_error"] = str(exc)

    return results
