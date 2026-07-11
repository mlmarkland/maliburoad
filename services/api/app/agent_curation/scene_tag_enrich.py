"""Track E / P4 — full-catalog known-cast tag + baseline metadata (no HITL approve).

Policy: agent_curation may write metadata.characters for all scenes.
Preserves ops_manual chips; strips stubs; primary evidence only.

Primary write authority: face_match, voice_match (off-screen speech = present),
bible_mention, continuity_cluster (face∪voice over tight start_tc gaps).
Neighbor is never sole write authority.

Case study 2026-07-11 scene-054:
  Face match only Dorothy Crowder; Sally/Raymond arrived via neighbor contagion
  across act_segment A1.1. Neighbor must NOT write names that lack face/voice/bible
  evidence on the target scene. Continuity + voice restore true co-presence.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

STUB_NAMES = frozenset({"Alex", "Morgan", "The Director", "Extra"})
AGENT_SOURCE = "agent_curation"

# Write-authoritative sources (on-screen, voice, text, or tight continuity subparts)
PRIMARY_SOURCES = frozenset(
    {"face_match", "voice_match", "bible_mention", "continuity_cluster"}
)
# Neighbor is ranking/context only — never sole write authority
NEIGHBOR_SOURCE = "neighbor"
CONTINUITY_SOURCE = "continuity_cluster"
VOICE_SOURCE = "voice_match"


def parse_tc_seconds(tc: str) -> float:
    """Parse HH:MM:SS or HH:MM:SS.ms to seconds. Local — no external imports."""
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


def build_continuity_clusters(
    scenes: list[dict[str, Any]],
    gap_sec: float = 18.0,
) -> list[list[str]]:
    """Cluster consecutive scenes by start_tc gap (multi-subpart same moment).

    Scenes whose start times differ by ≤ gap_sec form one cluster. Far scenes
    (act-wide neighbors) stay separate — no contagion across large gaps.
    """
    gap = float(gap_sec)
    ordered = sorted(
        [s for s in scenes if isinstance(s, dict) and s.get("id")],
        key=lambda s: parse_tc_seconds(s.get("start_tc") or "00:00:00"),
    )
    if not ordered:
        return []
    clusters: list[list[str]] = []
    cur: list[str] = [ordered[0]["id"]]
    prev_t = parse_tc_seconds(ordered[0].get("start_tc") or "00:00:00")
    for s in ordered[1:]:
        t = parse_tc_seconds(s.get("start_tc") or "00:00:00")
        if t - prev_t <= gap:
            cur.append(s["id"])
        else:
            clusters.append(cur)
            cur = [s["id"]]
        prev_t = t
    clusters.append(cur)
    return clusters


def apply_continuity_union(
    face_by_scene: dict[str, list[str]],
    scenes: list[dict[str, Any]],
    gap_sec: float = 18.0,
    max_span_sec: float = 30.0,
    max_hops: int = 4,
) -> dict[str, list[str]]:
    """Per-character flood-fill along consecutive scenes (not full cast mega-union).

    Problem with full-cluster union: if every consecutive gap ≤ gap_sec across a
    whole act, one Sally face-match anywhere infects all subparts (scene-054).

    Correct model for "one scene broken into thumbs":
    - Character C detected on scene S spreads only to neighbors chained by
      consecutive gaps ≤ gap_sec, stopping at max_span_sec OR max_hops from S.
    - Raymond on 053/055 reaches 054 (1 hop / ~8s); distant Sally does not.
    """
    gap = float(gap_sec)
    max_span = float(max_span_sec)
    hops_lim = max(1, int(max_hops))
    ordered = sorted(
        [s for s in scenes if isinstance(s, dict) and s.get("id")],
        key=lambda s: parse_tc_seconds(s.get("start_tc") or "00:00:00"),
    )
    if not ordered:
        return {sid: list(names) for sid, names in face_by_scene.items()}

    ids = [s["id"] for s in ordered]
    times = [parse_tc_seconds(s.get("start_tc") or "00:00:00") for s in ordered]
    idx_of = {sid: i for i, sid in enumerate(ids)}

    out_sets: dict[str, set[str]] = {sid: set(face_by_scene.get(sid) or []) for sid in ids}
    for sid, names in face_by_scene.items():
        out_sets.setdefault(sid, set()).update(names)

    for sid, names in list(face_by_scene.items()):
        if sid not in idx_of:
            continue
        origin = idx_of[sid]
        t0 = times[origin]
        for name in names:
            for j in range(origin + 1, min(len(ids), origin + hops_lim + 1)):
                if times[j] - times[j - 1] > gap:
                    break
                if times[j] - t0 > max_span:
                    break
                out_sets.setdefault(ids[j], set()).add(name)
            for j in range(origin - 1, max(-1, origin - hops_lim - 1), -1):
                if times[j + 1] - times[j] > gap:
                    break
                if t0 - times[j] > max_span:
                    break
                out_sets.setdefault(ids[j], set()).add(name)

    return {
        sid: sorted(names, key=lambda n: n.lower())
        for sid, names in out_sets.items()
    }


def strip_stubs(names: list[str]) -> list[str]:
    return [n for n in names if (n or "").strip() and n.strip() not in STUB_NAMES]


def _is_ops_manual(meta: dict[str, Any]) -> bool:
    return (meta.get("enrichment_source") or "") in {"ops_manual", "ops_viewport"}


def collect_evidence(
    suggested: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """name_lower -> {name, sources: set, max_conf, primary: bool}."""
    by: dict[str, dict[str, Any]] = {}
    for row in suggested:
        name = (row.get("name") or "").strip()
        if not name or name in STUB_NAMES:
            continue
        src = str(row.get("source") or "unknown")
        conf = float(row.get("confidence") or 0)
        key = name.lower()
        slot = by.setdefault(
            key,
            {"name": name, "sources": set(), "max_conf": 0.0, "primary": False},
        )
        slot["sources"].add(src)
        slot["max_conf"] = max(slot["max_conf"], conf)
        if src in PRIMARY_SOURCES:
            # bible last_name is 0.75 — still primary; face is ~0.96+
            slot["primary"] = True
    return by


def names_from_evidence(
    evidence: dict[str, dict[str, Any]],
    *,
    max_chars: int = 6,
    allow_neighbor_only_when_empty: bool = False,
    max_neighbor_only: int = 0,
) -> tuple[list[str], list[str], dict[str, list[str]]]:
    """Keep only primary-evidence names (face/voice/bible/continuity).

    Neighbor-only names are dropped unless allow_neighbor_only_when_empty and
    there are zero primary hits (sparse fill, capped).

    Returns (names, source_tags, per_name_sources).
    """
    primary: list[tuple[float, str, set[str]]] = []
    neighbor_only: list[tuple[float, str, set[str]]] = []
    for slot in evidence.values():
        name = slot["name"]
        srcs: set[str] = set(slot["sources"])
        conf = float(slot["max_conf"] or 0)
        if slot["primary"] or (srcs & PRIMARY_SOURCES):
            primary.append((conf, name, srcs))
        elif NEIGHBOR_SOURCE in srcs:
            neighbor_only.append((conf, name, srcs))

    primary.sort(key=lambda t: (-t[0], t[1].lower()))
    chosen = primary[: max(0, int(max_chars))]

    if not chosen and allow_neighbor_only_when_empty and max_neighbor_only > 0:
        neighbor_only.sort(key=lambda t: (-t[0], t[1].lower()))
        chosen = neighbor_only[:max_neighbor_only]

    names = [n for _, n, _ in chosen]
    per_name = {n: sorted(srcs) for _, n, srcs in chosen}
    tags: list[str] = []
    for _, n, srcs in chosen:
        for s in sorted(srcs):
            if s not in tags and s != "retained":
                tags.append(s)
    if not names:
        tags = ["none"]
    return names, tags, per_name


def merge_character_names(
    *,
    existing: list[str],
    suggested: list[dict[str, Any]],
    ops_manual: bool,
    max_chars: int = 6,
    replace_agent: bool = True,
) -> tuple[list[str], list[str], dict[str, list[str]]]:
    """Build final character list from evidence.

    - Non-ops_manual + replace_agent: ignore prior agent tags; primary evidence only.
    - ops_manual: union Principal chips with primary evidence; never drop Principal.
    - Neighbor-only names never land as sole authority.
    """
    evidence = collect_evidence(suggested)
    primary_names, tags, per_name = names_from_evidence(
        evidence,
        max_chars=max_chars,
        allow_neighbor_only_when_empty=False,
        max_neighbor_only=0,
    )

    if ops_manual:
        base = strip_stubs(list(existing))
        by_lower = {n.lower(): n for n in base}
        for n in primary_names:
            by_lower.setdefault(n.lower(), n)
            per_name.setdefault(n, ["retained_ops_manual"])
        for n in base:
            per_name.setdefault(n, ["ops_manual"])
        names = sorted(by_lower.values(), key=lambda s: s.lower())[: max(1, int(max_chars))]
        # tags
        tags = []
        for n in names:
            for s in per_name.get(n, ["ops_manual"]):
                if s not in tags:
                    tags.append(s)
        return names, tags or ["ops_manual"], per_name

    # Agent path: primary evidence only (do not re-absorb prior neighbor contamination)
    if replace_agent:
        return primary_names, tags, per_name

    # Legacy retain path (discouraged): still filter retained through primary+existing
    base = strip_stubs(list(existing))
    by_lower = {n.lower(): n for n in primary_names}
    for n in base:
        # only keep prior if it reappears as primary this run
        if n.lower() in by_lower:
            continue
    names = sorted(by_lower.values(), key=lambda s: s.lower())[: max(1, int(max_chars))]
    return names, tags, per_name


def _suggest_for_scene(
    catalog: dict[str, Any],
    scene: dict[str, Any],
    *,
    use_bible: bool,
    use_neighbor: bool,
) -> list[dict[str, Any]]:
    from app.ops.character_suggest import (
        _STUB_SET,
        _bible_mention_suggestions,
        _load_bible_cast,
        _neighbor_suggestions,
        _scene_characters,
    )

    cast = _load_bible_cast()
    meta = scene.get("metadata") or {}
    out: list[dict[str, Any]] = []
    if use_bible:
        out.extend(_bible_mention_suggestions(scene, cast))
    exclude = {r["name"].lower() for r in out}
    exclude.update(n.lower() for n in _scene_characters(meta) if n not in _STUB_SET)
    if use_neighbor:
        # Still collect neighbor signals for diagnostics / future ranking,
        # but names_from_evidence will not write neighbor-only.
        out.extend(_neighbor_suggestions(catalog, scene, exclude=exclude))
    return [r for r in out if r.get("name") not in STUB_NAMES]


def _slug_to_display() -> dict[str, str]:
    from app.ops.character_suggest import _load_bible_cast
    from app.ops.character_utils import slugify_character_name

    out: dict[str, str] = {}
    for row in _load_bible_cast():
        name = (row.get("display_name") or "").strip()
        if not name or name in STUB_NAMES:
            continue
        out[slugify_character_name(name)] = name
        cid = (row.get("id") or "").strip()
        if cid:
            out[cid] = name
    return out


def _face_match_suggestions(
    scene: dict[str, Any],
    *,
    threshold: float,
    bucket: str | None = None,
) -> list[dict[str, Any]]:
    """Match scene thumb faces against maliburoad-char-identity collection."""
    thumb = (scene.get("thumb_key") or scene.get("thumbnail_key") or "").strip()
    if not thumb:
        return []
    try:
        import os

        from app.agent_curation.identity_expand import COLLECTION_ID, match_faces_in_frame
        from app.agent_curation.rekognition_faces import load_image_jpeg_bytes

        bkt = bucket or os.environ.get(
            "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
        )
        jpeg = load_image_jpeg_bytes(bucket=bkt, key=thumb)
        if not jpeg:
            return []
        slug_map = _slug_to_display()
        hits = match_faces_in_frame(
            jpeg,
            collection_id=COLLECTION_ID,
            threshold=float(threshold),
            known_slugs=set(slug_map.keys()) or None,
        )
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for h in hits:
            slug = (h.get("slug") or "").strip()
            name = slug_map.get(slug)
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            out.append(
                {
                    "name": name,
                    "character_id": slug,
                    "source": "face_match",
                    "confidence": float(h.get("similarity") or 0) / 100.0,
                }
            )
        return out
    except Exception as exc:
        logger.debug("face_match skip scene=%s: %s", scene.get("id"), exc)
        return []


def _fill_metadata_empty(meta: dict[str, Any], scene: dict[str, Any]) -> int:
    """Ensure mood_tags / locations keys exist as lists; return write count."""
    _ = scene
    writes = 0
    if meta.get("mood_tags") is None:
        meta["mood_tags"] = []
        writes += 1
    if meta.get("locations") is None:
        meta["locations"] = []
        writes += 1
    return writes


def _voice_match_suggestions(
    scene_id: str,
    voice_by_scene: dict[str, list[str]] | None,
) -> list[dict[str, Any]]:
    """PRIMARY evidence from enrolled speaker activity (off-screen speech counts)."""
    if not voice_by_scene:
        return []
    names = voice_by_scene.get(scene_id) or []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in names:
        name = (raw or "").strip()
        if not name or name in STUB_NAMES or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append(
            {
                "name": name,
                "source": VOICE_SOURCE,
                "confidence": 0.95,
            }
        )
    return out


def _parse_voice_activity_payload(data: dict[str, Any]) -> dict[str, list[str]]:
    """Normalize voice activity JSON → scene_id -> display names."""
    raw = data.get("by_scene") if isinstance(data.get("by_scene"), dict) else data
    out: dict[str, list[str]] = {}
    for sid, names in (raw or {}).items():
        if not isinstance(sid, str) or not sid:
            continue
        # skip non-scene keys in bare maps (policy, completed_at, …)
        if sid in {"policy", "completed_at", "bindings_ref", "scene_count_with_voice", "by_scene"}:
            continue
        if not isinstance(names, list):
            continue
        cleaned = [
            str(n).strip()
            for n in names
            if str(n).strip() and str(n).strip() not in STUB_NAMES
        ]
        if cleaned:
            seen: set[str] = set()
            uniq: list[str] = []
            for n in cleaned:
                k = n.lower()
                if k not in seen:
                    seen.add(k)
                    uniq.append(n)
            out[sid] = uniq
    return out


def load_voice_activity_for_scenes(path: str | None) -> dict[str, list[str]]:
    """Load scene_id -> display names from a voice activity JSON file or s3:// URI.

    Accepts either:
      {"by_scene": {"s1": ["Raymond Forrester", ...]}}
      {"s1": ["Raymond Forrester", ...]}  # bare map

    Returns {} on missing path / parse errors (never raises for product runs).
    """
    if not path:
        return {}
    try:
        import json
        from pathlib import Path

        raw_path = path.strip()
        data: dict[str, Any] | None = None
        if raw_path.startswith("s3://"):
            # s3://bucket/key
            without = raw_path[5:]
            bucket, _, key = without.partition("/")
            if bucket and key:
                import boto3

                body = (
                    boto3.client("s3")
                    .get_object(Bucket=bucket, Key=key)["Body"]
                    .read()
                )
                data = json.loads(body.decode("utf-8"))
        else:
            p = Path(raw_path)
            if not p.is_file():
                # Lambda package-relative fallback
                from app.agent_curation.paths import package_root

                alt = package_root() / raw_path
                if alt.is_file():
                    p = alt
                else:
                    return {}
            data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return _parse_voice_activity_payload(data)
    except Exception as exc:
        logger.debug("load_voice_activity_for_scenes skip path=%s: %s", path, exc)
        return {}


def face_suggestions_from_evidence(scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Rebuild face_match rows from metadata.character_evidence (no AWS).

    Used for offline re-tag / P4 voice merge without re-calling Rekognition.
    """
    md = scene.get("metadata") or {}
    if not isinstance(md, dict):
        return []
    evidence = md.get("character_evidence") or {}
    if not isinstance(evidence, dict):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for name, srcs in evidence.items():
        name = (name or "").strip()
        if not name or name in STUB_NAMES:
            continue
        src_list = srcs if isinstance(srcs, list) else [srcs]
        if "face_match" not in src_list:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "name": name,
                "source": "face_match",
                "confidence": 0.96,
            }
        )
    return out


