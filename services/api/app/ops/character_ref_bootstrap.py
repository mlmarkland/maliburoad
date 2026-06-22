"""Bootstrap catalog characters from enrichment metadata (PR-CR-3 scaffold)."""

from __future__ import annotations

import argparse
import json
import sys

from app.ops.characters import bootstrap_characters_from_enrichment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bootstrap draft characters from scene metadata.characters (dry-run default)"
    )
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--execute", action="store_true", help="Persist new characters to catalog")
    args = parser.parse_args(argv)
    dry_run = not args.execute
    result = bootstrap_characters_from_enrichment(dry_run=dry_run)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())