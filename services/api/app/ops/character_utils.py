"""Shared character name utilities for ops plane."""

from __future__ import annotations

import re


def slugify_character_name(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:48]
    return base or "character"