def apply_scene_tag_enrich(
    catalog: dict[str, Any],
    *,
    dry_run: bool = False,
    max_chars: int = 6,
    use_face_match: bool = True,
    use_voice_match: bool = True,
    use_bible_mention: bool = True,
    use_neighbor: bool = False,
    use_continuity: bool = True,
    continuity_gap_sec: float = 18.0,
    face_threshold: float = 96.0,
    respect_ops_manual: bool = True,
    fill_metadata: bool = True,
    replace_agent: bool = True,
    scene_ids: list[str] | None = None,
    voice_by_scene: dict[str, list[str]] | None = None,
    seed_faces_from_evidence: bool = False,
) -> dict[str, Any]:
    """Tag catalog scenes with known-cast characters.

    Primary evidence: face_match, voice_match (off-screen speech = present),
    bible_mention, and continuity_cluster (face∪voice primary cast over tight
    start_tc gaps). Neighbor signals are diagnostics only and never sole write
    authority (default use_neighbor=False).

    voice_by_scene maps scene_id -> display names active via voice in that scene.
    When use_voice_match is True and voice_by_scene is provided, those names are
    written with source voice_match (same write authority as face_match).

    replace_agent=True clears prior agent_curation character lists so neighbor
    contamination from earlier runs does not persist.
    """
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    want = set(scene_ids) if scene_ids else None
    field_writes = 0
    scenes_tagged = 0
    scenes_empty = 0
    neighbor_dropped = 0
    continuity_added = 0
    voice_names_added = 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Scope: only scenes we will tag (and their catalog peers for continuity TCs)
    target_scenes = [
        s
        for s in scenes
        if isinstance(s, dict)
        and s.get("id")
        and (want is None or s.get("id") in want)
    ]
    # Continuity needs start_tc peers even outside scene_ids filter when possible;
    # use full catalog scene list for clustering so multi-subpart groups stay intact.
    cluster_scenes = [s for s in scenes if isinstance(s, dict) and s.get("id")]

    # Pass 1: collect face/voice/bible primary names per scene
    per_scene_suggested: dict[str, list[dict[str, Any]]] = {}
    primary_by_scene: dict[str, list[str]] = {}
    primary_src_keys = {"face_match", "voice_match", "bible_mention"}

    for scene in target_scenes:
        sid = scene["id"]
        suggested: list[dict[str, Any]] = []
        if use_bible_mention:
            suggested.extend(
                _suggest_for_scene(catalog, scene, use_bible=True, use_neighbor=False)
            )
        if use_face_match:
            if seed_faces_from_evidence:
                suggested.extend(face_suggestions_from_evidence(scene))
            else:
                suggested.extend(
                    _face_match_suggestions(scene, threshold=face_threshold)
                )
        if use_voice_match and voice_by_scene:
            voice_rows = _voice_match_suggestions(sid, voice_by_scene)
            if voice_rows:
                before = {r["name"].lower() for r in suggested}
                for row in voice_rows:
                    if row["name"].lower() not in before:
                        suggested.append(row)
                        voice_names_added += 1
                        before.add(row["name"].lower())
        if use_neighbor:
            # Collect only — filtered out unless also primary
            before = {r["name"].lower() for r in suggested}
            neigh = _suggest_for_scene(
                catalog, scene, use_bible=False, use_neighbor=True
            )
            for row in neigh:
                if row["name"].lower() not in before:
                    suggested.append(row)

        per_scene_suggested[sid] = suggested
        ev = collect_evidence(suggested)
        # face ∪ voice ∪ bible feed continuity union (off-screen speech spreads)
        primary_by_scene[sid] = [
            slot["name"]
            for slot in ev.values()
            if slot["primary"] and (slot["sources"] & primary_src_keys)
        ]

    # Pass 1b: continuity union — share primary face/voice/bible within tight clusters
    if use_continuity and primary_by_scene:
        # Include non-target peers that have empty primary so cluster math uses their TCs;
        # only primary names from collected scenes participate in the union set.
        union_input = dict(primary_by_scene)
        for s in cluster_scenes:
            sid = s["id"]
            if sid not in union_input:
                union_input[sid] = []
        unioned = apply_continuity_union(
            union_input, cluster_scenes, gap_sec=float(continuity_gap_sec)
        )
        for sid in per_scene_suggested:
            primary_set = {n.lower() for n in primary_by_scene.get(sid) or []}
            for name in unioned.get(sid) or []:
                if not name or name.lower() in primary_set:
                    continue
                per_scene_suggested[sid].append(
                    {
                        "name": name,
                        "source": CONTINUITY_SOURCE,
                        "confidence": 0.88,
                    }
                )
                primary_set.add(name.lower())
                continuity_added += 1

    # Pass 2: write primary (+ voice + continuity) evidence only
    for scene in target_scenes:
        sid = scene["id"]
        meta = scene.setdefault("metadata", {})
        ops_manual = respect_ops_manual and _is_ops_manual(meta)
        suggested = per_scene_suggested.get(sid) or []

        existing = list(meta.get("characters") or [])
        if isinstance(existing, str):
            existing = [p.strip() for p in existing.split(",") if p.strip()]

        # Count neighbor-only that would have been written under old rules
        ev = collect_evidence(suggested)
        for slot in ev.values():
            if not slot["primary"] and NEIGHBOR_SOURCE in slot["sources"]:
                neighbor_dropped += 1

        new_names, sources, per_name = merge_character_names(
            existing=existing,
            suggested=suggested,
            ops_manual=ops_manual,
            max_chars=max_chars,
            replace_agent=replace_agent and not ops_manual,
        )

        changed = False
        if new_names != existing:
            meta["characters"] = new_names
            changed = True
        meta["character_sources"] = sources
        meta["character_evidence"] = per_name
        meta["agent_tagged_at"] = now
        if not ops_manual:
            if meta.get("enrichment_source") not in {"ops_manual", "ops_viewport"}:
                meta["enrichment_source"] = AGENT_SOURCE
            meta["enrichment_pass"] = max(int(meta.get("enrichment_pass") or 0), 3)
            changed = True

        if fill_metadata:
            field_writes += _fill_metadata_empty(meta, scene)

        if new_names:
            scenes_tagged += 1
        else:
            scenes_empty += 1
        if changed:
            field_writes += 1

    total = len(target_scenes)
    return {
        "agent": "scene_tag_enrich",
        "field_writes": field_writes,
        "scenes_total": total,
        "scenes_tagged": scenes_tagged,
        "scenes_empty": scenes_empty,
        "neighbor_only_dropped": neighbor_dropped,
        "continuity_names_added": continuity_added,
        "voice_names_added": voice_names_added,
        "use_continuity": use_continuity,
        "use_neighbor": use_neighbor,
        "use_voice_match": use_voice_match and bool(voice_by_scene),
        "seed_faces_from_evidence": bool(seed_faces_from_evidence),
        "dry_run": dry_run,
        "replace_agent": replace_agent,
        "coverage": round(scenes_tagged / max(1, total), 4),
        "policy": (
            "primary_evidence_face_voice_continuity_v7"
            if (use_voice_match and voice_by_scene)
            else "primary_evidence_face_voice_continuity_v4"
        ),
    }
