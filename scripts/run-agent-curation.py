#!/usr/bin/env python3
"""CLI: run Malibu Agent Curation Plane (PR-AC-0+)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))


def main() -> int:
    p = argparse.ArgumentParser(description="Malibu agent curation (autopublish by default)")
    p.add_argument("--dry-run", action="store_true", help="Compute only; do not write")
    p.add_argument("--local-only", action="store_true", help="Write local catalogs; skip S3")
    p.add_argument("--kill-switch", action="store_true", help="Freeze publisher (no writes)")
    args = p.parse_args()

    from app.agent_curation.flags import load_flags
    from app.agent_curation.run import run_curation

    if args.local_only:
        # Temporary: disable s3 via flags file mutation in-memory
        import app.agent_curation.run as run_mod
        from app.agent_curation import flags as flags_mod

        orig = flags_mod.load_flags

        def _flags():
            f = orig()
            f["publish_s3"] = False
            return f

        flags_mod.load_flags = _flags  # type: ignore
        report = run_curation(dry_run=args.dry_run, force_no_publish=args.kill_switch)
        flags_mod.load_flags = orig  # type: ignore
    else:
        report = run_curation(dry_run=args.dry_run, force_no_publish=args.kill_switch)

    print(json.dumps(report, indent=2))
    if report.get("publish", {}).get("s3_error"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
