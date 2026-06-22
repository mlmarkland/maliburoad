"""Character reference pipeline — mining heuristics and slot scoring."""

from __future__ import annotations

import math
from typing import Any

from app.ops.character_ref_types import TOP_CANDIDATES_PER_SLOT, find_view


def tier_slot_defs(taxonomy: dict[str, Any], tier: str) -> list[dict[str, Any]]:
    return [slot for slot in taxonomy.get("slots") or [] if slot.get("tier") == tier]


def _load_taxonomy() -> dict[str, Any]:
    from app.ops.characters import load_character_taxonomy

    return load_character_taxonomy()


def _anchors_approved_count(character: dict[str, Any], required_slots: list[str]) -> int:
    count = 0
    for slot_id in required_slots:
        view = find_view(character, slot_id)
        if view and view.get("status") == "anchor_approved":
            count += 1
    return count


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