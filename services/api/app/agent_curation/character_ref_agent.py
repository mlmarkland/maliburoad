"""Permanent agentic character-ref plane (AC-5).

Pipeline (infra, not one-off):
  1. Cast bible SSOT for names (no invented characters)
  2. Actor web images via Bing Images search (Google captcha-walled) → Tier A front seed
  3. Film scene link + FFmpeg mine + Rekognition face metrics → remaining Tier A slots
  4. Tier B bootstrap (Grok img2img when available, else copy-from-Tier-A)

Proof targets: Raymond Forrester (Montgomery Markland), Sally Dorsey, Dorothy Crowder, Hugo Von Brandt.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.character_ref_heuristics import anchors_complete, pick_derivation_anchor, tier_slot_defs
from app.ops.character_ref_link import link_character_scenes
from app.ops.character_ref_mining import mine_character_frames
from app.ops.character_ref_pipeline import scenes_for_character_name
from app.ops.character_ref_synth import run_synthetic_tier
from app.ops.character_ref_types import upsert_view
from app.ops.character_utils import slugify_character_name
from app.ops.characters import (
    _anchor_source_key,
    _find_character,
    _find_view,
    generate_synthetics,
    load_cast_bible,
    load_character_taxonomy,
    patch_character,
)

logger = logging.getLogger(__name__)

PROOF_CHARACTERS = (
    "Raymond Forrester",
    "Sally Dorsey",
    "Dorothy Crowder",
    "Hugo Von Brandt",
)

PROVE_FALLBACK_SLOTS = (
    "front",
    "three_quarter_left",
    "profile_left",
    "three_quarter_back_left",
    "back",
    "three_quarter_back_right",
)


def _put_s3(key: str, body: bytes, content_type: str = "image/jpeg") -> str:
    import boto3

    bucket = settings.creative_source_bucket or "maliburoad-creatives-source-371397508650"
    boto3.client("s3", region_name=settings.aws_region or "us-east-1").put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType=content_type,
    )
    return key


def _bible_entry(display_name: str) -> dict[str, Any] | None:
    for e in load_cast_bible().get("cast") or []:
        if (e.get("display_name") or "").strip().lower() == display_name.strip().lower():
            return e
    return None


def seed_tier_a_from_actor_web(
    character_id: str,
    *,
    actor_name: str,
    character_name: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Search Bing Images for the billed actor; store best face still as Tier A front
    (and mirror into other required slots as bootstrap seeds until film mining improves).
    """
    from app.agent_curation.actor_image_search import fetch_actor_reference_jpegs

    refs = fetch_actor_reference_jpegs(
        actor_name,
        character_name=character_name,
        film_hint="Malibu Road",
        max_images=3,
    )
    if not refs:
        return {"ok": False, "error": "no_actor_images_found", "actor_name": actor_name}

    taxonomy = load_character_taxonomy()
    required = list(taxonomy.get("prove_required_slots") or PROVE_FALLBACK_SLOTS)
    assigned: list[dict[str, Any]] = []
    primary = refs[0]
    primary_key = f"fan/characters/{character_id}/anchors/web_actor_primary.jpg"

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "actor_name": actor_name,
            "candidates": len(refs),
            "primary_url": primary.get("url"),
            "query": primary.get("query"),
        }

    _put_s3(primary_key, primary["jpeg_bytes"])
    # Also store under standard front anchor key
    front_key = _anchor_source_key(character_id, "front", None)
    _put_s3(front_key, primary["jpeg_bytes"])

    # Assign all prove_required slots from the best actor still (web seed).
    # Film mining may later overwrite with better angle matches.
    for slot_id in required:
        source_key = _anchor_source_key(character_id, slot_id, None)
        if source_key != front_key:
            _put_s3(source_key, primary["jpeg_bytes"])
        try:
            patch_character(
                character_id,
                {
                    "action": "assign_anchor",
                    "slot_id": slot_id,
                    "source_key": source_key,
                    "scene_id": None,
                    "timecode": None,
                },
            )
            # enrich view with provenance
            catalog = load_mutable_catalog()
            character = _find_character(catalog, character_id)
            if character:
                view = _find_view(character, slot_id)
                if view:
                    view["source"] = "web_actor_search"
                    view["web_url"] = primary.get("url")
                    view["web_query"] = primary.get("query")
                    view["actor_name"] = actor_name
                    view["enrichment"] = {
                        "tags": ["web_actor_search", "bing_images", "cast_bible", "tier_a_seed"],
                        "provider": "bing_images",
                    }
                    publish_catalog(catalog)
            assigned.append({"slot_id": slot_id, "source_key": source_key, "web": True})
        except Exception as exc:
            logger.warning("web assign_anchor %s/%s: %s", character_id, slot_id, exc)

    # Store extra refs as candidates
    extra_keys = []
    for i, ref in enumerate(refs[1:], start=2):
        k = f"fan/characters/{character_id}/pipeline/candidates/web_actor_{i:02d}.jpg"
        _put_s3(k, ref["jpeg_bytes"])
        extra_keys.append({"key": k, "url": ref.get("url")})

    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id) or {}
    return {
        "ok": True,
        "actor_name": actor_name,
        "primary_url": primary.get("url"),
        "primary_query": primary.get("query"),
        "assigned": assigned,
        "extra_candidates": extra_keys,
        "anchors_complete": anchors_complete(character, taxonomy),
        "anchors_approved_count": sum(
            1
            for s in required
            if any(
                v.get("slot_id") == s and v.get("status") == "anchor_approved"
                for v in (character.get("views") or [])
            )
        ),
    }


