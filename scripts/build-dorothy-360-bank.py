#!/usr/bin/env python3
"""Formalize Dorothy Crowder multi-angle FILM ref bank.

Scans infra/green/char-ref-preview for Dorothy-Crowder-Reference*.jpg.
Honest claims only: these are real film crops. Geometric warps under
virtual/ (if present) are film_augment — NOT novel-view virtualization.
virtualized_360 stays false until a true synth pass exists.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
VIRTUAL = PREVIEW / "virtual"
OUT_BANK = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-BANK.json"
OUT_STATUS = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-STATUS.json"

YAW_BINS = 12
PITCH_BINS = 3
_VIRTUAL_RE = re.compile(
    r"Dorothy-Crowder-Virtual-Y(\d+)-P(\d+)\.jpg$", re.IGNORECASE
)


def main() -> int:
    refs = sorted(PREVIEW.glob("Dorothy-Crowder-Reference*.jpg"))
    distinction = sorted(PREVIEW.glob("*Dorothy*Distinction*.jpg"))
    cards: list[dict] = []
    for i, p in enumerate(refs, start=1):
        cards.append(
            {
                "index": i,
                "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "bytes": p.stat().st_size,
                "kind": "film_real",
                "yaw_bin": (i - 1) % YAW_BINS,
                "pitch_bin": ((i - 1) // YAW_BINS) % PITCH_BINS,
            }
        )

    # Optional geometric augments (warped film) — not novel-view virtualization
    augment_cards: list[dict] = []
    if VIRTUAL.is_dir():
        for p in sorted(VIRTUAL.glob("Dorothy-Crowder-Virtual-*.jpg")):
            m = _VIRTUAL_RE.search(p.name)
            if not m:
                continue
            yaw_b, pitch_b = int(m.group(1)), int(m.group(2))
            augment_cards.append(
                {
                    "index": len(cards) + len(augment_cards) + 1,
                    "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                    "bytes": p.stat().st_size,
                    "kind": "film_augment_geom",
                    "yaw_bin": yaw_b,
                    "pitch_bin": pitch_b,
                    "notes": "Perspective warp of film seed — not novel synthetic pose",
                }
            )

    sphere_slots = YAW_BINS * PITCH_BINS
    real_bins = {(c["yaw_bin"], c["pitch_bin"]) for c in cards}
    # Honest: no true virtualized novel views
    novel_virtualized_count = 0
    virtualized_360 = False

    all_cards = cards + augment_cards
    bank = {
        "character": "Dorothy Crowder",
        "character_id": "dorothy-crowder",
        "actor": "Lillian Solange Beaudoin",
        "product": "makato",
        "component": "avn",
        "bank_version": "v0.3-film-multi-angle-honest",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "real_card_count": len(cards),
        "film_augment_count": len(augment_cards),
        "virtualized_card_count": novel_virtualized_count,
        "sphere_slots": sphere_slots,
        "sphere_bins_covered_real": len(real_bins),
        "distinction_pairs": [
            str(p.relative_to(ROOT)).replace("\\", "/") for p in distinction
        ],
        "cards": all_cards,
        "coverage": {
            "real_multi_angle": len(cards) >= 12,
            "virtualized_360": virtualized_360,
            "product_claim_ready": len(cards) >= 12,
            "method": None,
            "notes": (
                f"{len(cards)} real film-derived multi-angle refs. "
                f"{len(augment_cards)} geometric film warps on disk (not claimed as novel virtualization). "
                "True novel-view synth not shipped."
            ),
        },
    }
    OUT_BANK.write_text(json.dumps(bank, indent=2) + "\n", encoding="utf-8")
    status = {
        "character": bank["character"],
        "ref_count": bank["real_card_count"],
        "virtualized_count": 0,
        "film_augment_count": bank["film_augment_count"],
        "sphere_bins_covered": bank["sphere_bins_covered_real"],
        "sphere_slots": sphere_slots,
        "bank_pointer": str(OUT_BANK.relative_to(ROOT)).replace("\\", "/"),
        "product_claim": "multi-angle film bank — real crops only; novel virtualization not claimed",
        "product_claim_ready": bank["coverage"]["product_claim_ready"],
        "virtualized_360": False,
        "updated_at": bank["updated_at"],
        "notes": bank["coverage"]["notes"],
    }
    OUT_STATUS.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
