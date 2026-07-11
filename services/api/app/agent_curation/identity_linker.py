"""IdentityLinker: bind anonymous Transcribe spk labels to cast character_id.

Uses co-temporal face events during speech windows. When a segment has a
unique face character (after slugify), bind spk → character_id. Ambiguous
multi-face windows are skipped (no bind).
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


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
