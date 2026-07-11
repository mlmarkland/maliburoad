"""Shared character name utilities for ops plane."""

from __future__ import annotations

import re
import unicodedata


def slugify_character_name(name: str) -> str:
    """ASCII slug: NFKD fold accents (Garçon → garcon) then non-alnum → hyphen."""
    raw = (name or "").strip().lower()
    folded = unicodedata.normalize("NFKD", raw)
    ascii_only = "".join(ch for ch in folded if not unicodedata.combining(ch))
    base = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")[:48]
    return base or "character"