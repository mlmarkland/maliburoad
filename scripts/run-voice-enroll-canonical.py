#!/usr/bin/env python3
"""P3 voice enroll (mock bank) using canonical_spk only from identity collapse.

No SageMaker required: VoiceIdentityClient fake embed from deterministic bytes.
Writes infra/green/LATEST-VOICE-BANK.json (+ optional match smoke).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.voice_identity import (  # noqa: E402
    InMemoryVoiceStore,
    VoiceIdentityClient,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--bindings",
        default=str(ROOT / "infra" / "green" / "LATEST-IDENTITY-BINDINGS.json"),
    )
    ap.add_argument(
        "--out",
        default=str(ROOT / "infra" / "green" / "LATEST-VOICE-BANK.json"),
    )
    ap.add_argument("--threshold", type=float, default=0.5)
    args = ap.parse_args()

    bpath = Path(args.bindings)
    if not bpath.is_file():
        print(json.dumps({"error": "bindings_missing", "path": str(bpath)}))
        return 1
    doc = json.loads(bpath.read_text(encoding="utf-8"))
    collapse = doc.get("collapse") or {}
    canonical = collapse.get("canonical_spk") or {}
    by_char = collapse.get("by_character") or {}
    if not canonical:
        # fallback: first spk per character from bindings
        from collections import defaultdict

        inv: dict[str, list[str]] = defaultdict(list)
        for spk, cid in (doc.get("bindings") or {}).items():
            inv[cid].append(spk)
        canonical = {cid: sorted(spks)[0] for cid, spks in inv.items()}
        by_char = {cid: sorted(spks) for cid, spks in inv.items()}

    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    enrollments: list[dict] = []
    for cid, spk in sorted(canonical.items()):
        # Deterministic "audio" proxy: character + canonical speaker label
        # (real path would slice fan/audio/malibu-feature-asr.m4a at speech windows)
        audio = f"malibu-canonical|{cid}|{spk}".encode("utf-8")
        eid = client.enroll(cid, audio)
        enrollments.append(
            {
                "character_id": cid,
                "canonical_spk": spk,
                "all_spk": by_char.get(cid) or [spk],
                "voice_embedding_id": eid,
                "mode": "mock_sha256_embed",
            }
        )

    # Match smoke: re-embed same bytes → should hit self
    smoke: list[dict] = []
    for row in enrollments:
        cid = row["character_id"]
        spk = row["canonical_spk"]
        audio = f"malibu-canonical|{cid}|{spk}".encode("utf-8")
        hits = client.match(audio, threshold=float(args.threshold))
        top = hits[0] if hits else None
        smoke.append(
            {
                "character_id": cid,
                "hit": bool(top and top.get("character_id") == cid),
                "top": top,
            }
        )

    report = {
        "agent": "voice_enroll_canonical",
        "mode": "mock_bank",
        "policy": "canonical_spk_only_v1",
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "endpoint": None,
        "enroll_count": len(enrollments),
        "enrollments": enrollments,
        "match_smoke": smoke,
        "match_smoke_all_hit": all(s.get("hit") for s in smoke),
        "note": (
            "Mock embeds only. Real enroll: extract audio windows for canonical_spk "
            "from fan/audio/malibu-feature-asr.m4a + SageMaker ECAPA when endpoint live."
        ),
        "bindings_ref": str(bpath.as_posix()),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["match_smoke_all_hit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
