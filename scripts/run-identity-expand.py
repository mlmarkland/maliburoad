#!/usr/bin/env python3
"""CLI: full-cast identity expand (face-crop singles + distinction pairs).

Uses cast-bible SSOT. Expands any character with ≥1 seed in
infra/green/char-ref-preview. Full-film + scene thumbs @ ≥96%.

Examples:
  python scripts/run-identity-expand.py
  python scripts/run-identity-expand.py --slugs raymond-forrester,hugo-von-brandt
  python scripts/run-identity-expand.py --no-film --soft-max 12
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))


def main() -> int:
    p = argparse.ArgumentParser(description="Malibu identity expand (pipeline E)")
    p.add_argument("--soft-max", type=int, default=24)
    p.add_argument("--threshold", type=float, default=96.0)
    p.add_argument("--film-samples", type=int, default=280)
    p.add_argument("--no-film", action="store_true")
    p.add_argument("--no-thumbs", action="store_true")
    p.add_argument("--reset-collection", action="store_true")
    p.add_argument(
        "--slugs",
        type=str,
        default="",
        help="Comma slugs; default = all cast with local seeds",
    )
    p.add_argument(
        "--preview-dir",
        type=str,
        default="",
        help="Override char-ref-preview path",
    )
    args = p.parse_args()

    from app.agent_curation.identity_expand import load_cast_slugs, run_identity_expand
    from app.agent_curation.paths import char_ref_preview_dir

    slugs = [s.strip() for s in args.slugs.split(",") if s.strip()] or None
    preview = Path(args.preview_dir) if args.preview_dir else char_ref_preview_dir()

    cast = load_cast_slugs()
    print(
        f"cast_bible characters={len(cast)} preview={preview}",
        file=sys.stderr,
    )

    report = run_identity_expand(
        preview_dir=preview,
        soft_max=args.soft_max,
        threshold=args.threshold,
        film_samples=args.film_samples,
        scan_film=not args.no_film,
        scan_thumbs=not args.no_thumbs,
        reset_collection=args.reset_collection,
        slugs=slugs,
    )
    # compact stdout
    summary = {
        "counts": report.get("counts"),
        "total_singles": report.get("total_singles"),
        "distinction_count": report.get("distinction_count"),
        "enrolled_slugs": (report.get("enroll") or {}).get("enrolled_slugs"),
        "cast_without_seeds": [
            c.get("display_name") for c in (report.get("cast_without_seeds") or [])
        ],
        "index_path": report.get("index_path"),
    }
    print(json.dumps(summary, indent=2))
    counts = report.get("counts") or {}
    if not counts:
        print("WARN: no singles written (need Principal seeds on disk)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
