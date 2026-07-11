#!/usr/bin/env python3
"""CLI: Amazon Transcribe batch diarization for Malibu Road feature audio (P2).

Starts / polls a full-film (or act) transcription job with speaker labels.
Writes status JSON to stdout; optional pointer under infra/green/.

Audio must already exist at --audio-key (default fan/audio/malibu-feature.wav).
Transcribe expects audio formats (wav/mp3/flac/ogg/amr/webm), not video containers.
Extract separately, e.g.:

  ffmpeg -i MalibuRoad_MotionPicture.mp4 -vn -acodec pcm_s16le -ar 16000 -ac 1 \\
    malibu-feature.wav
  aws s3 cp malibu-feature.wav s3://BUCKET/fan/audio/malibu-feature.wav

Examples:
  python scripts/run-asr-diarize-film.py --start
  python scripts/run-asr-diarize-film.py --poll --job-name malibu-film-abc123
  python scripts/run-asr-diarize-film.py --start --poll --audio-key fan/audio/malibu-feature.wav
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.asr_transcribe import (  # noqa: E402
    BUCKET_DEFAULT,
    DEFAULT_AUDIO_KEY,
    get_transcription_job,
    parse_speaker_segments,
    start_film_transcription,
)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--start",
        action="store_true",
        help="StartTranscriptionJob with speaker diarization",
    )
    p.add_argument(
        "--poll",
        action="store_true",
        help="Poll until COMPLETED or FAILED",
    )
    p.add_argument(
        "--bucket",
        type=str,
        default=BUCKET_DEFAULT,
        help=f"S3 source/output bucket (default {BUCKET_DEFAULT})",
    )
    p.add_argument(
        "--audio-key",
        type=str,
        default=DEFAULT_AUDIO_KEY,
        help=f"S3 key of extracted audio (default {DEFAULT_AUDIO_KEY})",
    )
    p.add_argument(
        "--job-name",
        type=str,
        default="",
        help="Existing job name (required for --poll without --start)",
    )
    p.add_argument(
        "--out-prefix",
        type=str,
        default="fan/transcripts/",
        help="S3 key prefix for transcript JSON",
    )
    p.add_argument(
        "--language",
        type=str,
        default="en-US",
        help="Transcribe language code",
    )
    p.add_argument(
        "--max-speakers",
        type=int,
        default=12,
        help="MaxSpeakerLabels for diarization",
    )
    p.add_argument(
        "--poll-interval",
        type=float,
        default=30.0,
        help="Seconds between GetTranscriptionJob calls",
    )
    p.add_argument(
        "--max-wait",
        type=float,
        default=0.0,
        help="Max seconds to poll (0 = unlimited)",
    )
    p.add_argument(
        "--pointer",
        type=str,
        default="",
        help="Optional path to write job pointer JSON "
        "(default infra/green/LATEST-TRANSCRIPT.json when --start)",
    )
    args = p.parse_args()

    if not args.start and not args.poll:
        p.error("specify --start and/or --poll")

    report: dict = {}
    job_name = (args.job_name or "").strip()

    if args.start:
        started = start_film_transcription(
            bucket=args.bucket,
            audio_key=args.audio_key,
            out_prefix=args.out_prefix,
            language_code=args.language,
            max_speakers=args.max_speakers,
            job_name=job_name or None,
        )
        job_name = started["job_name"]
        report["start"] = started
        print(json.dumps({"start": started}, indent=2), file=sys.stderr)

        pointer_path = Path(
            args.pointer
            or (ROOT / "infra" / "green" / "LATEST-TRANSCRIPT.json")
        )
        pointer = {
            "job_name": job_name,
            "bucket": args.bucket,
            "audio_key": args.audio_key,
            "output_key": started.get("output_key"),
            "media_uri": started.get("media_uri"),
            "language_code": args.language,
            "max_speakers": args.max_speakers,
            "status": "IN_PROGRESS",
        }
        pointer_path.parent.mkdir(parents=True, exist_ok=True)
        pointer_path.write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")
        report["pointer"] = str(pointer_path)

    if args.poll:
        if not job_name:
            p.error("--poll requires --job-name or a prior --start in the same invocation")
        t0 = time.time()
        last: dict = {}
        while True:
            last = get_transcription_job(job_name)
            status = last.get("status") or "UNKNOWN"
            print(
                json.dumps({"poll": last, "elapsed_s": round(time.time() - t0, 1)}),
                file=sys.stderr,
            )
            if status in {"COMPLETED", "FAILED"}:
                break
            if args.max_wait and (time.time() - t0) >= args.max_wait:
                last["timeout"] = True
                report["poll"] = last
                print(json.dumps(report, indent=2, default=str))
                return 2
            time.sleep(max(1.0, args.poll_interval))
        report["poll"] = last

        if last.get("status") == "COMPLETED" and last.get("transcript_uri"):
            # Optional: download not done here (multi-MB). Caller can fetch S3 output_key.
            report["note"] = (
                "Job COMPLETED. Fetch transcript from OutputKey under bucket "
                f"or TranscriptFileUri: {last.get('transcript_uri')}"
            )
            report["parse_hint"] = "parse_speaker_segments(json.load(...))"

        # Refresh pointer if we wrote one or --pointer given
        if args.pointer or args.start:
            pointer_path = Path(
                args.pointer
                or (ROOT / "infra" / "green" / "LATEST-TRANSCRIPT.json")
            )
            try:
                existing = {}
                if pointer_path.exists():
                    existing = json.loads(pointer_path.read_text(encoding="utf-8"))
                existing.update(
                    {
                        "job_name": job_name,
                        "status": last.get("status"),
                        "failure_reason": last.get("failure_reason"),
                        "transcript_uri": last.get("transcript_uri"),
                    }
                )
                pointer_path.parent.mkdir(parents=True, exist_ok=True)
                pointer_path.write_text(
                    json.dumps(existing, indent=2) + "\n", encoding="utf-8"
                )
                report["pointer"] = str(pointer_path)
            except (OSError, json.JSONDecodeError) as exc:
                report["pointer_error"] = str(exc)

        print(json.dumps(report, indent=2, default=str))
        return 0 if last.get("status") == "COMPLETED" else 1

    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
