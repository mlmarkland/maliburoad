"""Bootstrap catalog characters from enrichment metadata (PR-CR-3 scaffold)."""

from __future__ import annotations

import argparse
import json
import sys

from app.ops.characters import bootstrap_characters_from_enrichment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bootstrap draft characters from scene metadata.characters (dry-run default)"
    )
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--execute", action="store_true", help="Persist new characters to catalog")
    args = parser.parse_args(argv)
    dry_run = not args.execute
    if dry_run:
        from app.ops.catalog import load_mutable_catalog
        from app.ops.characters import _characters, _slugify

        catalog = load_mutable_catalog()
        existing_ids = {c.get("id") for c in _characters(catalog)}
        names: set[str] = set()
        for scene in (catalog.get("assets") or {}).get("scenes") or []:
            for name in (scene.get("metadata") or {}).get("characters") or []:
                cleaned = (name or "").strip()
                if cleaned:
                    names.add(cleaned)
        would_create = [
            {"id": _slugify(name), "display_name": name}
            for name in sorted(names)
            if _slugify(name) not in existing_ids
        ]
        result = {
            "dry_run": True,
            "would_create": len(would_create),
            "characters": would_create,
            "total_existing": len(existing_ids),
        }
    else:
        result = {**bootstrap_characters_from_enrichment(), "dry_run": False}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())