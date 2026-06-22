"""Character reference factory pipeline — mining heuristics, manifest, Tier B synthetics (PR-CR-2)."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any

PIPELINE_MANIFEST_VERSION = 1
LENS_CLASSES = frozenset({"wide", "medium", "long"})
TOP_CANDIDATES_PER_SLOT = 3
SYNTHETIC_TIERS = frozenset({"B", "C", "D"})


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


def pipeline_manifest_key(character_id: str) -> str:
    return f"fan/characters/{character_id}/pipeline/manifest.json"


def candidate_source_key(character_id: str, slot_id: str, scene_id: str, timecode: str) -> str:
    safe_tc = (timecode or "000000").replace(":", "")
    safe_scene = (scene_id or "scene").replace("/", "-")
    return f"fan/characters/{character_id}/pipeline/candidates/{slot_id}_{safe_scene}_{safe_tc}.jpg"


def synthetic_source_key(character_id: str, slot_id: str, lens_class: str | None = None) -> str:
    if lens_class:
        return f"fan/characters/{character_id}/synthetic/{slot_id}_{lens_class}.jpg"
    return f"fan/characters/{character_id}/synthetic/{slot_id}.jpg"


def build_pipeline_manifest_stub(character: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "version": PIPELINE_MANIFEST_VERSION,
        "character_id": character.get("id"),
        "source_scenes": list(character.get("source_scenes") or []),
        "mining": {"candidates_by_slot": {}},
        "synthetics": {},
        "updated_at": now,
    }


def merge_manifest_stub(existing: dict[str, Any] | None, character: dict[str, Any]) -> dict[str, Any]:
    stub = build_pipeline_manifest_stub(character)
    if not existing:
        return stub
    merged = {**existing, **stub}
    merged["mining"] = existing.get("mining") or stub["mining"]
    merged["synthetics"] = existing.get("synthetics") or stub["synthetics"]
    if not merged["mining"].get("candidates_by_slot"):
        merged["mining"]["candidates_by_slot"] = {}
    return merged


def tier_slot_defs(taxonomy: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    return [slot for slot in taxonomy.get("slots") or [] if slot.get("tier") == tier]


def _load_taxonomy() -> dict[str, Any]:
    from app.ops.characters import load_character_taxonomy

    return load_character_taxonomy()


def anchors_complete(character: dict[str, Any], taxonomy: dict[str, Any] | None = None) -> bool:
    taxonomy = taxonomy or _load_taxonomy()
    required = taxonomy.get("prove_required_slots") or []
    return _anchors_approved_count(character, required) >= len(required)


def normalize_azimuth(deg: float) -> float:
    """Map azimuth to [-180, 180]."""
    while deg > 180:
        deg -= 360
    while deg < -180:
        deg += 360
    return deg


def angular_distance(a_deg: float, b_deg: float) -> float:
    delta = abs(normalize_azimuth(a_deg) - normalize_azimuth(b_deg))
    return min(delta, 360 - delta)


def estimate_azimuth_deg(face_center_x: float) -> float:
    """Map horizontal face position [0,1] to approximate yaw [-90, 90]."""
    clamped = max(0.0, min(1.0, face_center_x))
    return (clamped - 0.5) * 180.0


def infer_lens_class(face_area_ratio: float) -> str:
    """Heuristic lens class from face area / frame area ratio."""
    if face_area_ratio >= 0.12:
        return "long"
    if face_area_ratio >= 0.05:
        return "medium"
    return "wide"


def detect_face_bbox_fallback(frame_w: int, frame_h: int) -> dict[str, float]:
    """Center-weighted fallback bbox when OpenCV is unavailable."""
    w = 0.22
    h = 0.30
    return {
        "x": 0.5 - w / 2,
        "y": 0.38 - h / 2,
        "w": w,
        "h": h,
        "frame_w": float(frame_w),
        "frame_h": float(frame_h),
        "method": "center_fallback",
    }


def face_metrics_from_bbox(bbox: dict[str, float]) -> dict[str, float]:
    cx = bbox["x"] + bbox["w"] / 2
    cy = bbox["y"] + bbox["h"] / 2
    area = bbox["w"] * bbox["h"]
    return {
        "center_x": cx,
        "center_y": cy,
        "area_ratio": area,
        "azimuth_deg": estimate_azimuth_deg(cx),
    }


def score_slot_match(
    slot: dict[str, Any],
    *,
    azimuth_deg: float,
    elevation_deg: float = 0.0,
    face_area_ratio: float,
    framing: str | None = None,
) -> float:
    """Higher score = better candidate for taxonomy slot."""
    target_az = float(slot.get("azimuth_deg") or 0)
    target_el = float(slot.get("elevation_deg") or 0)
    az_dist = angular_distance(azimuth_deg, target_az)
    el_dist = abs(elevation_deg - target_el)
    az_score = max(0.0, 1.0 - az_dist / 90.0)
    el_score = max(0.0, 1.0 - el_dist / 30.0)

    framing_score = 1.0
    slot_framing = slot.get("framing")
    if framing and slot_framing:
        if framing == slot_framing:
            framing_score = 1.0
        elif slot_framing == "closeup" and face_area_ratio >= 0.08:
            framing_score = 0.85
        elif slot_framing == "full" and face_area_ratio < 0.08:
            framing_score = 0.85
        else:
            framing_score = 0.55

    return round(az_score * 0.65 + el_score * 0.15 + framing_score * 0.20, 4)


def bucket_frame_to_slots(
    frame: dict[str, Any],
    taxonomy: dict[str, Any],
    *,
    tier: str = "A",
    top_n: int = TOP_CANDIDATES_PER_SLOT,
) -> dict[str, list[dict[str, Any]]]:
    """Rank a mined frame against taxonomy slots for a tier."""
    bbox = frame.get("face_bbox") or detect_face_bbox_fallback(
        int(frame.get("frame_w") or 1920), int(frame.get("frame_h") or 1080)
    )
    metrics = face_metrics_from_bbox(bbox)
    lens_hint = infer_lens_class(metrics["area_ratio"])
    slots = tier_slot_defs(taxonomy, tier)

    scored: list[tuple[dict[str, Any], float]] = []
    for slot in slots:
        if slot.get("allowed_lens_classes"):
            continue
        score = score_slot_match(
            slot,
            azimuth_deg=metrics["azimuth_deg"],
            face_area_ratio=metrics["area_ratio"],
            framing=frame.get("framing"),
        )
        scored.append((slot, score))

    scored.sort(key=lambda row: row[1], reverse=True)
    result: dict[str, list[dict[str, Any]]] = {}
    for slot, score in scored[: max(top_n, 1)]:
        slot_id = slot["slot_id"]
        candidate = {
            **frame,
            "slot_id": slot_id,
            "score": score,
            "lens_class_hint": lens_hint,
            "estimated_azimuth_deg": metrics["azimuth_deg"],
            "face_bbox": bbox,
        }
        result.setdefault(slot_id, []).append(candidate)
    return result


def merge_slot_candidates(
    existing: dict[str, list[dict[str, Any]]],
    new_frames: list[dict[str, Any]],
    taxonomy: dict[str, Any],
    *,
    tier: str = "A",
    top_n: int = TOP_CANDIDATES_PER_SLOT,
) -> dict[str, list[dict[str, Any]]]:
    pool: dict[str, list[dict[str, Any]]] = {k: list(v) for k, v in (existing or {}).items()}
    for frame in new_frames:
        for slot_id, candidates in bucket_frame_to_slots(frame, taxonomy, tier=tier).items():
            pool.setdefault(slot_id, []).extend(candidates)
    trimmed: dict[str, list[dict[str, Any]]] = {}
    for slot_id, candidates in pool.items():
        deduped: dict[str, dict[str, Any]] = {}
        for cand in candidates:
            key = f"{cand.get('scene_id')}:{cand.get('timecode')}"
            prior = deduped.get(key)
            if not prior or float(cand.get("score") or 0) > float(prior.get("score") or 0):
                deduped[key] = cand
        ordered = sorted(deduped.values(), key=lambda c: float(c.get("score") or 0), reverse=True)
        trimmed[slot_id] = ordered[:top_n]
    return trimmed


def scenes_for_character_name(catalog: dict[str, Any], display_name: str) -> list[str]:
    target = (display_name or "").strip().lower()
    if not target:
        return []
    matches: list[str] = []
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        names = (scene.get("metadata") or {}).get("characters") or []
        for name in names:
            if (name or "").strip().lower() == target:
                matches.append(scene["id"])
                break
    return sorted(matches)


def pick_derivation_anchor(
    slot: dict[str, Any],
    character: dict[str, Any],
    *,
    tier_a_only: bool = True,
) -> str | None:
    """Choose best approved anchor slot_id to derive a synthetic view."""
    target_az = float(slot.get("azimuth_deg") or 0)
    best_id: str | None = None
    best_dist = math.inf
    for view in character.get("views") or []:
        if view.get("status") != "anchor_approved":
            continue
        if tier_a_only and view.get("tier") != "A":
            continue
        az = view.get("azimuth_deg")
        if az is None:
            continue
        dist = angular_distance(float(az), target_az)
        if dist < best_dist:
            best_dist = dist
            best_id = view.get("slot_id")
    return best_id or "front"


def build_synthetic_prompt(slot: dict[str, Any], *, display_name: str | None = None) -> str:
    label = slot.get("label") or slot.get("slot_id") or "requested angle"
    subject = display_name or "the same character"
    return (
        f"Same person as reference — {subject}. Rotate viewpoint to {label}. "
        "Preserve identity, wardrobe, and lighting; photorealistic film still."
    )


def validate_generate_synthetics(character: dict[str, Any], tier: str) -> None:
    if tier not in SYNTHETIC_TIERS:
        raise ValueError(f"Unsupported synthetic tier: {tier}")
    taxonomy = _load_taxonomy()
    if not anchors_complete(character, taxonomy):
        raise ValueError("Tier A anchors must be complete before generating synthetics")
    slots = tier_slot_defs(taxonomy, tier)
    if not slots:
        raise ValueError(f"No taxonomy slots for tier {tier}")


def queue_synthetic_tier(character: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    """Create/update views as synthetic_pending for a tier."""
    validate_generate_synthetics(character, tier)
    taxonomy = _load_taxonomy()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    queued: list[dict[str, Any]] = []
    views = character.setdefault("views", [])

    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = _find_view(character, slot_id, lens) or {
                    "slot_id": slot_id,
                    "tier": tier,
                    "azimuth_deg": slot.get("azimuth_deg"),
                    "elevation_deg": slot.get("elevation_deg"),
                    "framing": slot.get("framing"),
                    "lens_class": lens,
                    "source": "synthetic",
                }
                view.update(
                    {
                        "status": "synthetic_pending",
                        "derived_from_slot_id": pick_derivation_anchor(slot, character),
                        "queued_at": now,
                    }
                )
                _upsert_view(views, view)
                queued.append(view)
        else:
            view = _find_view(character, slot_id) or {
                "slot_id": slot_id,
                "tier": tier,
                "azimuth_deg": slot.get("azimuth_deg"),
                "elevation_deg": slot.get("elevation_deg"),
                "framing": slot.get("framing"),
                "lens_class": None,
                "source": "synthetic",
            }
            view.update(
                {
                    "status": "synthetic_pending",
                    "derived_from_slot_id": pick_derivation_anchor(slot, character),
                    "queued_at": now,
                }
            )
            _upsert_view(views, view)
            queued.append(view)
    return queued


def validate_approve_synthetic_tier(character: dict[str, Any], tier: str) -> None:
    if tier not in SYNTHETIC_TIERS:
        raise ValueError(f"Unsupported synthetic tier: {tier}")
    taxonomy = _load_taxonomy()
    if not anchors_complete(character, taxonomy):
        raise ValueError("Tier A anchors must be complete before approving synthetics")
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = _find_view(character, slot_id, lens)
                if not view or view.get("status") != "synthetic_pending" or not view.get("source_key"):
                    raise ValueError(f"Tier {tier} synthetic incomplete for {slot_id}:{lens}")
        else:
            view = _find_view(character, slot_id)
            if not view or view.get("status") != "synthetic_pending" or not view.get("source_key"):
                raise ValueError(f"Tier {tier} synthetic incomplete for {slot_id}")


def approve_synthetic_tier(character: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    validate_approve_synthetic_tier(character, tier)
    taxonomy = _load_taxonomy()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    approved: list[dict[str, Any]] = []
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        targets = [(slot_id, lens) for lens in allowed] if allowed else [(slot_id, None)]
        for sid, lens in targets:
            view = _find_view(character, sid, lens)
            if not view:
                continue
            view["status"] = "synthetic_approved"
            view["approved_at"] = now
            approved.append(view)
    return approved


def assign_synthetic_view(
    character: dict[str, Any],
    *,
    slot_id: str,
    source_key: str,
    lens_class: str | None = None,
    derived_from_slot_id: str | None = None,
) -> dict[str, Any]:
    if lens_class and lens_class not in LENS_CLASSES:
        raise ValueError(f"Invalid lens_class: {lens_class}")
    taxonomy = _load_taxonomy()
    slot = next((s for s in taxonomy.get("slots") or [] if s.get("slot_id") == slot_id), None)
    if not slot:
        raise ValueError(f"Unknown slot_id: {slot_id}")
    slot_tier = slot.get("tier")
    if slot_tier not in SYNTHETIC_TIERS:
        raise ValueError("assign_synthetic only applies to tier B/C/D slots")

    view = _find_view(character, slot_id, lens_class) or {
        "slot_id": slot_id,
        "tier": slot_tier,
        "azimuth_deg": slot.get("azimuth_deg"),
        "elevation_deg": slot.get("elevation_deg"),
        "framing": slot.get("framing"),
        "lens_class": lens_class,
        "source": "synthetic",
    }
    view.update(
        {
            "source_key": source_key,
            "status": "synthetic_pending",
            "derived_from_slot_id": derived_from_slot_id or pick_derivation_anchor(slot, character),
        }
    )
    views = character.setdefault("views", [])
    _upsert_view(views, view)
    return view


def _upsert_view(views: list[dict[str, Any]], view: dict[str, Any]) -> None:
    slot_id = view.get("slot_id")
    lens = view.get("lens_class")
    for index, existing in enumerate(views):
        if existing.get("slot_id") == slot_id and existing.get("lens_class") == lens:
            views[index] = view
            return
    views.append(view)


def synthetic_jobs_for_tier(
    character: dict[str, Any],
    tier: str,
    *,
    presign_fn: Any | None = None,
) -> list[dict[str, Any]]:
    """Build dry-run / execution plan for tier synthetics (no live Grok unless executed)."""
    taxonomy = _load_taxonomy()
    jobs: list[dict[str, Any]] = []
    for slot in tier_slot_defs(taxonomy, tier):
        slot_id = slot["slot_id"]
        allowed = slot.get("allowed_lens_classes") or []
        if allowed:
            for lens in allowed:
                view = _find_view(character, slot_id, lens)
                if view and view.get("status") == "synthetic_approved":
                    continue
                anchor_id = pick_derivation_anchor(slot, character)
                anchor = _find_view(character, anchor_id)
                jobs.append(_synthetic_job_row(character, slot, anchor, lens, presign_fn))
        else:
            view = _find_view(character, slot_id)
            if view and view.get("status") == "synthetic_approved":
                continue
            anchor_id = pick_derivation_anchor(slot, character)
            anchor = _find_view(character, anchor_id)
            jobs.append(_synthetic_job_row(character, slot, anchor, None, presign_fn))
    return jobs


def _synthetic_job_row(
    character: dict[str, Any],
    slot: dict[str, Any],
    anchor: dict[str, Any] | None,
    lens_class: str | None,
    presign_fn: Any | None,
) -> dict[str, Any]:
    slot_id = slot["slot_id"]
    anchor_key = (anchor or {}).get("source_key")
    image_url = presign_fn(anchor_key) if presign_fn and anchor_key else None
    return {
        "slot_id": slot_id,
        "lens_class": lens_class,
        "tier": slot.get("tier"),
        "prompt": build_synthetic_prompt(slot, display_name=character.get("display_name")),
        "derived_from_slot_id": (anchor or {}).get("slot_id") or "front",
        "anchor_source_key": anchor_key,
        "anchor_image_url": image_url,
        "output_source_key": synthetic_source_key(character["id"], slot_id, lens_class),
    }


def dumps_manifest(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2) + "\n"