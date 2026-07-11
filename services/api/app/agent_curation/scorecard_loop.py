"""PR-AC-4 — scorecard-driven re-enrich: boost low lander heroes for re-caption."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def apply_scorecard_loop(
    catalog: dict[str, Any],
    *,
    events: list[dict[str, Any]] | None = None,
    force_recaption_ids: list[str] | None = None,
) -> dict[str, Any]:
    """
    Mark underperforming SEO heroes for re-caption (ops.agent_recaption=true).
    Uses scorecard by_scene if events provided; otherwise flags zero-traffic SEO heroes sample.
    """
    from app.scorecard import compute_scorecard

    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = [s for s in scenes if (s.get("ops") or {}).get("hero_scene")]
    by_scene: dict[str, dict[str, int]] = {}
    if events:
        card = compute_scorecard(events)
        by_scene = card.get("by_scene") or {}

    flagged = 0
    force = set(force_recaption_ids or [])
    for scene in heroes:
        sid = scene.get("id")
        ops = scene.setdefault("ops", {})
        if not ops.get("seo_published"):
            continue
        stats = by_scene.get(sid or "", {})
        lander = int(stats.get("lander") or 0)
        complete = int(stats.get("complete") or 0)
        # No traffic yet OR forced — re-enrich
        if sid in force or (lander == 0 and complete == 0):
            if not ops.get("agent_recaption"):
                ops["agent_recaption"] = True
                flagged += 1
        elif lander > 0 and complete == 0:
            ops["agent_recaption"] = True
            flagged += 1

    be = catalog.setdefault("browse_enrichment", {})
    be["agent_curation_ac4_flagged"] = flagged
    return {
        "agent": "scorecard_loop",
        "field_writes": flagged,
        "stats": {"flagged_for_recaption": flagged, "events": len(events or [])},
    }
