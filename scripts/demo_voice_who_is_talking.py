"""Layperson “Who is talking?” demo — pure HTML/JSON builders (no live SageMaker).

Later tasks extend this with clip extract + ECAPA invoke + CLI main.
"""
from __future__ import annotations

import html as html_mod
from datetime import datetime, timezone
from typing import Any


def build_demo_pointer(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "product": "makato",
        "component": "avn",
        "tenant": "malibu_road",
        "scene_id": meta.get("scene_id") or "scene-054",
        "ok": bool(meta.get("ok")),
        "mode": meta.get("mode"),
        "dim": meta.get("dim"),
        "heard_name": meta.get("heard_name") or "Raymond Forrester",
        "seen_name": meta.get("seen_name") or "Dorothy Crowder",
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "html": "infra/green/demo/avn-voice-who-is-talking.html",
    }


def build_demo_html(meta: dict[str, Any]) -> str:
    esc = html_mod.escape
    seen = esc(str(meta.get("seen_name") or "Dorothy Crowder"))
    heard = esc(str(meta.get("heard_name") or "Raymond Forrester"))
    conclusion = esc(
        str(meta.get("conclusion") or f"This voice is {meta.get('heard_name') or 'Raymond Forrester'}.")
    )
    mode = esc(str(meta.get("mode") or "unknown"))
    audio = esc(str(meta.get("audio_rel") or "clip-raymond-scene054.wav"))
    desk = esc(
        str(meta.get("desk_url") or "https://operator.marklandmakato.one/avn?tenant=malibu_road")
    )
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
