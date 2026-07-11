#!/usr/bin/env python3
"""Export SEO-published scene lander URLs for Google Search Console handoff.

Filters match hub scene-lander build (scripts/lib/hub-scene-landers.mjs):
  ops.seo_published && !ops.needs_review && !is_spoiler && seo_slug

Writes infra/green/GSC-LANDER-URLS.txt (one URL per line) and prints count.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = "https://www.montgomerymarkland.com"
OUT_PATH = ROOT / "infra" / "green" / "GSC-LANDER-URLS.txt"

CATALOG_CANDIDATES = (
    ROOT / "services" / "api" / "data" / "fan-catalog.json",
    ROOT / "hub" / "data" / "fan-catalog.json",
    ROOT / "services" / "data" / "fan-catalog.json",
)


def load_catalog() -> tuple[dict, Path]:
    for path in CATALOG_CANDIDATES:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")), path
    raise FileNotFoundError(
        "No fan-catalog.json found. Tried:\n  "
        + "\n  ".join(str(p) for p in CATALOG_CANDIDATES)
    )


def slugify(title: str | None, asset_id: str | None) -> str:
    """Match scripts/backfill-hero-seo-slugs.mjs slugify."""
    base = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:48]
    return base or (asset_id or "scene")


def resolve_seo_slug(scene: dict) -> str | None:
    ops = scene.get("ops") or {}
    meta = scene.get("metadata") or {}
    for candidate in (
        ops.get("seo_slug"),
        meta.get("seo_slug"),
        scene.get("seo_slug"),
        scene.get("slug"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    derived = slugify(scene.get("title"), scene.get("id"))
    return derived or None


def is_seo_lander(scene: dict) -> bool:
    ops = scene.get("ops") or {}
    if not ops.get("seo_published"):
        return False
    if ops.get("needs_review"):
        return False
    if scene.get("is_spoiler"):
        return False
    return bool(resolve_seo_slug(scene))


def lander_urls(catalog: dict) -> list[str]:
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    urls: list[str] = []
    seen: set[str] = set()
    for scene in scenes:
        if not is_seo_lander(scene):
            continue
        slug = resolve_seo_slug(scene)
        if not slug or slug in seen:
            continue
        seen.add(slug)
        urls.append(f"{CANONICAL}/scene/{slug}.html")
    return urls


def main() -> int:
    catalog, catalog_path = load_catalog()
    urls = lander_urls(catalog)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")
    print(f"catalog: {catalog_path}")
    print(f"wrote:   {OUT_PATH}")
    print(f"count:   {len(urls)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