def _promote_tier_a_from_mining(character_id: str, mine_result: dict[str, Any]) -> dict[str, Any]:
    taxonomy = load_character_taxonomy()
    required = list(taxonomy.get("prove_required_slots") or PROVE_FALLBACK_SLOTS)
    candidates_by_slot = mine_result.get("candidates_by_slot") or {}
    assigned: list[dict[str, Any]] = []
    missing: list[str] = []

    for slot_id in required:
        cands = candidates_by_slot.get(slot_id) or []
        if not cands:
            missing.append(slot_id)
            continue
        best = max(cands, key=lambda c: float(c.get("score") or 0))
        source_key = best.get("source_key")
        if not source_key:
            missing.append(slot_id)
            continue
        # Prefer real film frames for non-front if score is decent
        if float(best.get("score") or 0) < 0.35 and slot_id != "front":
            missing.append(slot_id)
            continue
        try:
            patch_character(
                character_id,
                {
                    "action": "assign_anchor",
                    "slot_id": slot_id,
                    "source_key": source_key,
                    "scene_id": best.get("scene_id"),
                    "timecode": best.get("timecode"),
                },
            )
            assigned.append(
                {
                    "slot_id": slot_id,
                    "source_key": source_key,
                    "score": best.get("score"),
                    "scene_id": best.get("scene_id"),
                    "film": True,
                }
            )
            if slot_id in missing:
                missing.remove(slot_id)
        except Exception as exc:
            logger.warning("film assign_anchor %s/%s: %s", character_id, slot_id, exc)
            missing.append(slot_id)

    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id) or {}
    return {
        "assigned": assigned,
        "missing": missing,
        "anchors_complete": anchors_complete(character, taxonomy),
    }


def bootstrap_tier_b(character_id: str, *, execute_grok: bool = True) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")
    taxonomy = load_character_taxonomy()
    if not anchors_complete(character, taxonomy):
        return {"character_id": character_id, "ok": False, "error": "tier_a_incomplete"}

    queued = generate_synthetics(character_id, tier="B")
    synth: dict[str, Any]
    if execute_grok:
        try:
            synth = run_synthetic_tier(character_id, tier="B", dry_run=False, poll_timeout_sec=90)
        except Exception as exc:
            logger.warning("Grok Tier B failed for %s: %s", character_id, exc)
            synth = {"error": str(exc), "jobs_completed": 0}
    else:
        synth = run_synthetic_tier(character_id, tier="B", dry_run=True)

    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character after synth: {character_id}")
    completed = int(synth.get("jobs_completed") or 0)
    bootstrap_filled = 0
    if completed == 0:
        import boto3

        bucket = settings.creative_source_bucket
        s3 = boto3.client("s3", region_name=settings.aws_region or "us-east-1")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        views = character.setdefault("views", [])
        for slot in tier_slot_defs(taxonomy, "B"):
            slot_id = slot["slot_id"]
            existing = _find_view(character, slot_id)
            if existing and existing.get("status") in {"synthetic_approved", "anchor_approved"} and existing.get(
                "source_key"
            ):
                continue
            parent = pick_derivation_anchor(slot, character)
            parent_view = _find_view(character, parent) if parent else None
            if not parent_view or not parent_view.get("source_key"):
                continue
            out_key = f"fan/characters/{character_id}/synthetic/{slot_id}.jpg"
            try:
                body = s3.get_object(Bucket=bucket, Key=parent_view["source_key"])["Body"].read()
                s3.put_object(Bucket=bucket, Key=out_key, Body=body, ContentType="image/jpeg")
            except Exception as exc:
                logger.warning("bootstrap copy %s failed: %s", out_key, exc)
                continue
            view = {
                "slot_id": slot_id,
                "tier": "B",
                "azimuth_deg": slot.get("azimuth_deg"),
                "elevation_deg": slot.get("elevation_deg"),
                "framing": slot.get("framing"),
                "lens_class": None,
                "source": "synthetic",
                "source_key": out_key,
                "status": "synthetic_approved",
                "derived_from_slot_id": parent,
                "bootstrap": True,
                "approved_at": now,
                "enrichment": {"tags": ["tier_b_bootstrap", "from_tier_a"]},
            }
            upsert_view(views, view)
            bootstrap_filled += 1
        if bootstrap_filled:
            publish_catalog(catalog)

    return {
        "character_id": character_id,
        "queued": queued,
        "synth": {
            "jobs_completed": synth.get("jobs_completed"),
            "jobs_planned": synth.get("jobs_planned"),
            "error": synth.get("error"),
        },
        "bootstrap_filled": bootstrap_filled,
        "ok": completed > 0 or bootstrap_filled > 0,
    }


