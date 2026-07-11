"""IdentityLinker: bind anonymous Transcribe spk labels to cast character_id.

Uses co-temporal face events during speech windows. When a segment has a
unique face character (after slugify), bind spk → character_id. Ambiguous
multi-face windows are skipped (no bind).

Also: catalog face timelines + voice_by_scene maps for Makato AVN P3 dogfood.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


def parse_tc_seconds(tc: str) -> float:
    """Parse HH:MM:SS or HH:MM:SS.ms to seconds."""
    parts = (tc or "00:00:00").strip().split(":")
    if len(parts) < 2:
        try:
            return float(parts[0] or 0)
        except ValueError:
            return 0.0
    try:
        h, m = int(parts[0]), int(parts[1])
        s = float(parts[2]) if len(parts) > 2 else 0.0
        return h * 3600 + m * 60 + s
    except (ValueError, TypeError):
        return 0.0


def face_events_from_catalog_scenes(
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build [{t, scene_id, characters}] from face_match evidence only.

    t = start_tc + duration_sec/2 (mid-scene). Continuity-only names are excluded
    so the linker does not re-bind from already-flooded tags.
    """
    events: list[dict[str, Any]] = []
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        sid = sc.get("id")
        md = sc.get("metadata") or {}
        if not isinstance(md, dict):
            md = {}
        evidence = md.get("character_evidence") or {}
        if not isinstance(evidence, dict):
            evidence = {}
        faces: list[str] = []
        for name, srcs in evidence.items():
            if not name:
                continue
            src_list = srcs if isinstance(srcs, list) else [srcs]
            if "face_match" in src_list:
                faces.append(str(name).strip())
        # Fallback: if no evidence map but ops face count and characters with only face?
        if not faces:
            continue
        start = parse_tc_seconds(str(sc.get("start_tc") or "00:00:00"))
        try:
            dur = float(sc.get("duration_sec") or 0)
        except (TypeError, ValueError):
            dur = 0.0
        if dur <= 0:
            end_tc = sc.get("end_tc")
            if end_tc:
                dur = max(0.0, parse_tc_seconds(str(end_tc)) - start)
            if dur <= 0:
                dur = 8.0  # nominal mid offset
        t = start + (dur / 2.0)
        # de-dupe preserve order
        seen: set[str] = set()
        uniq: list[str] = []
        for n in faces:
            k = n.lower()
            if k not in seen:
                seen.add(k)
                uniq.append(n)
        events.append({"t": t, "scene_id": sid, "characters": uniq})
    return events


def voice_by_scene_from_bindings(
    scenes: list[dict[str, Any]],
    speech_segments: list[dict[str, Any]],
    bindings: dict[str, str],
    slug_to_display: dict[str, str],
) -> dict[str, list[str]]:
    """Map scene_id → display names for bound speakers overlapping scene time span.

    Overlap rule: segment [s0,s1] overlaps scene [t0,t1) if s0 < t1 and s1 > t0.
    """
    by: dict[str, set[str]] = {}
    for sc in scenes:
        if not isinstance(sc, dict) or not sc.get("id"):
            continue
        sid = str(sc["id"])
        t0 = parse_tc_seconds(str(sc.get("start_tc") or "00:00:00"))
        try:
            dur = float(sc.get("duration_sec") or 0)
        except (TypeError, ValueError):
            dur = 0.0
        if dur <= 0 and sc.get("end_tc"):
            dur = max(0.0, parse_tc_seconds(str(sc.get("end_tc"))) - t0)
        if dur <= 0:
            dur = 1.0
        t1 = t0 + dur
        names: set[str] = set()
        for seg in speech_segments:
            if not isinstance(seg, dict):
                continue
            spk = seg.get("speaker")
            if not spk or spk not in bindings:
                continue
            try:
                s0 = float(seg.get("start") or 0)
                s1 = float(seg.get("end") or 0)
            except (TypeError, ValueError):
                continue
            if s0 >= t1 or s1 <= t0:
                continue
            slug = bindings[spk]
            display = slug_to_display.get(slug) or slug
            if display:
                names.add(display)
        if names:
            by[sid] = names
    return {
        sid: sorted(names, key=lambda n: n.lower())
        for sid, names in sorted(by.items())
    }


def link_speakers_to_characters(
    speech_segments: list[dict[str, Any]],
    face_events: list[dict[str, Any]],
    slugify_fn: Callable[[str], str] | None = None,
) -> dict[str, str]:
    """Return spk_label → character_id when unique face is co-temporal.

    speech_segments: [{speaker, start, end}, ...]
    face_events: [{t, characters: [display names]}, ...]
    slugify_fn: defaults to app.ops.character_utils.slugify_character_name

    Binding rules:
    - For each speech segment, collect face events with t in [start, end].
    - Slugify display names; if exactly one unique character_id, bind speaker.
    - First successful unique bind wins per speaker; later conflicting unique
      binds leave the first binding (session map stability).
    - Multi-character windows do not bind (and do not overwrite).
    """
    if slugify_fn is None:
        from app.ops.character_utils import slugify_character_name

        slugify_fn = slugify_character_name

    bindings: dict[str, str] = {}

    for seg in speech_segments:
        if not isinstance(seg, dict):
            continue
        speaker = seg.get("speaker")
        if not speaker:
            continue
        try:
            start = float(seg.get("start") or 0)
            end = float(seg.get("end") or 0)
        except (TypeError, ValueError):
            continue

        slugs: set[str] = set()
        for ev in face_events:
            if not isinstance(ev, dict):
                continue
            try:
                t = float(ev.get("t"))
            except (TypeError, ValueError):
                continue
            if t < start or t > end:
                continue
            for name in ev.get("characters") or []:
                if not name:
                    continue
                slug = slugify_fn(str(name))
                if slug:
                    slugs.add(slug)

        if len(slugs) != 1:
            continue
        character_id = next(iter(slugs))
        if speaker not in bindings:
            bindings[speaker] = character_id
        # else: keep first bind; conflict ignored for v1 session stability

    return bindings
