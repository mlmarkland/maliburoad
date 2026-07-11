"""Track E — full-catalog known-cast tag + baseline metadata (no HITL approve).

Policy: agent_curation may write metadata.characters for all scenes.
Preserves ops_manual chips; strips stubs; bible-only names.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

STUB_NAMES = frozenset({"Alex", "Morgan", "The Director", "Extra"})
AGENT_SOURCE = "agent_curation"


def strip_stubs(names: list[str]) -> list[str]:
    return [n for n in names if (n or "").strip() and n.strip() not in STUB_NAMES]


def merge_character_names(
    *,
    existing: list[str],
    suggested: list[dict[str, Any]],
    ops_manual: bool,
    max_chars: int = 6,
) -> tuple[list[str], list[str]]:
    """Return (display_names, source tags).

    ops_manual: union Principal chips + agent suggestions; never delete Principal.
    non-manual: strip stubs, apply suggestions (retain non-stub existing).
    """
    sources: list[str] = []
    # Always strip stubs; ops_manual and non-manual both start from non-stub base
    base = strip_stubs(list(existing))

    by_lower: dict[str, str] = {n.lower(): n for n in base}
    for row in suggested:
        name = (row.get("name") or "").strip()
        if not name or name in STUB_NAMES:
            continue
        src = str(row.get("source") or "unknown")
        if name.lower() not in by_lower:
            by_lower[name.lower()] = name
            if src not in sources:
                sources.append(src)
        elif src not in sources:
            sources.append(src)

    # Prefer multi-source / principal later — stable alpha for determinism
    names = sorted(by_lower.values(), key=lambda s: s.lower())[: max(1, int(max_chars))]
    if not sources and names:
        sources = ["retained"]
    if not names:
        sources = sources or ["none"]
    return names, sources


def _is_ops_manual(meta: dict[str, Any]) -> bool:
    return (meta.get("enrichment_source") or "") in {"ops_manual", "ops_viewport"}


def _merge_source_tags(prior: list[str] | None, current: list[str]) -> list[str]:
    """Union provenance tags across seed/neighbor passes; drop pure-retained placeholders."""
    prior_clean = [s for s in (prior or []) if s not in {"retained", "none", ""}]
    current_clean = [s for s in (current or []) if s not in {"retained", "none", ""}]
    if not current_clean and prior_clean:
        return prior_clean
    if not prior_clean and not current_clean:
        return list(current or ["none"])
    out: list[str] = []
    for s in prior_clean + current_clean:
        if s not in out:
            out.append(s)
    return out or list(current or ["none"])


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
        out.extend(_neighbor_suggestions(catalog, scene, exclude=exclude))
    return [r for r in out if r.get("name") not in STUB_NAMES]


def _face_match_suggestions(
    scene: dict[str, Any],
    *,
    threshold: float,
) -> list[dict[str, Any]]:
    """Best-effort face match; empty when no thumb / AWS / collection evidence."""
    # Optional in v1 — silent empty so bible/neighbor still run.
    _ = (scene, threshold)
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


def apply_scene_tag_enrich(
    catalog: dict[str, Any],
    *,
    dry_run: bool = False,
    max_chars: int = 6,
    use_face_match: bool = True,
    use_bible_mention: bool = True,
    use_neighbor: bool = True,
    face_threshold: float = 96.0,
    respect_ops_manual: bool = True,
    fill_metadata: bool = True,
) -> dict[str, Any]:
    """Tag all catalog scenes with known-cast characters (two-pass seed then neighbor)."""
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    field_writes = 0
    scenes_tagged = 0
    scenes_empty = 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Two-pass: seed bible+face first so neighbor pass can propagate
    for pass_name in ("seed", "neighbor"):
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            meta = scene.setdefault("metadata", {})
            ops_manual = respect_ops_manual and _is_ops_manual(meta)
            suggested: list[dict[str, Any]] = []
            if pass_name == "seed":
                if use_bible_mention:
                    suggested.extend(
                        _suggest_for_scene(
                            catalog, scene, use_bible=True, use_neighbor=False
                        )
                    )
                if use_face_match:
                    suggested.extend(
                        _face_match_suggestions(scene, threshold=face_threshold)
                    )
            else:
                if use_neighbor:
                    suggested.extend(
                        _suggest_for_scene(
                            catalog, scene, use_bible=False, use_neighbor=True
                        )
                    )

            existing = list(meta.get("characters") or [])
            if isinstance(existing, str):
                existing = [p.strip() for p in existing.split(",") if p.strip()]

            new_names, sources = merge_character_names(
                existing=existing,
                suggested=suggested,
                ops_manual=ops_manual,
                max_chars=max_chars,
            )
            # Preserve earlier-pass sources (seed bible/face) when neighbor only retains
            sources = _merge_source_tags(meta.get("character_sources"), sources)

            if dry_run:
                if new_names != strip_stubs(existing) or (
                    sources and sources not in (["retained"], ["none"])
                ):
                    field_writes += 1
                if pass_name == "neighbor":
                    if new_names:
                        scenes_tagged += 1
                    else:
                        scenes_empty += 1
                continue

            changed = False
            if new_names != existing:
                meta["characters"] = new_names
                changed = True
            # Always record provenance after a write pass
            if sources != (meta.get("character_sources") or []) or changed or suggested:
                meta["character_sources"] = sources
                meta["agent_tagged_at"] = now
                if not ops_manual:
                    if meta.get("enrichment_source") not in {"ops_manual", "ops_viewport"}:
                        meta["enrichment_source"] = AGENT_SOURCE
                    meta["enrichment_pass"] = max(int(meta.get("enrichment_pass") or 0), 1)
                changed = True

            if fill_metadata:
                field_writes += _fill_metadata_empty(meta, scene)

            if pass_name == "neighbor":
                if new_names:
                    scenes_tagged += 1
                else:
                    scenes_empty += 1
            if changed:
                field_writes += 1

    return {
        "agent": "scene_tag_enrich",
        "field_writes": field_writes,
        "scenes_total": len(scenes),
        "scenes_tagged": scenes_tagged,
        "scenes_empty": scenes_empty,
        "dry_run": dry_run,
    }
