#!/usr/bin/env python3
"""Extract canonical_spk speech windows from feature m4a and enroll (mock embed OK).

Uses longest speech segment per canonical speaker for a short clip (default 4s max).
Requires Windows/mac/linux ffmpeg on PATH (or --ffmpeg path).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.asr_transcribe import parse_speaker_segments  # noqa: E402
from app.agent_curation.voice_identity import InMemoryVoiceStore, VoiceIdentityClient  # noqa: E402


def _find_ffmpeg(explicit: str) -> str:
    if explicit and Path(explicit).is_file():
        return explicit
    which = shutil.which("ffmpeg")
    if which:
        return which
    candidates = [
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
        Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
        Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
    ]
    # winget Gyan path pattern
    local = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    if local.is_dir():
        for p in local.rglob("ffmpeg.exe"):
            return str(p)
    for c in candidates:
        if c.is_file():
            return str(c)
    raise SystemExit(json.dumps({"error": "ffmpeg_not_found", "hint": "winget install Gyan.FFmpeg"}))


def _longest_segment(speech: list[dict], spk: str) -> tuple[float, float] | None:
    best = None
    best_dur = 0.0
    for seg in speech:
        if seg.get("speaker") != spk:
            continue
        try:
            s0 = float(seg.get("start") or 0)
            s1 = float(seg.get("end") or 0)
        except (TypeError, ValueError):
            continue
        dur = s1 - s0
        if dur > best_dur:
            best_dur = dur
            best = (s0, s1)
    return best


def _extract_clip(ffmpeg: str, src: Path, t0: float, t1: float, out: Path, max_sec: float) -> None:
    dur = min(max_sec, max(0.5, t1 - t0))
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{t0:.3f}",
        "-i",
        str(src),
        "-t",
        f"{dur:.3f}",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:] if r.stderr else "ffmpeg failed")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--audio",
        default=str(ROOT / "infra/green/voice-clips/malibu-feature-asr.m4a"),
    )
    ap.add_argument(
        "--transcript",
        default="",
        help="Full Transcribe JSON (default: TEMP malibu-tx or bindings-only mock)",
    )
    ap.add_argument(
        "--bindings",
        default=str(ROOT / "infra/green/LATEST-IDENTITY-BINDINGS.json"),
    )
    ap.add_argument(
        "--out-bank",
        default=str(ROOT / "infra/green/LATEST-VOICE-BANK.json"),
    )
    ap.add_argument("--clips-dir", default=str(ROOT / "infra/green/voice-clips/canonical"))
    ap.add_argument("--ffmpeg", default="")
    ap.add_argument("--max-clip-sec", type=float, default=4.0)
    args = ap.parse_args()

    ffmpeg = _find_ffmpeg(args.ffmpeg)
    audio = Path(args.audio)
    if not audio.is_file():
        print(json.dumps({"error": "audio_missing", "path": str(audio)}))
        return 1

    bdoc = json.loads(Path(args.bindings).read_text(encoding="utf-8"))
    collapse = bdoc.get("collapse") or {}
    canonical = collapse.get("canonical_spk") or {}
    if not canonical:
        print(json.dumps({"error": "no_canonical_spk", "hint": "run majority bind first"}))
        return 1

    # Load transcript speech
    tpath = Path(args.transcript) if args.transcript else None
    if not tpath or not tpath.is_file():
        import os

        cand = Path(os.environ.get("TEMP", "/tmp")) / "malibu-tx.json"
        tpath = cand if cand.is_file() else None
    if not tpath or not tpath.is_file():
        print(json.dumps({"error": "transcript_missing"}))
        return 1
    speech = parse_speaker_segments(json.loads(tpath.read_text(encoding="utf-8")))

    clips_dir = Path(args.clips_dir)
    clips_dir.mkdir(parents=True, exist_ok=True)
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)
    enrollments = []

    for cid, spk in sorted(canonical.items()):
        win = _longest_segment(speech, spk)
        if not win:
            enrollments.append({"character_id": cid, "error": "no_speech_for_spk", "spk": spk})
            continue
        t0, t1 = win
        clip = clips_dir / f"{cid}__{spk}.wav"
        try:
            _extract_clip(ffmpeg, audio, t0, t1, clip, args.max_clip_sec)
            audio_bytes = clip.read_bytes()
            eid = client.enroll(cid, audio_bytes)
            hits = client.match(audio_bytes, threshold=0.5)
            enrollments.append(
                {
                    "character_id": cid,
                    "canonical_spk": spk,
                    "window": {"start": t0, "end": t1, "clip_sec": min(args.max_clip_sec, t1 - t0)},
                    "clip_path": str(clip.as_posix()),
                    "clip_bytes": len(audio_bytes),
                    "voice_embedding_id": eid,
                    "mode": "real_audio_mock_embed",
                    "match_self": bool(hits and hits[0].get("character_id") == cid),
                    "top_match": hits[0] if hits else None,
                }
            )
        except Exception as exc:
            enrollments.append(
                {"character_id": cid, "canonical_spk": spk, "error": str(exc)[:300]}
            )

    ok = all(e.get("match_self") for e in enrollments if "error" not in e) and any(
        e.get("match_self") for e in enrollments
    )
    report = {
        "agent": "voice_enroll_canonical_real_audio",
        "mode": "real_audio_mock_embed",
        "policy": "canonical_spk_longest_window_v1",
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ffmpeg": ffmpeg,
        "audio_source": str(audio.as_posix()),
        "enroll_count": sum(1 for e in enrollments if e.get("voice_embedding_id")),
        "enrollments": enrollments,
        "match_smoke_all_hit": ok,
        "note": "WAV clips from Transcribe-aligned windows; embed still mock sha256 until SageMaker.",
    }
    out = Path(args.out_bank)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
