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
            virtual_refs=bool(flags.get("virtual_refs", True)),
            max_virtual=int(flags.get("max_virtual_refs") or 3),
        )
        report["agents"].append(r)
        report["field_writes_total"] += int(r.get("field_writes") or 0)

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
