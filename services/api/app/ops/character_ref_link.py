"""Link source scenes to a character and write pipeline manifest stub (PR-CR-2)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.character_ref_pipeline import merge_manifest_stub, scenes_for_character_name
from app.ops.characters import _find_character, load_pipeline_manifest, patch_character, save_pipeline_manifest


def link_character_scenes(
    character_id: str,
    scene_ids: list[str] | None = None,
    *,
    auto_discover: bool = False,
    dry_run: bool = True,
) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")

    resolved = list(scene_ids or [])
    if auto_discover:
        discovered = scenes_for_character_name(catalog, character.get("display_name") or "")
        for scene_id in discovered:
            if scene_id not in resolved:
                resolved.append(scene_id)

    if not resolved:
        raise ValueError("No scenes to link — pass --scenes or use --auto-discover")

    if dry_run:
        manifest = merge_manifest_stub(load_pipeline_manifest(character_id), {**character, "source_scenes": resolved})
        return {
            "character_id": character_id,
            "dry_run": True,
            "source_scenes": resolved,
            "manifest_key": manifest.get("character_id") and f"fan/characters/{character_id}/pipeline/manifest.json",
        }

    sheet = patch_character(character_id, {"action": "link_scenes", "source_scenes": resolved})
    character = sheet.get("character") or {}
    manifest = merge_manifest_stub(load_pipeline_manifest(character_id), character)
    manifest_key = save_pipeline_manifest(character, manifest)
    return {
        "character_id": character_id,
        "dry_run": False,
        "source_scenes": character.get("source_scenes") or resolved,
        "manifest_key": manifest_key,
        "sheet_status": character.get("status"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Link hero/reviewed scenes to a character reference sheet")
    parser.add_argument("--character", required=True)
    parser.add_argument("--scenes", default="", help="Comma-separated scene ids")
    parser.add_argument("--auto-discover", action="store_true", help="Find scenes from catalog metadata.characters")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    scenes = [s.strip() for s in args.scenes.split(",") if s.strip()]
    dry_run = not args.execute
    try:
        result = link_character_scenes(
            args.character,
            scenes or None,
            auto_discover=args.auto_discover,
            dry_run=dry_run,
        )
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())