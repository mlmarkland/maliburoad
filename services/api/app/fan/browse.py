"""Act × segment browse assignment for fan scene catalog (PR-11e-browse)."""

from __future__ import annotations

from typing import Any

from app.fan.timecode import format_tc, parse_tc

SEGMENT_LABELS = {1: "Prelude", 2: "Noir", 3: "Climax"}
ERA_LABELS = {1: "1960", 2: "1972", 3: "Present Day"}


def build_placeholder_acts(
    *,
    duration_sec: float,
    acts_mode: str = "placeholder_thirds",
    director_acts: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    if acts_mode == "director_cuts" and director_acts:
        acts = []
        for row in director_acts:
            acts.append({
                "id": int(row["id"]),
                "key": row.get("key") or f"A{row['id']}",
                "era_label": row.get("era_label") or ERA_LABELS[int(row["id"])],
                "start_sec": parse_tc(row["start_tc"]),
                "end_sec": parse_tc(row["end_tc"]),
                "start_tc": row["start_tc"],
                "end_tc": row["end_tc"],
            })
        return acts, "director_cuts"

    span = float(duration_sec)
    third = span / 3.0
    acts = []
    for i in range(3):
        start = i * third
        end = span if i == 2 else (i + 1) * third
        act_id = i + 1
        acts.append({
            "id": act_id,
            "key": f"A{act_id}",
            "era_label": ERA_LABELS[act_id],
            "start_sec": start,
            "end_sec": end,
            "start_tc": format_tc(start),
            "end_tc": format_tc(end),
        })
    return acts, "placeholder_thirds"


def _segment_for_offset(offset_sec: float, act_span: float) -> int:
    if act_span <= 0:
        return 1
    ratio = max(0.0, min(0.999999, offset_sec / act_span))
    if ratio < 1 / 3:
        return 1
    if ratio < 2 / 3:
        return 2
    return 3


def assign_scene_browse(
    scene: dict[str, Any],
    *,
    acts: list[dict[str, Any]],
) -> dict[str, Any]:
    start_sec = parse_tc(scene.get("start_tc") or "00:00:00")
    act_row = acts[-1]
    for candidate in acts:
        if start_sec >= candidate["start_sec"] and start_sec < candidate["end_sec"]:
            act_row = candidate
            break
        if start_sec >= candidate["start_sec"]:
            act_row = candidate

    act_id = int(act_row["id"])
    offset = start_sec - float(act_row["start_sec"])
    act_span = float(act_row["end_sec"]) - float(act_row["start_sec"])
    segment = _segment_for_offset(offset, act_span)
    return {
        "act": act_id,
        "segment": segment,
        "act_segment": f"A{act_id}.{segment}",
        "era_label": act_row.get("era_label") or ERA_LABELS[act_id],
        "segment_label": SEGMENT_LABELS[segment],
    }


def enrich_catalog_browse(catalog: dict[str, Any]) -> dict[str, Any]:
    assets = catalog.setdefault("assets", {})
    film = assets.setdefault("film", {})
    mezzanine = film.get("mezzanine") or {}
    duration = float(mezzanine.get("duration_sec") or 5914.0)
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts, resolved_mode = build_placeholder_acts(
        duration_sec=duration,
        acts_mode=acts_mode,
        director_acts=film.get("acts") if acts_mode == "director_cuts" else None,
    )
    film["acts_mode"] = resolved_mode
    film["acts"] = [
        {
            "id": a["id"],
            "key": a["key"],
            "era_label": a["era_label"],
            "start_tc": a["start_tc"],
            "end_tc": a["end_tc"],
        }
        for a in acts
    ]
    for scene in assets.get("scenes") or []:
        scene["browse"] = assign_scene_browse(scene, acts=acts)
    return catalog


def browse_summary_counts(
    scenes: list[dict[str, Any]],
    *,
    acts: list[dict[str, Any]],
) -> dict[str, int]:
    counts = {f"A{a['id']}.{s}": 0 for a in acts for s in (1, 2, 3)}
    for scene in scenes:
        browse = scene.get("browse") or assign_scene_browse(scene, acts=acts)
        key = browse.get("act_segment")
        if key in counts:
            counts[key] += 1
    return counts