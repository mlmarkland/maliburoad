#!/usr/bin/env python3
"""CLI: face↔spk IdentityLinker (P3.2).

Loads a Transcribe-style transcript JSON (or a simple segments list), optional
face-event timeline, and prints spk → character_id bindings.

Examples:
  python scripts/run-identity-linker.py --transcript path/to/job.json --dry-run
  python scripts/run-identity-linker.py --fixture --dry-run
  python scripts/run-identity-linker.py \\
    --transcript infra/green/LATEST-TRANSCRIPT.json \\
    --faces path/to/face-events.json --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.asr_transcribe import parse_speaker_segments  # noqa: E402
from app.agent_curation.identity_linker import link_speakers_to_characters  # noqa: E402
from app.ops.character_utils import slugify_character_name  # noqa: E402

# Raymond co-temporal fixture (matches unit test)
_FIXTURE_SPEECH = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
_FIXTURE_FACES = [{"t": 5.0, "characters": ["Raymond Forrester"]}]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _speech_from_transcript(payload: Any) -> list[dict[str, Any]]:
    """Accept Transcribe job JSON, {segments: [...]}, or bare list."""
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    if "segments" in payload and isinstance(payload["segments"], list):
        segs = payload["segments"]
        # already {speaker,start,end}?
        if segs and isinstance(segs[0], dict) and "speaker" in segs[0]:
            return segs
    # Transcribe native
    if "results" in payload:
        return parse_speaker_segments(payload)
    # Pointer / status wrapper with embedded segments
    if "speaker_segments" in payload:
        return list(payload["speaker_segments"] or [])
    return parse_speaker_segments(payload)


def _faces_from_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if isinstance(payload.get("face_events"), list):
            return payload["face_events"]
        if isinstance(payload.get("events"), list):
            return payload["events"]
    return []


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--transcript",
        type=str,
        default="",
        help="Path to Transcribe JSON or segments list",
    )
    p.add_argument(
        "--faces",
        type=str,
        default="",
        help="Path to face events JSON [{t, characters}]",
    )
    p.add_argument(
        "--fixture",
        action="store_true",
        help="Use built-in Raymond co-temporal fixture (no files)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print bindings only (default behavior; kept for CLI clarity)",
    )
    p.add_argument(
        "--out",
        type=str,
        default="",
        help="Optional path to write bindings JSON",
    )
    args = p.parse_args()

    if args.fixture:
        speech = list(_FIXTURE_SPEECH)
        faces = list(_FIXTURE_FACES)
        source = "fixture"
    elif args.transcript:
        tpath = Path(args.transcript)
        if not tpath.is_file():
            print(json.dumps({"error": "transcript_not_found", "path": str(tpath)}))
            return 1
        speech = _speech_from_transcript(_load_json(tpath))
        faces = []
        if args.faces:
            fpath = Path(args.faces)
            if not fpath.is_file():
                print(json.dumps({"error": "faces_not_found", "path": str(fpath)}))
                return 1
            faces = _faces_from_payload(_load_json(fpath))
        source = str(tpath)
    else:
        print(
            json.dumps(
                {
                    "error": "need_transcript_or_fixture",
                    "hint": "pass --transcript PATH or --fixture",
                }
            )
        )
        return 1

    bindings = link_speakers_to_characters(speech, faces, slugify_character_name)
    report = {
        "source": source,
        "speech_segments": len(speech),
        "face_events": len(faces),
        "bindings": bindings,
        "dry_run": True if args.dry_run or not args.out else False,
    }
    text = json.dumps(report, indent=2) + "\n"
    print(text, end="")
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
