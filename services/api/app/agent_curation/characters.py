"""PR-AC-3 — character cards: Rekognition faces + Grok 4.5 naming/bios + virtual ref stubs."""
from __future__ import annotations

import re
from typing import Any

_SLUG = re.compile(r"[^a-z0-9]+")


def _char_id(name: str) -> str:
    slug = _SLUG.sub("-", (name or "").lower()).strip("-")[:40]
    return f"char-{slug or 'unknown'}"


def _grok_name_bio(scene: dict[str, Any], face: dict[str, Any] | None) -> dict[str, str] | None:
    try:
        from app.agent_curation.xai_client import grok_json
    except Exception:
        return None
    face_bits = ""
    if face:
        face_bits = f"gender={face.get('gender')} emotion={face.get('emotion')} age={face.get('age_range')}"
    data = grok_json(
        "You name Malibu Road characters for a film marketing site. "
        "JSON keys: display_name (2 words max), bio_teaser (1 sentence spoiler-safe).",
        f"scene_title={scene.get('title')!r} face={face_bits} "
        f"existing_cast={(scene.get('metadata') or {}).get('characters')}",
    )
    if not isinstance(data, dict):
        return None
    name = (data.get("display_name") or "").strip()
    bio = (data.get("bio_teaser") or "").strip()
    if not name:
        return None
    return {"display_name": name[:40], "bio_teaser": (bio or f"{name} in Malibu Road.")[:200]}


def _try_virtual_ref(character_id: str, display_name: str, catalog: dict[str, Any]) -> str | None:
    """Best-effort Grok Imagine still; returns S3 key if stored, else None."""
    try:
        from app.gen.adapters import get_api_key
        from app.gen.clients.grok_imagine import IMAGE_MODEL, XAI_BASE, _headers
        import httpx
        import boto3
        from app.config import settings

        if not get_api_key("grok_imagine"):
            return None
        prompt = (
            f"Cinematic character reference portrait of {display_name} from the film Malibu Road, "
            f"neo-noir psychedelic lighting, film still, facing camera, high detail, no text"
        )
        with httpx.Client(timeout=120.0) as client:
            # xAI image generation endpoint (best effort — may vary by API version)
            r = client.post(
                f"{XAI_BASE}/images/generations",
                headers=_headers(),
                json={"model": IMAGE_MODEL, "prompt": prompt, "n": 1},
            )
            if r.status_code >= 400:
                return None
            data = r.json()
            url = None
            if isinstance(data.get("data"), list) and data["data"]:
                url = data["data"][0].get("url")
            if not url:
                return None
            img = client.get(url, timeout=60.0)
            if img.status_code >= 400:
                return None
            bucket = settings.creative_source_bucket or "maliburoad-creatives-source-371397508650"
            key = f"fan/characters/{character_id}/virtual/profile-001.jpg"
            boto3.client("s3", region_name=settings.aws_region or "us-east-1").put_object(
                Bucket=bucket,
                Key=key,
                Body=img.content,
                ContentType="image/jpeg",
            )
            return key
    except Exception:
        return None