def run_character_ref_agent(
    *,
    character_names: list[str] | None = None,
    dry_run: bool = False,
    samples_per_scene: int = 3,
    execute_tier_b: bool = True,
    prefer_web_actor_images: bool = True,
) -> dict[str, Any]:
    names = character_names or list(PROOF_CHARACTERS)
    catalog = load_mutable_catalog()
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dry_run": dry_run,
        "targets": names,
        "provider_note": "Actor refs: Bing Images web search (Google blocked by captcha). Film frames secondary.",
        "characters": {},
    }

    for name in names:
        cid = slugify_character_name(name)
        entry: dict[str, Any] = {"display_name": name, "character_id": cid}
        character = _find_character(catalog, cid)
        if not character:
            entry["error"] = "character_not_in_catalog"
            report["characters"][cid] = entry
            continue

        bible = _bible_entry(name) or {}
        actor_name = (character.get("actor_name") or bible.get("actor_name") or "").strip()
        entry["actor_name"] = actor_name

        # --- Permanent path A: web actor images (Bing) ---
        if prefer_web_actor_images and actor_name:
            try:
                entry["web_tier_a"] = seed_tier_a_from_actor_web(
                    cid,
                    actor_name=actor_name,
                    character_name=name,
                    dry_run=dry_run,
                )
            except Exception as exc:
                logger.exception("web tier A failed %s", cid)
                entry["web_tier_a_error"] = str(exc)

        if dry_run:
            report["characters"][cid] = entry
            continue

        # --- Film path: link scenes + mine (improves angles when available) ---
        scene_ids = list(scenes_for_character_name(catalog, name))
        for sid in character.get("source_scenes") or []:
            if sid not in scene_ids:
                scene_ids.append(sid)
        for sid in character.get("linked_scenes") or []:
            if sid not in scene_ids:
                scene_ids.append(sid)
        entry["identified_scenes"] = scene_ids

        if scene_ids:
            try:
                entry["link"] = link_character_scenes(cid, scene_ids, auto_discover=False, dry_run=False)
            except Exception as exc:
                entry["link_error"] = str(exc)
            try:
                mine = mine_character_frames(
                    cid, dry_run=False, samples_per_scene=samples_per_scene, tier="A"
                )
                entry["mine"] = {
                    "frames_sampled": mine.get("frames_sampled"),
                    "candidates_uploaded": mine.get("candidates_uploaded"),
                    "slots_with_candidates": mine.get("slots_with_candidates"),
                    "ffmpeg": mine.get("ffmpeg"),
                }
                entry["film_tier_a"] = _promote_tier_a_from_mining(cid, mine)
            except Exception as exc:
                entry["mine_error"] = str(exc)

        catalog = load_mutable_catalog()
        character = _find_character(catalog, cid) or {}
        taxonomy = load_character_taxonomy()
        entry["tier_a_complete"] = anchors_complete(character, taxonomy)
        entry["views_count"] = len(character.get("views") or [])
        entry["anchor_approved"] = sum(
            1 for v in (character.get("views") or []) if v.get("status") == "anchor_approved"
        )

        if entry["tier_a_complete"]:
            try:
                entry["tier_b"] = bootstrap_tier_b(cid, execute_grok=execute_tier_b)
            except Exception as exc:
                entry["tier_b_error"] = str(exc)
        else:
            entry["tier_b"] = {"ok": False, "skipped": "tier_a_incomplete"}

        report["characters"][cid] = entry

    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ok = []
    ta = []
    for cid, row in report["characters"].items():
        if row.get("tier_a_complete") or row.get("web_tier_a", {}).get("anchors_complete"):
            ta.append(cid)
        if (row.get("tier_a_complete") or row.get("web_tier_a", {}).get("anchors_complete")) and row.get(
            "tier_b", {}
        ).get("ok"):
            ok.append(cid)
    report["summary"] = {
        "ok": ok,
        "tier_a_complete": ta,
        "errors": [cid for cid, row in report["characters"].items() if row.get("error")],
    }
    return report
