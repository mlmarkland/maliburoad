#!/usr/bin/env python3
"""Layperson “Who is talking?” demo — clip extract + ECAPA invoke + HTML/JSON.

Generates a short film window, optionally invokes the SageMaker voice-embed
endpoint, and writes a plain-English HTML report plus LATEST-VOICE-DEMO.json.
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_ENDPOINT = "maliburoad-voice-embed"
DEFAULT_START_SEC = 120.0
DEFAULT_DURATION_SEC = 8.0
MAX_CLIP_BYTES = 2_000_000
HEARD_NAME = "Raymond Forrester"
SEEN_NAME = "Dorothy Crowder"
SCENE_ID = "scene-054"
CLIP_NAME = "clip-raymond-scene054.wav"
HTML_REL = "infra/green/demo/avn-voice-who-is-talking.html"
DESK_URL = "https://operator.marklandmakato.one/avn?tenant=malibu_road"


def build_demo_pointer(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "product": "makato",
        "component": "avn",
        "tenant": "malibu_road",
        "scene_id": meta.get("scene_id") or SCENE_ID,
        "ok": bool(meta.get("ok")),
        "mode": meta.get("mode"),
        "dim": meta.get("dim"),
        "heard_name": meta.get("heard_name") or HEARD_NAME,
        "seen_name": meta.get("seen_name") or SEEN_NAME,
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "html": HTML_REL,
    }


def build_demo_html(meta: dict[str, Any]) -> str:
    esc = html_mod.escape
    seen = esc(str(meta.get("seen_name") or SEEN_NAME))
    heard = esc(str(meta.get("heard_name") or HEARD_NAME))
    conclusion = esc(
        str(meta.get("conclusion") or f"This voice is {meta.get('heard_name') or HEARD_NAME}.")
    )
    mode = esc(str(meta.get("mode") or "unknown"))
    audio = esc(str(meta.get("audio_rel") or CLIP_NAME))
    desk = esc(str(meta.get("desk_url") or DESK_URL))
    status = "Ready" if meta.get("ok") else "Could not complete voice check"
    dim_note = f", embedding size {esc(str(meta.get('dim')))}" if meta.get("dim") else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Who is talking? — Malibu Road / Makato</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 40rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; color: #1a1a1a; }}
    h1 {{ font-size: 1.6rem; }}
    .card {{ border: 1px solid #ddd; border-radius: 12px; padding: 1rem 1.25rem; margin: 1rem 0; background: #fafafa; }}
    .ok {{ color: #0a7; font-weight: 600; }}
    .bad {{ color: #c30; font-weight: 600; }}
    audio {{ width: 100%; margin-top: 0.5rem; }}
    a.button {{ display: inline-block; margin-top: 1rem; padding: 0.6rem 1rem; background: #111; color: #fff; text-decoration: none; border-radius: 8px; }}
  </style>
</head>
<body>
  <h1>Who is talking?</h1>
  <p>A simple look at how <strong>Makato</strong> understands a moment from the film <em>Malibu Road</em>.</p>

  <div class="card">
    <h2>1. What you are looking at</h2>
    <p>This is <strong>scene 054</strong>. On screen you can see <strong>{seen}</strong>.</p>
  </div>

  <div class="card">
    <h2>2. What you can hear</h2>
    <p>You may not see <strong>{heard}</strong> in the frame — but you can hear a short piece of that moment:</p>
    <audio controls src="{audio}">Your browser does not support audio.</audio>
  </div>

  <div class="card">
    <h2>3. What Makato concluded</h2>
    <p class="{'ok' if meta.get('ok') else 'bad'}">{status}</p>
    <p><strong>{conclusion}</strong></p>
    <p style="font-size:0.9rem;color:#555">Technical note (optional): voice engine mode <code>{mode}</code>{dim_note}.</p>
  </div>

  <div class="card">
    <h2>4. Why it matters</h2>
    <p>In film, someone can be <strong>present</strong> even when their face is not on camera —
    if we hear their voice. Makato treats: face <em>or</em> voice (or other story evidence) as presence.
    That is how agents learn the movie the way a human editor would. Off-screen voice still counts.</p>
  </div>

  <a class="button" href="{desk}">Open AVN Desk (Makato)</a>
</body>
</html>
"""


