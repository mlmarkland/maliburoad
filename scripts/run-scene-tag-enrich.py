#!/usr/bin/env python3
"""CLI: scene_tag_enrich — primary evidence only (face/bible), phased batches.

Neighbor contagion fix (2026-07-11 scene-054): neighbor-only names are never written.
Use --batch-size / --batch-index for reliable long runs; replace_agent clears prior
agent tags so contaminated catalogs heal.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.publisher import (  # noqa: E402
    load_local_catalog,
    publish_s3,
    write_local_catalog,
)
from app.agent_curation.scene_tag_enrich import (  # noqa: E402
    apply_scene_tag_enrich,
    load_voice_activity_for_scenes,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="write catalog + optional S3")
    ap.add_argument("--publish-s3", action="store_true")
    ap.add_argument("--no-face", action="store_true")
    ap.add_argument(
        "--no-replace-agent",
        action="store_true",
        help="keep prior agent tags (default: replace to clear neighbor contamination)",
    )
    ap.add_argument(
        "--voice-by-scene",
        type=str,
        default="",
        help="JSON path: {by_scene:{scene_id:[names]}} for voice_match (P4)",
    )
    ap.add_argument(
        "--seed-faces-from-evidence",
        action="store_true",
        help="Use catalog character_evidence face_match instead of live Rekognition",
    )
    ap.add_argument("--no-voice", action="store_true", help="Disable voice_match even if file given")
    ap.add_argument("--batch-size", type=int, default=0, help="0 = all scenes")
    ap.add_argument("--batch-index", type=int, default=0, help="0-based batch")
    ap.add_argument("--scene-ids", type=str, default="", help="comma scene ids")
    ap.add_argument("--report", type=str, default="")
    args = ap.parse_args()

    catalog = load_local_catalog()
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    scene_ids = None
    if args.scene_ids.strip():
        scene_ids = [s.strip() for s in args.scene_ids.split(",") if s.strip()]
    elif args.batch_size and args.batch_size > 0:
        ids = [s.get("id") for s in scenes if isinstance(s, dict) and s.get("id")]
        start = args.batch_index * args.batch_size
        scene_ids = ids[start : start + args.batch_size]
        if not scene_ids:
            print(json.dumps({"error": "empty_batch", "batch_index": args.batch_index}))
            return 1

    voice_by = None
    if args.voice_by_scene.strip() and not args.no_voice:
        voice_by = load_voice_activity_for_scenes(args.voice_by_scene.strip()) or None

    report = apply_scene_tag_enrich(
        catalog,
        dry_run=not args.live,
        use_face_match=not args.no_face,
        use_voice_match=bool(voice_by) and not args.no_voice,
        replace_agent=not args.no_replace_agent,
        scene_ids=scene_ids,
        voice_by_scene=voice_by,
        seed_faces_from_evidence=bool(args.seed_faces_from_evidence),
    )
    report["batch_size"] = args.batch_size
    report["batch_index"] = args.batch_index
    report["scene_ids_filter"] = scene_ids
    print(json.dumps(report, indent=2, default=str))

    if args.live:
        write_local_catalog(catalog)
        if args.publish_s3:
            pub = publish_s3(catalog)
            print(json.dumps({"publish_s3": pub}, indent=2, default=str))
        rep_path = Path(
            args.report
            or (ROOT / "infra" / "green" / "LATEST-SCENE-TAG-ENRICH.json")
        )
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
