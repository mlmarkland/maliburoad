#!/usr/bin/env python3
"""Permanent CLI for AC-5 character-ref agent (Bing actor images → Tier A/B)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))


def main() -> int:
    p = argparse.ArgumentParser(description="Agentic character-ref plane (permanent infra)")
    p.add_argument(
        "--characters",
        default="Raymond Forrester,Sally Dorsey,Dorothy Crowder,Hugo Von Brandt",
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-tier-b-grok", action="store_true")
    p.add_argument("--no-web", action="store_true", help="Skip Bing actor image seeding")
    p.add_argument("--samples", type=int, default=3)
    args = p.parse_args()
    names = [n.strip() for n in args.characters.split(",") if n.strip()]

    from app.agent_curation.character_ref_agent import run_character_ref_agent

    report = run_character_ref_agent(
        character_names=names,
        dry_run=args.dry_run,
        samples_per_scene=args.samples,
        execute_tier_b=not args.no_tier_b_grok,
        prefer_web_actor_images=not args.no_web,
    )
    out = ROOT / "infra" / "green" / "LATEST-CHARACTER-REF-AGENT.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Wrote {out}", file=sys.stderr)
    summary = report.get("summary") or {}
    ta = summary.get("tier_a_complete") or []
    if args.dry_run:
        return 0
    # Success if all targets have Tier A complete
    if len(ta) >= len(names):
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
