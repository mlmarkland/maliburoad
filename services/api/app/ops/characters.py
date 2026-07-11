"""Ops character reference factory — taxonomy, anchors, publish gates (PR-CR-0/1/2)."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from app.config import settings
from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.character_ref_pipeline import (
    anchors_complete,
    approve_synthetic_tier,
    assign_synthetic_view,
    build_pipeline_manifest_stub,
    merge_manifest_stub,
    pipeline_manifest_key,
    queue_synthetic_tier,
)
from app.ops.character_ref_types import LENS_CLASSES
from app.ops.character_utils import slugify_character_name
ANCHOR_STATUSES = frozenset({"anchor_approved", "synthetic_approved"})


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def load_character_taxonomy() -> dict[str, Any]:
    candidates = [
        _repo_root() / "data" / "character-taxonomy.json",
        Path(__file__).resolve().parents[2] / "data" / "character-taxonomy.json",
    ]
    for path in candidates:
        if path.exists():
            with path.open(encoding="utf-8") as handle:
                return json.load(handle)
    raise FileNotFoundError("character-taxonomy.json not found")


def load_cast_bible() -> dict[str, Any]:
    candidates = [
        _repo_root() / "data" / "cast-bible.json",
        Path(__file__).resolve().parents[2] / "data" / "cast-bible.json",
    ]
    for path in candidates:
        if path.exists():
            with path.open(encoding="utf-8") as handle:
                return json.load(handle)
    raise FileNotFoundError("cast-bible.json not found")


def _slot_index(taxonomy: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {slot["slot_id"]: slot for slot in taxonomy.get("slots", [])}


def _characters(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """Return characters as a list (ops SSOT). Coerces agent-curation dict map → list in place."""
    assets = catalog.setdefault("assets", {})
    raw = assets.get("characters")
    if isinstance(raw, dict):
        characters: list[dict[str, Any]] = []
        for key, value in raw.items():
            if not isinstance(value, dict):
                continue
            row = dict(value)
            if not row.get("id"):
                row["id"] = str(key)
            characters.append(row)
        assets["characters"] = characters
        return characters
    if isinstance(raw, list):
        return raw
    characters = []
    assets["characters"] = characters
    return characters


def _find_character(catalog: dict[str, Any], character_id: str) -> dict[str, Any] | None:
    for character in _characters(catalog):
        if character.get("id") == character_id:
            return character
    return None


def _view_key(slot_id: str, lens_class: str | None) -> str:
    if lens_class:
        return f"{slot_id}:{lens_class}"
    return slot_id


def _find_view(character: dict[str, Any], slot_id: str, lens_class: str | None = None) -> dict[str, Any] | None:
    for view in character.get("views") or []:
        if view.get("slot_id") != slot_id:
            continue
        if lens_class and view.get("lens_class") != lens_class:
            continue
        if not lens_class and view.get("lens_class"):
            continue
        return view
    return None


def _anchors_approved_count(character: dict[str, Any], required_slots: list[str]) -> int:
    count = 0
    for slot_id in required_slots:
        view = _find_view(character, slot_id)
        if view and view.get("status") == "anchor_approved":
            count += 1
    return count


def _character_status(character: dict[str, Any], taxonomy: dict[str, Any]) -> str:
    if character.get("status") == "live":
        return "live"
    required = taxonomy.get("prove_required_slots") or []
    approved = _anchors_approved_count(character, required)
    if approved >= len(required):
        return "anchors_complete"
    return "draft"


def _character_summary(character: dict[str, Any], taxonomy: dict[str, Any]) -> dict[str, Any]:
    required = taxonomy.get("prove_required_slots") or []
    return {
        "id": character.get("id"),
        "display_name": character.get("display_name"),
        "actor_name": character.get("actor_name"),
        "status": _character_status(character, taxonomy),
        "anchors_approved_count": _anchors_approved_count(character, required),
        "tier_a_required": len(required),
        "anchors_complete": anchors_complete(character, taxonomy),
        "pipeline_mode": character.get("pipeline_mode", "batch"),
        "principal": character.get("principal"),
        "source_scenes": character.get("source_scenes") or [],
    }


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def load_pipeline_manifest(character_id: str) -> dict[str, Any] | None:
    if not settings.creative_source_bucket:
        return None
    client = _s3_client()
    key = pipeline_manifest_key(character_id)
    try:
        response = client.get_object(Bucket=settings.creative_source_bucket, Key=key)
        return json.loads(response["Body"].read().decode("utf-8"))
    except Exception as exc:
        error_code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        if error_code == "NoSuchKey" or exc.__class__.__name__ == "NoSuchKey":
            return None
        return None


def save_pipeline_manifest(character: dict[str, Any], existing: dict[str, Any] | None = None) -> str:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    manifest = merge_manifest_stub(existing, character)
    client = _s3_client()
    key = pipeline_manifest_key(character["id"])
    client.put_object(
        Bucket=settings.creative_source_bucket,
        Key=key,
        Body=json.dumps(manifest, indent=2) + "\n",
        ContentType="application/json",
    )
    return key


def import_cast_bible(*, replace: bool = True) -> dict[str, Any]:
    """Seed assets.characters[] + assets.actors[] from director-verified cast bible (IMDb)."""
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    bible = load_cast_bible()
    entries = bible.get("cast") or []
    if not entries:
        raise ValueError("cast-bible.json has no cast entries")

    existing_by_id = {c.get("id"): c for c in _characters(catalog) if c.get("id")}
    imported: list[dict[str, Any]] = []
    actors_imported: list[dict[str, Any]] = []
    bible_ids: set[str] = set()
    imdb_id = bible.get("imdb_title_id") or "tt2914760"
    source_url = bible.get("source_url")

    for entry in entries:
        display_name = (entry.get("display_name") or "").strip()
        actor_name = (entry.get("actor_name") or "").strip()
        if not display_name:
            continue
        char_id = slugify_character_name(display_name)
        bible_ids.add(char_id)
        prior = existing_by_id.get(char_id) or {}
        imported.append(
            {
                "id": char_id,
                "display_name": display_name,
                "actor_name": actor_name or None,
                "status": prior.get("status", "draft"),
                "pipeline_mode": prior.get("pipeline_mode", "batch"),
                "parent_character_id": prior.get("parent_character_id"),
                "source_scenes": list(prior.get("source_scenes") or []),
                "views": list(prior.get("views") or []),
                "principal": bool(entry.get("principal")),
                "cast_bible_source": bible.get("source"),
                "enrichment": {
                    "source": "cast_bible",
                    "imdb_title_id": imdb_id,
                    "source_url": source_url,
                    "actor_name": actor_name or None,
                    "tags": ["cast_bible", "imdb_named_character"]
                    + (["principal"] if entry.get("principal") else []),
                },
            }
        )
        if actor_name:
            actors_imported.append(
                {
                    "id": slugify_character_name(actor_name),
                    "display_name": actor_name,
                    "character_ids": [char_id],
                    "character_names": [display_name],
                    "principal": bool(entry.get("principal")),
                    "enrichment": {
                        "source": "cast_bible",
                        "imdb_title_id": imdb_id,
                        "source_url": source_url,
                        "tags": ["cast_bible", "imdb_billed_actor"]
                        + (["principal"] if entry.get("principal") else []),
                    },
                }
            )

    if replace:
        prior = _characters(catalog)
        removed = sum(1 for c in prior if c.get("id") not in bible_ids)
        catalog["assets"]["characters"] = imported
        catalog["assets"]["actors"] = actors_imported
    else:
        present = {c.get("id") for c in _characters(catalog)}
        created = 0
        for row in imported:
            if row["id"] in present:
                for index, character in enumerate(_characters(catalog)):
                    if character.get("id") == row["id"]:
                        character["display_name"] = row["display_name"]
                        character["actor_name"] = row["actor_name"]
                        character["principal"] = row.get("principal")
                        character["cast_bible_source"] = row.get("cast_bible_source")
                        character["enrichment"] = row.get("enrichment")
                        _characters(catalog)[index] = character
                        break
            else:
                _characters(catalog).append(row)
                created += 1
        # merge actors by id
        existing_actors = {
            a.get("id"): a
            for a in (catalog.get("assets") or {}).get("actors") or []
            if isinstance(a, dict) and a.get("id")
        }
        for a in actors_imported:
            existing_actors[a["id"]] = {**(existing_actors.get(a["id"]) or {}), **a}
        catalog.setdefault("assets", {})["actors"] = list(existing_actors.values())
        publish_catalog(catalog)
        characters = _characters(catalog)
        return {
            "mode": "merge",
            "created": created,
            "removed": 0,
            "total": len(characters),
            "actors": len(catalog["assets"].get("actors") or []),
            "characters": [_character_summary(c, taxonomy) for c in characters],
            "source": bible.get("source"),
        }

    publish_catalog(catalog)
    characters = _characters(catalog)
    return {
        "mode": "replace",
        "created": len(imported),
        "removed": max(0, removed),
        "total": len(characters),
        "actors": len(actors_imported),
        "characters": [_character_summary(c, taxonomy) for c in characters],
        "source": bible.get("source"),
    }


def _character_names_from_catalog(catalog: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        for name in (scene.get("metadata") or {}).get("characters") or []:
            cleaned = (name or "").strip()
            if cleaned:
                names.add(cleaned)
    return names


def bootstrap_characters_from_enrichment(*, dry_run: bool = False) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    existing_ids = {c.get("id") for c in _characters(catalog)}
    names = _character_names_from_catalog(catalog)

    would_create = [
        {"id": slugify_character_name(name), "display_name": name}
        for name in sorted(names)
        if slugify_character_name(name) not in existing_ids
    ]

    if dry_run:
        return {
            "dry_run": True,
            "would_create": len(would_create),
            "characters": would_create,
            "created": 0,
            "total": len(existing_ids),
        }

    created = 0
    for entry in would_create:
        char_id = entry["id"]
        _characters(catalog).append(
            {
                "id": char_id,
                "display_name": entry["display_name"],
                "status": "draft",
                "pipeline_mode": "batch",
                "parent_character_id": None,
                "source_scenes": [],
                "views": [],
            }
        )
        existing_ids.add(char_id)
        created += 1

    if created:
        publish_catalog(catalog)

    characters = _characters(catalog)
    return {
        "dry_run": False,
        "created": created,
        "total": len(characters),
        "characters": [_character_summary(c, taxonomy) for c in characters],
    }


def list_characters() -> dict[str, Any]:
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    characters = sorted(_characters(catalog), key=lambda c: (c.get("display_name") or c.get("id") or "").lower())
    return {
        "characters": [_character_summary(c, taxonomy) for c in characters],
        "prove_required_slots": taxonomy.get("prove_required_slots") or [],
    }


def _merged_sheet(character: dict[str, Any], taxonomy: dict[str, Any]) -> dict[str, Any]:
    slots = taxonomy.get("slots") or []
    views_by_key: dict[str, dict[str, Any]] = {}
    for view in character.get("views") or []:
        key = _view_key(view.get("slot_id", ""), view.get("lens_class"))
        views_by_key[key] = view

    sheet_slots: list[dict[str, Any]] = []
    for slot in slots:
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                key = _view_key(slot_id, lens)
                view = views_by_key.get(key)
                sheet_slots.append(
                    {
                        **slot,
                        "lens_class": lens,
                        "view": view,
                        "status": (view or {}).get("status", "empty"),
                    }
                )
        else:
            view = views_by_key.get(slot_id)
            sheet_slots.append(
                {
                    **slot,
                    "lens_class": None,
                    "view": view,
                    "status": (view or {}).get("status", "empty"),
                }
            )

    pipeline = load_pipeline_manifest(character.get("id") or "") or build_pipeline_manifest_stub(character)
    candidates = (pipeline.get("mining") or {}).get("candidates_by_slot") or {}

    return {
        "character": {
            "id": character.get("id"),
            "display_name": character.get("display_name"),
            "actor_name": character.get("actor_name"),
            "status": _character_status(character, taxonomy),
            "pipeline_mode": character.get("pipeline_mode", "batch"),
            "source_scenes": character.get("source_scenes") or [],
            "views": character.get("views") or [],
            "anchors_complete": anchors_complete(character, taxonomy),
        },
        "slots": sheet_slots,
        "prove_required_slots": taxonomy.get("prove_required_slots") or [],
        "anchors_approved_count": _anchors_approved_count(
            character, taxonomy.get("prove_required_slots") or []
        ),
        "pipeline": {
            "manifest_key": pipeline_manifest_key(character.get("id") or ""),
            "candidates_by_slot": candidates,
            "synthetics": pipeline.get("synthetics") or {},
        },
    }


def get_character(character_id: str) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")
    return _merged_sheet(character, taxonomy)


def _anchor_source_key(character_id: str, slot_id: str, lens_class: str | None) -> str:
    if lens_class:
        return f"fan/characters/{character_id}/anchors/{slot_id}_{lens_class}.jpg"
    return f"fan/characters/{character_id}/anchors/{slot_id}.jpg"


def presign_character_upload(
    character_id: str,
    *,
    slot_id: str,
    lens_class: str | None = None,
    content_type: str = "image/jpeg",
) -> dict[str, str]:
    taxonomy = load_character_taxonomy()
    slot = _slot_index(taxonomy).get(slot_id)
    if not slot:
        raise ValueError(f"Unknown slot_id: {slot_id}")
    if slot.get("tier") == "D" and slot.get("allowed_lens_classes"):
        if not lens_class or lens_class not in LENS_CLASSES:
            raise ValueError("lens_class required for Tier D closeup upload")
        allowed = slot.get("allowed_lens_classes") or []
        if lens_class not in allowed:
            raise ValueError(f"lens_class {lens_class} not allowed for {slot_id}")

    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")

    source_key = _anchor_source_key(character_id, slot_id, lens_class)
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    upload_url = client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.creative_source_bucket,
            "Key": source_key,
            "ContentType": content_type,
        },
        ExpiresIn=3600,
    )
    return {"upload_url": upload_url, "source_key": source_key, "content_type": content_type}


def _validate_anchor_source_key(character_id: str, source_key: str) -> None:
    allowed_prefixes = (
        f"fan/characters/{character_id}/anchors/",
        f"fan/characters/{character_id}/pipeline/candidates/",
    )
    if not any(source_key.startswith(prefix) for prefix in allowed_prefixes):
        raise ValueError("source_key must be under character anchors or pipeline candidates prefix")
    if "/synthetic/" in source_key:
        raise ValueError("Tier A anchors cannot use synthetic source keys")


def _normalize_anchor_source_key(
    character_id: str,
    source_key: str,
    *,
    slot_id: str,
    lens_class: str | None,
) -> str:
    anchor_key = _anchor_source_key(character_id, slot_id, lens_class)
    candidate_prefix = f"fan/characters/{character_id}/pipeline/candidates/"
    if not source_key.startswith(candidate_prefix):
        return source_key
    if not settings.creative_source_bucket:
        return anchor_key
    client = _s3_client()
    response = client.get_object(Bucket=settings.creative_source_bucket, Key=source_key)
    body = response["Body"].read()
    content_type = response.get("ContentType") or "image/jpeg"
    client.put_object(
        Bucket=settings.creative_source_bucket,
        Key=anchor_key,
        Body=body,
        ContentType=content_type,
    )
    return anchor_key


def patch_character(character_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    slot_map = _slot_index(taxonomy)
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")

    action = patch.get("action")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if action == "link_scenes":
        scenes = patch.get("source_scenes") or []
        if not isinstance(scenes, list):
            raise ValueError("source_scenes must be a list")
        character["source_scenes"] = [str(s).strip() for s in scenes if str(s).strip()]
        try:
            save_pipeline_manifest(character, load_pipeline_manifest(character_id))
        except ValueError:
            pass

    elif action == "assign_anchor":
        slot_id = (patch.get("slot_id") or "").strip()
        lens_class = (patch.get("lens_class") or "").strip() or None
        source_key = (patch.get("source_key") or "").strip()
        if not slot_id or not source_key:
            raise ValueError("slot_id and source_key required for assign_anchor")

        slot = slot_map.get(slot_id)
        if not slot:
            raise ValueError(f"Unknown slot_id: {slot_id}")
        if slot.get("tier") == "A" and patch.get("source") == "synthetic":
            raise ValueError("Tier A anchors must be real film frames, not synthetic")
        _validate_anchor_source_key(character_id, source_key)
        source_key = _normalize_anchor_source_key(
            character_id,
            source_key,
            slot_id=slot_id,
            lens_class=lens_class,
        )

        if slot.get("tier") == "D" and slot.get("allowed_lens_classes"):
            if not lens_class or lens_class not in LENS_CLASSES:
                raise ValueError("lens_class required for Tier D anchor")

        view = _find_view(character, slot_id, lens_class) or {
            "slot_id": slot_id,
            "tier": slot.get("tier"),
            "azimuth_deg": slot.get("azimuth_deg"),
            "elevation_deg": slot.get("elevation_deg"),
            "framing": slot.get("framing"),
            "lens_class": lens_class,
            "source": "frame",
        }
        view.update(
            {
                "source_key": source_key,
                "status": "anchor_approved",
                "scene_id": patch.get("scene_id"),
                "timecode": patch.get("timecode"),
                "approved_at": now,
            }
        )
        views = character.setdefault("views", [])
        replaced = False
        for index, existing in enumerate(views):
            if existing.get("slot_id") == slot_id and existing.get("lens_class") == lens_class:
                views[index] = view
                replaced = True
                break
        if not replaced:
            views.append(view)
        if character.get("status") != "live":
            character["status"] = "draft"

    elif action == "tag_lens_class":
        slot_id = (patch.get("slot_id") or "").strip()
        lens_class = (patch.get("lens_class") or "").strip()
        if not slot_id or lens_class not in LENS_CLASSES:
            raise ValueError("slot_id and valid lens_class required")
        view = _find_view(character, slot_id)
        if not view:
            raise ValueError("No view to tag — assign anchor first")
        view["lens_class"] = lens_class

    elif action == "publish_character":
        required = taxonomy.get("prove_required_slots") or []
        for slot_id in required:
            view = _find_view(character, slot_id)
            if not view or view.get("status") != "anchor_approved":
                raise ValueError(f"Missing anchor_approved for required slot: {slot_id}")
        character["status"] = "live"
        character["published_at"] = now

    elif action == "approve_synthetic_tier":
        tier = (patch.get("tier") or "").strip().upper()
        if not tier:
            raise ValueError("tier required for approve_synthetic_tier")
        approve_synthetic_tier(character, tier)

    elif action == "assign_synthetic":
        slot_id = (patch.get("slot_id") or "").strip()
        source_key = (patch.get("source_key") or "").strip()
        lens_class = (patch.get("lens_class") or "").strip() or None
        if not slot_id or not source_key:
            raise ValueError("slot_id and source_key required for assign_synthetic")
        prefix = f"fan/characters/{character_id}/synthetic/"
        if not source_key.startswith(prefix):
            raise ValueError("source_key must be under character synthetic prefix")
        assign_synthetic_view(
            character,
            slot_id=slot_id,
            source_key=source_key,
            lens_class=lens_class,
            derived_from_slot_id=patch.get("derived_from_slot_id"),
        )

    else:
        raise ValueError(f"Unknown action: {action}")

    publish_catalog(catalog)
    return _merged_sheet(character, taxonomy)


def generate_synthetics(character_id: str, *, tier: str = "B") -> dict[str, Any]:
    catalog = load_mutable_catalog()
    taxonomy = load_character_taxonomy()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")

    queued = queue_synthetic_tier(character, tier.upper())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        existing = load_pipeline_manifest(character_id) or build_pipeline_manifest_stub(character)
        synthetics = existing.setdefault("synthetics", {})
        synthetics[tier.upper()] = {
            "status": "queued",
            "queued_at": now,
            "slot_count": len(queued),
        }
        existing["updated_at"] = now
        save_pipeline_manifest(character, existing)
    except ValueError:
        pass

    publish_catalog(catalog)
    return {
        "character_id": character_id,
        "tier": tier.upper(),
        "queued_count": len(queued),
        "queued_slots": [view.get("slot_id") for view in queued],
        "sheet": _merged_sheet(character, taxonomy),
    }


def list_live_characters() -> list[dict[str, Any]]:
    catalog = load_mutable_catalog()
    return [c for c in _characters(catalog) if c.get("status") == "live"]