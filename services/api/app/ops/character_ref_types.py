"""Character reference pipeline — shared types and view helpers."""

from __future__ import annotations

from typing import Any

LENS_CLASSES = frozenset({"wide", "medium", "long"})
TOP_CANDIDATES_PER_SLOT = 3
SYNTHETIC_TIERS = frozenset({"B", "C", "D"})


def find_view(character: dict[str, Any], slot_id: str, lens_class: str | None = None) -> dict[str, Any] | None:
    for view in character.get("views") or []:
        if view.get("slot_id") != slot_id:
            continue
        if lens_class and view.get("lens_class") != lens_class:
            continue
        if not lens_class and view.get("lens_class"):
            continue
        return view
    return None


def upsert_view(views: list[dict[str, Any]], view: dict[str, Any]) -> None:
    slot_id = view.get("slot_id")
    lens = view.get("lens_class")
    for index, existing in enumerate(views):
        if existing.get("slot_id") == slot_id and existing.get("lens_class") == lens:
            views[index] = view
            return
    views.append(view)