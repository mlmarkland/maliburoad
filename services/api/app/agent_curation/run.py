"""PR-AC-0 orchestrator — run agent curation plane end-to-end."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.agent_curation.caption_seo import apply_caption_seo
from app.agent_curation.characters import apply_character_cards
from app.agent_curation.chop_rank import apply_chop_rank
from app.agent_curation.flags import load_flags, write_default_flags
from app.agent_curation.paths import status_path
from app.agent_curation.publisher import load_local_catalog, publish_s3, write_local_catalog
from app.agent_curation.scorecard_loop import apply_scorecard_loop

logger = logging.getLogger(__name__)


def run_curation(
    *,
    dry_run: bool = False,
    force_no_publish: bool = False,
) -> dict[str, Any]:
    write_default_flags()
    flags = load_flags()
    autopublish = bool(flags.get("autopublish", True)) and not force_no_publish and not dry_run

    catalog = load_local_catalog()
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dry_run": dry_run,
        "autopublish": autopublish,
        "flags": flags,
        "agents": [],
        "field_writes_total": 0,
        "human_writes": 0,  # this run is 100% agent
        "agent_write_ratio": 1.0,
    }

    # AC-4 scorecard loop first (flags recaption), then caption/SEO
    if flags.get("run_scorecard_loop", True):
        events = None
        try:
            from app.events import list_events

            events = list_events(limit=200)
        except Exception:
            events = None
        r = apply_scorecard_loop(catalog, events=events)
        report["agents"].append(r)
        report["field_writes_total"] += int(r.get("field_writes") or 0)

    if flags.get("run_chop_rank", True):
        r = apply_chop_rank(
            catalog,
            max_heroes=int(flags.get("max_heroes") or 40),
            autopublish=autopublish or dry_run,
        )
        report["agents"].append(r)
        report["field_writes_total"] += int(r.get("field_writes") or 0)

    if flags.get("run_caption_seo", True):
        r = apply_caption_seo(
            catalog,
            confidence_threshold=float(flags.get("confidence_threshold") or 0.55),
            seo_threshold=float(flags.get("seo_threshold") or 0.5),
            autopublish=autopublish or dry_run,
            use_grok=bool(flags.get("use_grok", True)),
        )
        report["agents"].append(r)
        report["field_writes_total"] += int(r.get("field_writes") or 0)

    if flags.get("run_characters", True):
        r = apply_character_cards(
            catalog,
            autopublish=autopublish or dry_run,
            use_rekognition=bool(flags.get("use_rekognition", True)),
            use_collection=bool(flags.get("use_rekognition_collection", True)),
            use_grok=bool(flags.get("use_grok", True)),
            virtual_refs=bool(flags.get("virtual_refs", False)),
            max_virtual=int(flags.get("max_virtual_refs") or 0),
        )
        report["agents"].append(r)
        report["field_writes_total"] += int(r.get("field_writes") or 0)

    if flags.get("run_scene_tag_enrich", True) and (autopublish or dry_run):
        try:
            from app.agent_curation.scene_tag_enrich import apply_scene_tag_enrich

            voice_by_scene = None
            voice_path = (flags.get("scene_tag_voice_activity_path") or "").strip()
            if flags.get("scene_tag_use_voice_match", True) and voice_path:
                from app.agent_curation.scene_tag_enrich import (
                    load_voice_activity_for_scenes,
                )

                voice_by_scene = load_voice_activity_for_scenes(voice_path) or None

            r = apply_scene_tag_enrich(
                catalog,
                dry_run=dry_run,
                max_chars=int(flags.get("scene_tag_max_chars") or 6),
                use_face_match=bool(flags.get("scene_tag_use_face_match", True)),
                use_voice_match=bool(flags.get("scene_tag_use_voice_match", True)),
                use_bible_mention=bool(flags.get("scene_tag_use_bible_mention", True)),
                use_neighbor=bool(flags.get("scene_tag_use_neighbor", False)),
                use_continuity=bool(flags.get("scene_tag_use_continuity", True)),
                continuity_gap_sec=float(
                    flags.get("scene_tag_continuity_gap_sec") or 18.0
                ),
                face_threshold=float(flags.get("scene_tag_face_threshold") or 96.0),
                respect_ops_manual=bool(flags.get("scene_tag_respect_ops_manual", True)),
                fill_metadata=bool(flags.get("scene_tag_fill_metadata", True)),
                replace_agent=bool(flags.get("scene_tag_replace_agent", True)),
                voice_by_scene=voice_by_scene,
                seed_faces_from_evidence=bool(
                    flags.get("scene_tag_seed_faces_from_evidence", False)
                ),
            )
            report["agents"].append(r)
            report["field_writes_total"] += int(r.get("field_writes") or 0)
            report["scene_tag_enrich"] = r
        except Exception as exc:
            logger.exception("scene_tag_enrich failed")
            report["agents"].append(
                {"agent": "scene_tag_enrich", "error": str(exc), "field_writes": 0}
            )

    # C: optional automatic cloud voice identity after tag (tenant never uses laptop)
    if flags.get("run_avn_voice_identity_on_ingest") and (autopublish or dry_run):
        try:
            from app.agent_curation.voice_identity_job import run_voice_identity_job

            vj = run_voice_identity_job(dry_run=bool(dry_run))
            report["agents"].append(
                {
                    "agent": "avn_voice_identity_job",
                    "field_writes": int(vj.get("enroll_count") or 0),
                    "status": vj.get("status"),
                    "match_smoke_all_hit": vj.get("match_smoke_all_hit"),
                }
            )
            report["avn_voice_identity"] = vj
        except Exception as exc:
            logger.exception("avn_voice_identity_on_ingest failed")
            report["agents"].append(
                {
                    "agent": "avn_voice_identity_job",
                    "error": str(exc),
                    "field_writes": 0,
                }
            )

    # AC-5 permanent character-ref agent (web actor images + Tier A/B)
    if flags.get("run_character_refs", True) and (autopublish or dry_run):
        try:
            from app.agent_curation.character_ref_agent import PROOF_CHARACTERS, run_character_ref_agent

            names = flags.get("character_ref_targets") or list(PROOF_CHARACTERS)
            if isinstance(names, str):
                names = [n.strip() for n in names.split(",") if n.strip()]
            r = run_character_ref_agent(
                character_names=list(names),
                dry_run=dry_run,
                samples_per_scene=int(flags.get("character_ref_samples") or 3),
                execute_tier_b=bool(flags.get("character_ref_tier_b", True)) and not dry_run,
                prefer_web_actor_images=bool(flags.get("character_ref_web_images", True)),
            )
            report["agents"].append(
                {
                    "agent": "character_ref_agent",
                    "field_writes": len(r.get("summary", {}).get("tier_a_complete") or []),
                    "stats": r.get("summary"),
                    "targets": r.get("targets"),
                }
            )
            report["character_ref"] = r.get("summary")
        except Exception as exc:
            logger.exception("character_ref_agent failed")
            report["agents"].append(
                {"agent": "character_ref_agent", "error": str(exc), "field_writes": 0}
            )

    # AC identity expand — face-crop singles + distinction pairs (local preview only)
    if flags.get("run_identity_expand", True) and (autopublish or dry_run):
        try:
            from app.agent_curation.identity_expand import run_identity_expand
            from app.agent_curation.paths import char_ref_preview_dir

            id_slugs = flags.get("identity_expand_slugs")
            if isinstance(id_slugs, str):
                id_slugs = [s.strip() for s in id_slugs.split(",") if s.strip()]
            r = run_identity_expand(
                preview_dir=char_ref_preview_dir(),
                soft_max=int(flags.get("identity_expand_soft_max") or 24),
                threshold=float(flags.get("identity_expand_threshold") or 96.0),
                film_samples=int(flags.get("identity_expand_film_samples") or 280),
                scan_film=bool(flags.get("identity_expand_scan_film", True)) and not dry_run,
                scan_thumbs=bool(flags.get("identity_expand_scan_thumbs", True)),
                reset_collection=bool(flags.get("identity_expand_reset_collection", False)),
                slugs=id_slugs,
            )
            report["agents"].append(
                {
                    "agent": "identity_expand",
                    "field_writes": int(r.get("total_singles") or 0),
                    "counts": r.get("counts"),
                    "distinction_count": r.get("distinction_count"),
                    "cast_without_seeds": len(r.get("cast_without_seeds") or []),
                    "enrolled_slugs": (r.get("enroll") or {}).get("enrolled_slugs"),
                }
            )
            report["identity_expand"] = {
                "counts": r.get("counts"),
                "total_singles": r.get("total_singles"),
                "distinction_count": r.get("distinction_count"),
                "cast_without_seeds": r.get("cast_without_seeds"),
                "index_path": r.get("index_path"),
                "architecture": r.get("architecture"),
            }
        except Exception as exc:
            logger.exception("identity_expand failed")
            report["agents"].append(
                {"agent": "identity_expand", "error": str(exc), "field_writes": 0}
            )

    report["publish"] = {"local": [], "s3": None, "skipped_reason": None}

    if dry_run:
        report["publish"]["skipped_reason"] = "dry_run"
    elif not flags.get("autopublish", True) or force_no_publish:
        report["publish"]["skipped_reason"] = "kill_switch_or_no_publish"
        # still write local for inspection
        report["publish"]["local"] = write_local_catalog(catalog)
    else:
        report["publish"]["local"] = write_local_catalog(catalog)
        if flags.get("publish_s3", True):
            try:
                report["publish"]["s3"] = publish_s3(catalog)
            except Exception as exc:
                logger.exception("S3 publish failed")
                report["publish"]["s3_error"] = str(exc)

    # Snapshot counts
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    report["catalog_snapshot"] = {
        "heroes": len(heroes),
        "reviewed": sum(1 for s in heroes if (s.get("ops") or {}).get("needs_review") is False),
        "seo_published": sum(1 for s in heroes if (s.get("ops") or {}).get("seo_published")),
        "characters": (
            len((catalog.get("assets") or {}).get("characters") or {})
            if isinstance((catalog.get("assets") or {}).get("characters"), dict)
            else len((catalog.get("assets") or {}).get("characters") or [])
        ),
    }
    report["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        sp = status_path()
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        report["status_path"] = str(sp)
    except OSError as exc:
        logger.warning("Could not write status: %s", exc)
        report["status_path_error"] = str(exc)
    return report
