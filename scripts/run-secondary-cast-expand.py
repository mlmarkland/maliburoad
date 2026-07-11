#!/usr/bin/env python3
"""Film-only secondary cast expand (process of elimination). NO web images.

Known seeds: Paul Garçon, Old Wise (+ main four if present).
Unseeded secondaries: cluster film faces that do not match known cast,
assign by gender + appearance frequency (provisional).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))


def main() -> int:
    from app.agent_curation.identity_poe_film import run_poe_film_expand
    from app.agent_curation.paths import char_ref_preview_dir

    preview = char_ref_preview_dir()
    # belt-and-suspenders purge
    for p in preview.glob("*WebSeed*"):
        p.unlink(missing_ok=True)
        print(f"purged {p.name}", file=sys.stderr)

    report = run_poe_film_expand(
        preview_dir=preview,
        soft_max=10,
        film_samples=260,
        threshold=96.0,
    )
    summary = {
        "counts": report.get("counts"),
        "known_enrolled": report.get("known_enrolled"),
        "poe_assignments": report.get("poe_assignments"),
        "unassigned_clusters": report.get("unassigned_clusters"),
        "purged_web_seeds": report.get("purged_web_seeds"),
        "index_path": report.get("index_path"),
        "note": report.get("note"),
    }
    print(json.dumps(summary, indent=2, default=str))
    counts = report.get("counts") or {}
    # Paul + Old Wise must be solid; others provisional ok if >= 5
    ok_seeded = counts.get("paul-garcon", 0) >= 7 and counts.get("old-wise", 0) >= 7
    if not ok_seeded:
        print(
            f"WARN: seeded secondaries short paul={counts.get('paul-garcon')} old-wise={counts.get('old-wise')}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
