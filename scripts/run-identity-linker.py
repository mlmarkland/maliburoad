#!/usr/bin/env python3
"""CLI: face↔spk IdentityLinker (Makato AVN P3 / Malibu dogfood).

Loads Transcribe JSON (or pointer), builds face timeline from catalog
face_match evidence, binds spk→character_id, emits voice_by_scene map.

Examples:
  python scripts/run-identity-linker.py --fixture
  python scripts/run-identity-linker.py \\
    --transcript path/to/malibu-film-JOB.json \\
    --catalog hub/data/fan-catalog.json \\
    --out-bindings infra/green/LATEST-IDENTITY-BINDINGS.json \\
    --out-voice-by-scene infra/green/LATEST-VOICE-BY-SCENE.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.asr_transcribe import parse_speaker_segments  # noqa: E402
from app.agent_curation.identity_linker import (  # noqa: E402
    face_events_from_catalog_scenes,
    link_speakers_to_characters,
    voice_by_scene_from_bindings,
)
from app.ops.character_utils import slugify_character_name  # noqa: E402

_FIXTURE_SPEECH = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
_FIXTURE_FACES = [{"t": 5.0, "characters": ["Raymond Forrester"]}]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _speech_from_transcript(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    if "segments" in payload and isinstance(payload["segments"], list):
        segs = payload["segments"]
        if segs and isinstance(segs[0], dict) and "speaker" in segs[0]:
            return segs
    if "results" in payload:
        return parse_speaker_segments(payload)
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


def _slug_to_display_from_bible() -> dict[str, str]:
    try:
        from app.ops.character_suggest import _load_bible_cast

        out: dict[str, str] = {}
        for row in _load_bible_cast():
            name = (row.get("display_name") or "").strip()
            if not name:
                continue
            slug = slugify_character_name(name)
            out[slug] = name
            cid = (row.get("id") or "").strip()
            if cid:
                out[cid] = name
        return out
    except Exception:
        return {}


def _resolve_transcript_path(path: Path) -> Path:
    """If path is LATEST-TRANSCRIPT pointer, prefer local cache next to it."""
    import os

    data = _load_json(path)
    if isinstance(data, dict) and "results" in data:
        return path
    if isinstance(data, dict) and data.get("output_key") and "results" not in data:
        job = data.get("job_name") or ""
        candidates = [
            Path(os.environ.get("TEMP", "/tmp")) / "malibu-tx.json",
            ROOT / "infra" / "green" / f"{job}.json",
            ROOT / "infra" / "green" / "transcripts" / f"{job}.json",
        ]
        for c in candidates:
            if c.is_file():
                try:
                    peek = _load_json(c)
                    if isinstance(peek, dict) and "results" in peek:
                        return c
                except (OSError, json.JSONDecodeError):
                    continue
        raise SystemExit(
            json.dumps(
                {
                    "error": "transcript_pointer_needs_full_json",
                    "hint": "pass --transcript path/to/full Transcribe job JSON "
                    f"(S3 key {data.get('output_key')})",
                    "pointer": str(path),
                }
            )
        )
    return path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--transcript", type=str, default="", help="Transcribe JSON or pointer")
    p.add_argument("--faces", type=str, default="", help="Optional face events JSON")
    p.add_argument(
        "--catalog",
        type=str,
        default=str(ROOT / "hub" / "data" / "fan-catalog.json"),
        help="Fan catalog for face_match timeline",
    )
    p.add_argument("--fixture", action="store_true")
    p.add_argument(
        "--out-bindings",
        type=str,
        default=str(ROOT / "infra" / "green" / "LATEST-IDENTITY-BINDINGS.json"),
    )
    p.add_argument(
        "--out-voice-by-scene",
        type=str,
        default=str(ROOT / "infra" / "green" / "LATEST-VOICE-BY-SCENE.json"),
    )
    p.add_argument(
        "--out-face-events",
        type=str,
        default=str(ROOT / "infra" / "green" / "LATEST-FACE-EVENTS.json"),
    )
    p.add_argument(
        "--out",
        type=str,
        default="",
        help="Legacy single report path (optional)",
    )
    args = p.parse_args()

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if args.fixture:
        speech = list(_FIXTURE_SPEECH)
        faces = list(_FIXTURE_FACES)
        scenes: list[dict[str, Any]] = []
        source = "fixture"
    elif args.transcript:
        tpath = _resolve_transcript_path(Path(args.transcript))
        if not tpath.is_file():
            print(json.dumps({"error": "transcript_not_found", "path": str(tpath)}))
            return 1
        speech = _speech_from_transcript(_load_json(tpath))
        source = str(tpath)
        faces = []
        scenes = []
        if args.faces:
            fpath = Path(args.faces)
            if not fpath.is_file():
                print(json.dumps({"error": "faces_not_found", "path": str(fpath)}))
                return 1
            faces = _faces_from_payload(_load_json(fpath))
        elif args.catalog:
            cpath = Path(args.catalog)
            if not cpath.is_file():
                print(json.dumps({"error": "catalog_not_found", "path": str(cpath)}))
                return 1
            catalog = _load_json(cpath)
            scenes = (catalog.get("assets") or {}).get("scenes") or []
            faces = face_events_from_catalog_scenes(scenes)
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
    slug_map = _slug_to_display_from_bible()
    # Also map from face event display names
    for ev in faces:
        for name in ev.get("characters") or []:
            slug_map[slugify_character_name(name)] = name

    voice_by: dict[str, list[str]] = {}
    if scenes:
        voice_by = voice_by_scene_from_bindings(scenes, speech, bindings, slug_map)

    speakers = sorted({s.get("speaker") for s in speech if isinstance(s, dict) and s.get("speaker")})
    report = {
        "agent": "identity_linker",
        "policy": "avn_p3_face_spk_co_temporal_v1",
        "source_transcript": source,
        "speech_segments": len(speech),
        "face_events": len(faces),
        "speakers_total": len(speakers),
        "speakers_bound": len(bindings),
        "bind_rate": round(len(bindings) / len(speakers), 4) if speakers else 0.0,
        "bindings": bindings,
        "voice_by_scene_count": len(voice_by),
        "completed_at": now,
        "suite": {
            "product": "makato",
            "component": "avn",
            "tenant": "malibu_road",
            "galaxy_emit": "deferred_stub",
            "eps_fields": ["bind_rate", "speakers_bound", "voice_by_scene_count"],
        },
    }

    # Write outputs
    out_b = Path(args.out_bindings)
    out_b.parent.mkdir(parents=True, exist_ok=True)
    out_b.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if voice_by or scenes:
        out_v = Path(args.out_voice_by_scene)
        voice_doc = {
            "policy": "avn_p3_voice_by_scene_v1",
            "by_scene": voice_by,
            "scene_count_with_voice": len(voice_by),
            "bindings_ref": str(out_b.as_posix()),
            "completed_at": now,
        }
        out_v.write_text(json.dumps(voice_doc, indent=2) + "\n", encoding="utf-8")
        report["out_voice_by_scene"] = str(out_v)

    if faces and not args.fixture:
        out_f = Path(args.out_face_events)
        face_doc = {
            "policy": "avn_p3_face_events_from_catalog_v1",
            "event_count": len(faces),
            "events_sample": faces[:20],
            "note": "full timeline not stored (use catalog face_match re-derive)",
            "completed_at": now,
        }
        out_f.write_text(json.dumps(face_doc, indent=2) + "\n", encoding="utf-8")
        report["out_face_events"] = str(out_f)

    report["out_bindings"] = str(out_b)
    text = json.dumps(report, indent=2) + "\n"
    print(text, end="")
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
