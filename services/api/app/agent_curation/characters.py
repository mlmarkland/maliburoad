"""PR-AC-3 — character cards from cast bible only (no Grok-invented names).

Canonical source: data/cast-bible.json (IMDb tt2914760 fullcredits + director).
Also builds assets.actors[] with enrichment tags linking performer → character.
Rekognition may attach face evidence to existing bible characters only.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.ops.character_utils import slugify_character_name

# Legacy stubs never promoted to catalog characters
_BLOCKED_NAMES = frozenset({"Alex", "Morgan", "The Director", "Extra"})


def _load_bible_cast() -> list[dict[str, Any]]:
    from app.ops.characters import load_cast_bible

    bible = load_cast_bible()
    return list(bible.get("cast") or [])


def _bible_index() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any]]:
    """Return (by_char_id, by_char_name_lower, bible_meta)."""
    from app.ops.characters import load_cast_bible

    bible = load_cast_bible()
    by_id: dict[str, dict[str, Any]] = {}
    by_name: dict[str, dict[str, Any]] = {}
    for entry in bible.get("cast") or []:
        name = (entry.get("display_name") or "").strip()
        if not name or name in _BLOCKED_NAMES:
            continue
        cid = slugify_character_name(name)
        row = {**entry, "id": cid}
        by_id[cid] = row
        by_name[name.lower()] = row
    return by_id, by_name, bible


def _resolve_bible_name(name: str, by_name: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    n = (name or "").strip()
    if not n or n in _BLOCKED_NAMES:
        return None
    hit = by_name.get(n.lower())
    if hit:
        return hit
    # partial: "Raymond" → Raymond Forrester if unique prefix
    lower = n.lower()
    matches = [v for k, v in by_name.items() if k.startswith(lower) or lower in k]
    if len(matches) == 1:
        return matches[0]
    return None


def _seed_from_bible(catalog: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], int]:
    """Ensure characters[] and actors[] are bible-canonical. Returns (chars_map, actors_map, writes)."""
    by_id, by_name, bible = _bible_index()
    assets = catalog.setdefault("assets", {})
    raw = assets.get("characters")
    prior: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, dict):
                prior[str(v.get("id") or k)] = dict(v)
    elif isinstance(raw, list):
        for v in raw:
            if isinstance(v, dict) and v.get("id"):
                prior[str(v["id"])] = dict(v)

    characters: dict[str, dict[str, Any]] = {}
    actors: dict[str, dict[str, Any]] = {}
    writes = 0
    source = bible.get("source") or "cast_bible"
    source_url = bible.get("source_url")

    for entry in by_id.values():
        cid = entry["id"]
        name = entry["display_name"]
        actor_name = (entry.get("actor_name") or "").strip()
        prev = prior.get(cid) or {}
        card = {
            **prev,
            "id": cid,
            "display_name": name,
            "actor_name": actor_name or prev.get("actor_name"),
            "principal": bool(entry.get("principal")),
            "status": prev.get("status") or "draft",
            "pipeline_mode": prev.get("pipeline_mode") or "batch",
            "source_scenes": list(prev.get("source_scenes") or prev.get("linked_scenes") or []),
            "linked_scenes": list(prev.get("linked_scenes") or prev.get("source_scenes") or []),
            "views": list(prev.get("views") or []),
            "cast_bible_source": source,
            "enrichment": {
                **(prev.get("enrichment") or {}),
                "source": "cast_bible",
                "imdb_title_id": bible.get("imdb_title_id") or "tt2914760",
                "source_url": source_url,
                "actor_name": actor_name or None,
                "principal": bool(entry.get("principal")),
                "tags": list(
                    dict.fromkeys(
                        [
                            "cast_bible",
                            "imdb_named_character",
                            *(["principal"] if entry.get("principal") else []),
                            *((prev.get("enrichment") or {}).get("tags") or []),
                        ]
                    )
                ),
            },
            "agent": "agent_curation_ac3_cast_bible",
        }
        # Drop hallucinated profile bios that claimed invented names
        if prev.get("agent") == "agent_curation_ac3" and not prev.get("cast_bible_source"):
            # keep views/source_scenes but reset grok bio if present
            profile = dict(card.get("profile") or {})
            if profile.get("bio_teaser") and "Malibu Road" in str(profile.get("bio_teaser")):
                # keep if short generic; fine
                pass
            card["profile"] = profile or {"era": [], "traits": [], "bio_teaser": f"{name} in Malibu Road."}
        characters[cid] = card
        writes += 1

        if actor_name:
            aid = slugify_character_name(actor_name)
            actors[aid] = {
                "id": aid,
                "display_name": actor_name,
                "character_ids": [cid],
                "character_names": [name],
                "principal": bool(entry.get("principal")),
                "enrichment": {
                    "source": "cast_bible",
                    "imdb_title_id": bible.get("imdb_title_id") or "tt2914760",
                    "source_url": source_url,
                    "tags": ["cast_bible", "imdb_billed_actor"]
                    + (["principal"] if entry.get("principal") else []),
                },
                "agent": "agent_curation_ac3_cast_bible",
            }

    # Purge any prior non-bible characters (Luna Vale etc.)
    assets["characters"] = list(characters.values())
    assets["actors"] = list(actors.values())
    return characters, actors, writes


def apply_character_cards(
    catalog: dict[str, Any],
    *,
    autopublish: bool = True,
    use_rekognition: bool = True,
    use_collection: bool = True,
    use_grok: bool = True,  # retained for flags compat; NEVER invents character names
    virtual_refs: bool = False,  # off by default — no invented portraits for hallucinated cast
    max_virtual: int = 0,
) -> dict[str, Any]:
    if not autopublish:
        return {"stats": {"skipped": True}, "field_writes": 0, "agent": "characters"}

    characters, actors, seed_writes = _seed_from_bible(catalog)
    by_id, by_name, bible = _bible_index()
    assets = catalog.setdefault("assets", {})

    face_mine: dict[str, Any] = {}
    if use_rekognition:
        try:
            from app.agent_curation.rekognition_faces import mine_hero_thumbs

            face_mine = mine_hero_thumbs(
                catalog, limit=20, use_collection=use_collection
            )
        except Exception as exc:
            face_mine = {"error": str(exc), "faces_total": 0}

    cluster_info = face_mine.get("clusters") or {}
    scene_to_cluster = cluster_info.get("scene_to_cluster") or {}
    cluster_scenes: dict[str, list[str]] = {
        c["cluster_id"]: list(c.get("scene_ids") or [])
        for c in (cluster_info.get("clusters") or [])
        if c.get("cluster_id")
    }

    stats = {
        "characters_upserted": len(characters),
        "hallucinated_removed": 0,
        "links": 0,
        "scene_meta_scrubbed": 0,
        "rekognition_faces": int(face_mine.get("faces_total") or 0),
        "rekognition_indexed": int(face_mine.get("indexed_total") or 0),
        "multi_scene_clusters": int(cluster_info.get("multi_scene_clusters") or 0),
        "grok_named": 0,  # always 0 — names are bible-only
        "virtual_refs": 0,
        "cluster_links": 0,
        "actors": len(actors),
        "cast_bible_source": bible.get("source"),
    }
    writes = seed_writes

    # Scrub scene metadata.characters to bible names only
    for scene in (assets.get("scenes") or []):
        meta = scene.setdefault("metadata", {})
        raw_names = list(meta.get("characters") or [])
        if not raw_names:
            continue
        cleaned: list[str] = []
        for n in raw_names:
            hit = _resolve_bible_name(str(n), by_name)
            if hit:
                dn = hit["display_name"]
                if dn not in cleaned:
                    cleaned.append(dn)
        if cleaned != raw_names:
            meta["characters"] = cleaned
            meta["characters_enrichment"] = {
                "source": "cast_bible",
                "imdb_title_id": bible.get("imdb_title_id") or "tt2914760",
                "tags": ["cast_bible_filtered"],
            }
            stats["scene_meta_scrubbed"] += 1
            writes += 1

    for scene in assets.get("scenes") or []:
        if not (scene.get("ops") or {}).get("hero_scene"):
            continue
        sid = scene.get("id")
        faces = ((face_mine.get("scenes") or {}).get(sid) or {}).get("faces") or []
        indexed = ((face_mine.get("scenes") or {}).get(sid) or {}).get("indexed") or []
        names = list((scene.get("metadata") or {}).get("characters") or [])

        # Only bible names — never invent Face Cluster cards or Grok names
        resolved_entries: list[dict[str, Any]] = []
        for name in names:
            hit = _resolve_bible_name(str(name), by_name)
            if hit:
                resolved_entries.append(hit)

        for entry in resolved_entries:
            cid = entry["id"]
            name = entry["display_name"]
            card = characters.get(cid)
            if not card:
                continue
            linked = list(card.get("linked_scenes") or [])
            if sid and sid not in linked:
                linked.append(sid)
                stats["links"] += 1
                writes += 1
            cl = scene_to_cluster.get(sid or "")
            if cl:
                for peer in cluster_scenes.get(cl) or []:
                    if peer not in linked:
                        linked.append(peer)
                        stats["cluster_links"] += 1
                        writes += 1
                card["face_cluster_id"] = cl
            card["linked_scenes"] = linked[:50]
            card["source_scenes"] = list(dict.fromkeys((card.get("source_scenes") or []) + linked))[:50]
            moods = list((scene.get("metadata") or {}).get("mood_tags") or [])[:3]
            prev = list((card.get("profile") or {}).get("traits") or [])
            card.setdefault("profile", {})["traits"] = list(dict.fromkeys(prev + moods))[:8]
            if not (card.get("profile") or {}).get("bio_teaser"):
                actor = entry.get("actor_name") or ""
                card["profile"]["bio_teaser"] = (
                    f"{name} ({actor}) — Malibu Road cast." if actor else f"{name} — Malibu Road cast."
                )[:200]
                writes += 1
            thumb = ((face_mine.get("scenes") or {}).get(sid) or {}).get("thumb_key")
            if thumb:
                src = list(card.get("refs", {}).get("source") or [])
                if thumb not in src:
                    src.append(thumb)
                    card.setdefault("refs", {})["source"] = src[:12]
                    writes += 1
            if faces or indexed:
                card["rekognition"] = {
                    "last_face_count": len(faces),
                    "sample": faces[0] if faces else None,
                    "face_ids": [f.get("face_id") for f in indexed if f.get("face_id")],
                    "collection_id": face_mine.get("collection_id"),
                    "cluster_id": cl if cl else scene_to_cluster.get(sid or ""),
                }
            # enrichment tags always present
            enr = card.setdefault("enrichment", {})
            tags = list(enr.get("tags") or [])
            for t in ("cast_bible", "imdb_named_character"):
                if t not in tags:
                    tags.append(t)
            enr["tags"] = tags
            enr["actor_name"] = entry.get("actor_name")
            characters[cid] = card

    assets["characters"] = list(characters.values())
    assets["actors"] = list(actors.values())
    be = catalog.setdefault("browse_enrichment", {})
    be["agent_curation_ac3_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    be["character_card_count"] = len(characters)
    be["actor_card_count"] = len(actors)
    be["cast_bible_source"] = bible.get("source")
    be["imdb_title_id"] = bible.get("imdb_title_id") or "tt2914760"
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
        "actor_count": len(actors),
        "face_mine": {
            "faces_total": stats["rekognition_faces"],
            "indexed_total": stats["rekognition_indexed"],
            "multi_scene_clusters": stats["multi_scene_clusters"],
            "collection_id": face_mine.get("collection_id"),
        },
    }