def apply_character_cards(
    catalog: dict[str, Any],
    *,
    autopublish: bool = True,
    use_rekognition: bool = True,
    use_collection: bool = True,
    use_grok: bool = True,
    virtual_refs: bool = True,
    max_virtual: int = 3,
) -> dict[str, Any]:
    if not autopublish:
        return {"stats": {"skipped": True}, "field_writes": 0, "agent": "characters"}

    face_mine: dict[str, Any] = {}
    if use_rekognition:
        try:
            from app.agent_curation.rekognition_faces import mine_hero_thumbs

            face_mine = mine_hero_thumbs(
                catalog, limit=20, use_collection=use_collection
            )
        except Exception as exc:
            face_mine = {"error": str(exc), "faces_total": 0}

    scenes = (catalog.get("assets") or {}).get("scenes") or []
    assets = catalog.setdefault("assets", {})
    # Normalize list|dict → id-keyed map for upserts; write list (ops SSOT) at end
    raw_chars = assets.get("characters")
    characters: dict[str, dict[str, Any]] = {}
    if isinstance(raw_chars, dict):
        for key, value in raw_chars.items():
            if isinstance(value, dict):
                row = dict(value)
                if not row.get("id"):
                    row["id"] = str(key)
                characters[str(row["id"])] = row
    elif isinstance(raw_chars, list):
        for value in raw_chars:
            if isinstance(value, dict) and value.get("id"):
                characters[str(value["id"])] = dict(value)

    cluster_info = face_mine.get("clusters") or {}
    scene_to_cluster = cluster_info.get("scene_to_cluster") or {}
    cluster_scenes: dict[str, list[str]] = {
        c["cluster_id"]: list(c.get("scene_ids") or [])
        for c in (cluster_info.get("clusters") or [])
        if c.get("cluster_id")
    }

    stats = {
        "characters_upserted": 0,
        "links": 0,
        "rekognition_faces": int(face_mine.get("faces_total") or 0),
        "rekognition_indexed": int(face_mine.get("indexed_total") or 0),
        "multi_scene_clusters": int(cluster_info.get("multi_scene_clusters") or 0),
        "grok_named": 0,
        "virtual_refs": 0,
        "cluster_links": 0,
    }
    writes = 0
    virtual_budget = max_virtual if virtual_refs else 0

    for scene in scenes:
        if not (scene.get("ops") or {}).get("hero_scene"):
            continue
        sid = scene.get("id")
        faces = ((face_mine.get("scenes") or {}).get(sid) or {}).get("faces") or []
        indexed = ((face_mine.get("scenes") or {}).get(sid) or {}).get("indexed") or []
        names = list((scene.get("metadata") or {}).get("characters") or [])

        # If faces found but no cast names, ask Grok for a name
        if use_grok and faces and not names:
            resolved = _grok_name_bio(scene, faces[0])
            if resolved:
                names = [resolved["display_name"]]
                meta = scene.setdefault("metadata", {})
                meta["characters"] = names
                stats["grok_named"] += 1
                writes += 1

        # Cluster-only identity (no cast name): synthetic card per face cluster
        if not names and scene_to_cluster.get(sid or ""):
            cl = scene_to_cluster[sid]
            names = [f"Face Cluster {cl.replace('cluster-', '')}"]

        for name in names:
            name = str(name).strip()
            if not name or name in {"Alex", "Morgan"}:
                continue
            cid = _char_id(name)
            card = characters.get(cid) or {
                "id": cid,
                "display_name": name,
                "profile": {"era": [], "traits": [], "bio_teaser": ""},
                "refs": {"source": [], "virtual": []},
                "linked_scenes": [],
                "confidence": 0.6,
                "agent": "agent_curation_ac3",
            }
            linked = list(card.get("linked_scenes") or [])
            if sid and sid not in linked:
                linked.append(sid)
                stats["links"] += 1
                writes += 1
            # Expand links via Rekognition collection cluster
            cl = scene_to_cluster.get(sid or "")
            if cl:
                for peer in cluster_scenes.get(cl) or []:
                    if peer not in linked:
                        linked.append(peer)
                        stats["cluster_links"] += 1
                        writes += 1
                card["face_cluster_id"] = cl
            card["linked_scenes"] = linked[:50]
            card["display_name"] = name
            moods = list((scene.get("metadata") or {}).get("mood_tags") or [])[:3]
            prev = list((card.get("profile") or {}).get("traits") or [])
            card.setdefault("profile", {})["traits"] = list(dict.fromkeys(prev + moods))[:8]
            if not (card.get("profile") or {}).get("bio_teaser"):
                if use_grok:
                    resolved = _grok_name_bio(scene, faces[0] if faces else None)
                    if resolved and resolved.get("bio_teaser"):
                        card["profile"]["bio_teaser"] = resolved["bio_teaser"]
                        stats["grok_named"] += 1
                if not card["profile"].get("bio_teaser"):
                    card["profile"]["bio_teaser"] = f"{name} — a presence in Malibu Road."
                writes += 1
            thumb = ((face_mine.get("scenes") or {}).get(sid) or {}).get("thumb_key")
            if thumb:
                src = list(card.get("refs", {}).get("source") or [])
                if thumb not in src:
                    src.append(thumb)
                    card.setdefault("refs", {})["source"] = src[:12]
                    writes += 1
            if virtual_budget > 0 and not (card.get("refs") or {}).get("virtual"):
                key = _try_virtual_ref(cid, name, catalog)
                if key:
                    card.setdefault("refs", {}).setdefault("virtual", []).append(key)
                    stats["virtual_refs"] += 1
                    virtual_budget -= 1
                    writes += 1
            if faces or indexed:
                card["rekognition"] = {
                    "last_face_count": len(faces),
                    "sample": faces[0] if faces else None,
                    "face_ids": [f.get("face_id") for f in indexed if f.get("face_id")],
                    "collection_id": face_mine.get("collection_id"),
                    "cluster_id": cl if cl else scene_to_cluster.get(sid or ""),
                }
                card["confidence"] = min(
                    0.98, 0.55 + 0.05 * len(faces) + (0.1 if cl and (cluster_scenes.get(cl) or [0]) and len(cluster_scenes.get(cl) or []) > 1 else 0)
                )
            if cid not in characters:
                stats["characters_upserted"] += 1
                writes += 1
            characters[cid] = card

    # Ops SSOT: characters is a list of cards (not a map)
    assets["characters"] = list(characters.values())
    be = catalog.setdefault("browse_enrichment", {})
    be["agent_curation_ac3_at"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    be["character_card_count"] = len(characters)
    be["rekognition_faces_total"] = stats["rekognition_faces"]
    be["rekognition_indexed_total"] = stats["rekognition_indexed"]
    be["rekognition_multi_scene_clusters"] = stats["multi_scene_clusters"]
    if face_mine.get("collection_id"):
        be["rekognition_collection_id"] = face_mine["collection_id"]

    return {
        "stats": stats,
        "field_writes": writes,
        "agent": "characters",
        "character_count": len(characters),
        "face_mine": {
            "faces_total": stats["rekognition_faces"],
            "indexed_total": stats["rekognition_indexed"],
            "multi_scene_clusters": stats["multi_scene_clusters"],
            "collection_id": face_mine.get("collection_id"),
        },
    }
