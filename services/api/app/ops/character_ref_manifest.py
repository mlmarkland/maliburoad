"""Character reference pipeline — S3 keys and pipeline manifest I/O."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

PIPELINE_MANIFEST_VERSION = 1


def pipeline_manifest_key(character_id: str) -> str:
    return f"fan/characters/{character_id}/pipeline/manifest.json"


def candidate_source_key(character_id: str, slot_id: str, scene_id: str, timecode: str) -> str:
    safe_tc = (timecode or "000000").replace(":", "")
    safe_scene = (scene_id or "scene").replace("/", "-")
    return f"fan/characters/{character_id}/pipeline/candidates/{slot_id}_{safe_scene}_{safe_tc}.jpg"


def synthetic_source_key(character_id: str, slot_id: str, lens_class: str | None = None) -> str:
    if lens_class:
        return f"fan/characters/{character_id}/synthetic/{slot_id}_{lens_class}.jpg"
    return f"fan/characters/{character_id}/synthetic/{slot_id}.jpg"


def build_pipeline_manifest_stub(character: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "version": PIPELINE_MANIFEST_VERSION,
        "character_id": character.get("id"),
        "source_scenes": list(character.get("source_scenes") or []),
        "mining": {"candidates_by_slot": {}},
        "synthetics": {},
        "updated_at": now,
    }


def merge_manifest_stub(existing: dict[str, Any] | None, character: dict[str, Any]) -> dict[str, Any]:
    stub = build_pipeline_manifest_stub(character)
    if not existing:
        return stub
    merged = {**existing, **stub}
    merged["mining"] = existing.get("mining") or stub["mining"]
    merged["synthetics"] = existing.get("synthetics") or stub["synthetics"]
    if not merged["mining"].get("candidates_by_slot"):
        merged["mining"]["candidates_by_slot"] = {}
    return merged


def dumps_manifest(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2) + "\n"