#!/usr/bin/env python3
"""CLI: full-catalog scene_tag_enrich (dry-run default)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.publisher import load_local_catalog, publish_s3, write_local_catalog
from app.agent_curation.scene_tag_enrich import apply_scene_tag_enrich


def main() -> int:
    ap = argparse.ArgumentParser(description="Malibu scene_tag_enrich (dry-run default)")
    ap.add_argument("--live", action="store_true", help="write catalog + optional S3")
    ap.add_argument("--publish-s3", action="store_true")
    ap.add_argument("--no-face", action="store_true", help="skip Rekognition face match")
    args = ap.parse_args()

    catalog = load_local_catalog()
    report = apply_scene_tag_enrich(
        catalog,
        dry_run=not args.live,
        use_face_match=not args.no_face,
    )
    print(json.dumps(report, indent=2, default=str))
    if args.live:
        write_local_catalog(catalog)
        if args.publish_s3:
            print(json.dumps(publish_s3(catalog), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