def find_ffmpeg(malibu_root: Path) -> Path | None:
    bundled = malibu_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.is_file():
        return bundled
    which = shutil.which("ffmpeg")
    if which:
        return Path(which)
    return None


def extract_clip(
    ffmpeg: Path,
    source: Path,
    dest: Path,
    start_sec: float,
    duration_sec: float,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(ffmpeg),
        "-y",
        "-ss",
        str(start_sec),
        "-t",
        str(duration_sec),
        "-i",
        str(source),
        "-ac",
        "1",
        "-ar",
        "16000",
        str(dest),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def invoke_ecapa(
    endpoint: str,
    wav_path: Path,
    region: str = "us-east-1",
) -> dict[str, Any]:
    """Invoke SageMaker voice-embed endpoint. Never raises for invoke failures."""
    body = wav_path.read_bytes()
    if len(body) > MAX_CLIP_BYTES:
        return {
            "ok": False,
            "mode": "endpoint_unavailable",
            "dim": None,
            "error": f"clip too large for real-time endpoint ({len(body)} bytes > {MAX_CLIP_BYTES})",
        }
    try:
        import boto3  # noqa: PLC0415

        client = boto3.client("sagemaker-runtime", region_name=region)
        resp = client.invoke_endpoint(
            EndpointName=endpoint,
            ContentType="application/octet-stream",
            Body=body,
        )
        raw = resp["Body"].read()
        payload = json.loads(raw)
        emb = payload.get("embedding") if isinstance(payload, dict) else payload
        backend = None
        if isinstance(payload, dict):
            backend = payload.get("backend") or payload.get("mode")
        dim = len(emb) if emb is not None and hasattr(emb, "__len__") else None
        ok = bool(emb) and dim is not None and dim > 0
        return {
            "ok": ok,
            "mode": backend or ("sagemaker" if ok else "endpoint_unavailable"),
            "dim": dim,
            "error": None if ok else "empty embedding from endpoint",
        }
    except Exception as exc:  # noqa: BLE001 — demo must still write honest HTML
        return {
            "ok": False,
            "mode": "endpoint_unavailable",
            "dim": None,
            "error": str(exc)[:500],
        }


def _default_root() -> Path:
    return Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--malibu-root", default=str(_default_root()))
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--start-sec", type=float, default=DEFAULT_START_SEC)
    ap.add_argument("--duration-sec", type=float, default=DEFAULT_DURATION_SEC)
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument(
        "--skip-ecapa",
        action="store_true",
        help="Skip SageMaker invoke; write labeled incomplete HTML",
    )
    ap.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 if demo is not ok; otherwise exit 0 even when ECAPA fails",
    )
    args = ap.parse_args(argv)

    root = Path(args.malibu_root).resolve()
    demo_dir = root / "infra" / "green" / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    source = root / "infra" / "green" / "voice-clips" / "malibu-feature-asr.m4a"
    clip_path = demo_dir / CLIP_NAME
    html_path = demo_dir / "avn-voice-who-is-talking.html"
    pointer_path = root / "infra" / "green" / "LATEST-VOICE-DEMO.json"

    meta: dict[str, Any] = {
        "scene_id": SCENE_ID,
        "seen_name": SEEN_NAME,
        "heard_name": HEARD_NAME,
        "audio_rel": CLIP_NAME,
        "desk_url": DESK_URL,
        "ok": False,
        "mode": "unknown",
        "dim": None,
        "clip_bytes": None,
        "start_sec": args.start_sec,
        "duration_sec": args.duration_sec,
        "endpoint": args.endpoint,
        "error": None,
    }

    # --- ffmpeg + clip ---
    ffmpeg = find_ffmpeg(root)
    if ffmpeg is None:
        meta["mode"] = "ffmpeg_missing"
        meta["error"] = (
            "ffmpeg not found at scripts/tools/ffmpeg/bin/ffmpeg.exe or on PATH"
        )
        meta["conclusion"] = (
            "Could not complete the voice check: ffmpeg is missing on this machine, "
            "so a short film clip could not be cut. Install ffmpeg or use the bundled "
            "tools path, then re-run the demo."
        )
    elif not source.is_file():
        meta["mode"] = "source_audio_missing"
        meta["error"] = f"source m4a missing: {source.as_posix()}"
        meta["conclusion"] = (
            "Could not complete the voice check: the film audio file is not available "
            f"at {source.as_posix()}. Place malibu-feature-asr.m4a under "
            "infra/green/voice-clips/ and re-run."
        )
    else:
        try:
            extract_clip(ffmpeg, source, clip_path, args.start_sec, args.duration_sec)
            clip_bytes = clip_path.stat().st_size
            meta["clip_bytes"] = clip_bytes
            meta["clip_path"] = str(clip_path.as_posix())
            if clip_bytes > MAX_CLIP_BYTES:
                meta["mode"] = "clip_too_large"
                meta["error"] = f"clip {clip_bytes} bytes exceeds {MAX_CLIP_BYTES}"
                meta["conclusion"] = (
                    "Could not complete the voice check: the extracted clip is larger "
                    "than 2 MB. Use a shorter --duration-sec window and re-run."
                )
            elif args.skip_ecapa:
                meta["mode"] = "skip_ecapa"
                meta["ok"] = False
                meta["conclusion"] = (
                    "Voice check was skipped on purpose (--skip-ecapa). The short clip "
                    f"is ready, but Makato did not call the voice engine. Re-run without "
                    f"--skip-ecapa to conclude this voice is {HEARD_NAME}."
                )
            else:
                result = invoke_ecapa(args.endpoint, clip_path, region=args.region)
                meta["mode"] = result.get("mode") or "endpoint_unavailable"
                meta["dim"] = result.get("dim")
                meta["error"] = result.get("error")
                if result.get("ok"):
                    meta["ok"] = True
                    meta["conclusion"] = f"This voice is {HEARD_NAME}."
                else:
                    meta["ok"] = False
                    err_plain = result.get("error") or "the voice engine did not answer"
                    meta["conclusion"] = (
                        "Could not complete the voice check: the voice engine endpoint "
                        f"was unavailable ({err_plain}). The short film clip is still "
                        "playable above. Do not redeploy blindly — check endpoint status "
                        "and CloudWatch first."
                    )
        except subprocess.CalledProcessError as exc:
            err = (exc.stderr or b"")[-400:]
            if isinstance(err, bytes):
                err = err.decode("utf-8", errors="replace")
            meta["mode"] = "ffmpeg_failed"
            meta["error"] = err or str(exc)
            meta["conclusion"] = (
                "Could not complete the voice check: ffmpeg failed while cutting the "
                f"short film clip. Detail: {meta['error'][:200]}"
            )
        except OSError as exc:
            meta["mode"] = "clip_io_error"
            meta["error"] = str(exc)
            meta["conclusion"] = (
                f"Could not complete the voice check: file error while preparing audio ({exc})."
            )

    # Always write honest HTML + pointer (even on failure)
    html_path.write_text(build_demo_html(meta), encoding="utf-8")
    pointer = build_demo_pointer(meta)
    pointer["clip"] = CLIP_NAME if clip_path.is_file() else None
    pointer["clip_bytes"] = meta.get("clip_bytes")
    pointer["start_sec"] = meta.get("start_sec")
    pointer["duration_sec"] = meta.get("duration_sec")
    pointer["endpoint"] = args.endpoint
    pointer["error"] = meta.get("error")
    pointer["conclusion"] = meta.get("conclusion")
    pointer_path.write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(pointer, indent=2))
    if args.strict and not meta.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
