#!/usr/bin/env python3
"""A1: summarize hero scenes for Phase C freeze."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.publisher import load_local_catalog  # noqa: E402


def main() -> int:
    catalog = load_local_catalog()
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    heroes = []
    for s in scenes:
        ops = s.get("ops") or {}
        if not ops.get("hero_scene"):
            continue
        meta = s.get("metadata") or {}
        heroes.append(
            {
                "id": s.get("id"),
                "title": s.get("title"),
                "hero_rank": ops.get("hero_rank"),
                "seo_published": bool(
                    ops.get("seo_published") or meta.get("seo_published")
                ),
                "characters": meta.get("characters") or [],
                "enrichment_source": meta.get("enrichment_source"),
                "decode_blurb": bool((meta.get("decode_blurb") or "").strip()),
            }
        )
    heroes.sort(key=lambda h: (h.get("hero_rank") is None, h.get("hero_rank") or 999))
    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hero_count": len(heroes),
        "seo_published_count": sum(1 for h in heroes if h["seo_published"]),
        "with_characters": sum(1 for h in heroes if h["characters"]),
        "target_seo_published": min(40, max(len(heroes), 1)),
        "heroes": heroes,
    }
    out = ROOT / "infra" / "green" / "LATEST-HERO-INVENTORY.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: report[k] for k in report if k != "heroes"},
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
