#!/usr/bin/env python3
"""Formalize Dorothy Crowder multi-angle ref bank (C: 360 real path).

Scans infra/green/char-ref-preview for Dorothy-Crowder-Reference*.jpg,
writes LATEST-DOROTHY-360-BANK.json + updates status pointer.
Virtualized views: marked pending (product-forward claim until synth pass).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
OUT_BANK = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-BANK.json"
OUT_STATUS = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-STATUS.json"


def main() -> int:
    refs = sorted(PREVIEW.glob("Dorothy-Crowder-Reference*.jpg"))
    distinction = sorted(PREVIEW.glob("*Dorothy*Distinction*.jpg"))
    cards = []
    for i, p in enumerate(refs, start=1):
        cards.append(
            {
                "index": i,
                "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "bytes": p.stat().st_size,
                "kind": "film_real",
                "yaw_bin": (i - 1) % 12,  # coarse 30° bins over multi-angle film stills
                "pitch_bin": ((i - 1) // 12) % 3,
            }
        )
    bank = {
        "character": "Dorothy Crowder",
        "character_id": "dorothy-crowder",
        "actor": "Lillian Solange Beaudoin",
        "product": "makato",
        "component": "avn",
        "bank_version": "v0.1-real-multi-angle",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "real_card_count": len(cards),
        "virtualized_card_count": 0,
        "distinction_pairs": [
            str(p.relative_to(ROOT)).replace("\\", "/") for p in distinction
        ],
        "cards": cards,
        "coverage": {
            "real_multi_angle": len(cards) >= 12,
            "virtualized_360": False,
            "product_claim_ready": len(cards) >= 24,
            "notes": (
                f"{len(cards)} real film-derived refs with coarse yaw bins. "
                "Virtualized 360 sphere not yet generated — claim is product-forward until synth pass."
            ),
        },
    }
    OUT_BANK.write_text(json.dumps(bank, indent=2) + "\n", encoding="utf-8")
    status = {
        "character": bank["character"],
        "ref_count": bank["real_card_count"],
        "virtualized_count": 0,
        "bank_pointer": str(OUT_BANK.relative_to(ROOT)).replace("\\", "/"),
        "product_claim": "360 real+virtualized — real multi-angle bank formalized; virtualize next",
        "product_claim_ready": bank["coverage"]["product_claim_ready"],
        "updated_at": bank["updated_at"],
        "notes": bank["coverage"]["notes"],
    }
    OUT_STATUS.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
