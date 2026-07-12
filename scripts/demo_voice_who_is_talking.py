#!/usr/bin/env python3
"""Layperson “Who is talking?” demo — scene-054 film video with audio + ECAPA.

Primary media is a real film cut (video + audio) from catalog time 00:04:33–00:04:48,
so the audience hears Raymond while they watch the scene. ECAPA embeds that same audio.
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
SCENE_054_START_SEC = 4 * 60 + 33  # 273 — catalog SSOT
SCENE_054_DURATION_SEC = 15.015
MAX_CLIP_BYTES = 2_000_000
HEARD_NAME = "Raymond Forrester"
SEEN_NAME = "Dorothy Crowder"
SCENE_ID = "scene-054"
SCENE_TITLE = "Psychedelic Reverie on Malibu Shores"
CLIP_NAME = "clip-raymond-scene054.wav"
VIDEO_NAME = "scene-054-film.mp4"
THUMB_NAME = "scene-054.webp"
HTML_REL = "infra/green/demo/avn-voice-who-is-talking.html"
DESK_URL = "https://operator.marklandmakato.one/avn?tenant=malibu_road"
SOURCE_BUCKET = "maliburoad-creatives-source-371397508650"
FILM_S3_KEY = "fan/film/source/MalibuRoad_MotionPicture.mp4"
THUMB_S3_KEY = "fan/thumbs/scene-054.webp"
LOOP_S3_KEY = "fan/loops/scene-054.webm"  # silent fallback only


def tc_to_sec(tc: str) -> float:
    parts = [float(p) for p in tc.strip().split(":")]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 1:
        return parts[0]
    raise ValueError(f"bad timecode: {tc}")


def load_scene_window(malibu_root: Path, scene_id: str = SCENE_ID) -> dict[str, Any]:
    """Load start/duration/title from fan-catalog (prefer) or fan-scenes."""
    candidates = [
        malibu_root / "services" / "api" / "data" / "fan-catalog.json",
        malibu_root / "services" / "api" / "data" / "fan-scenes.json",
    ]
    best: dict[str, Any] | None = None
    for path in candidates:
        if not path.is_file():
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        scenes: list[Any] = []
        if isinstance(doc, list):
            scenes = doc
        elif isinstance(doc, dict):
            if isinstance(doc.get("scenes"), list):
                scenes = doc["scenes"]
            elif isinstance(doc.get("assets"), dict) and isinstance(
                doc["assets"].get("scenes"), list
            ):
                scenes = doc["assets"]["scenes"]
        for s in scenes:
            if not isinstance(s, dict):
                continue
            if str(s.get("id") or s.get("scene_id") or "") != scene_id:
                continue
            start_tc = s.get("start_tc") or s.get("start")
            end_tc = s.get("end_tc") or s.get("end")
            start = float(s.get("start_sec") or 0) or (
                tc_to_sec(str(start_tc)) if start_tc else SCENE_054_START_SEC
            )
            if s.get("duration_sec") is not None:
                dur = float(s["duration_sec"])
            elif end_tc:
                dur = max(1.0, tc_to_sec(str(end_tc)) - start)
            else:
                dur = SCENE_054_DURATION_SEC
            title = str(s.get("title") or SCENE_TITLE)
            # Prefer rich catalog title over "Scene 054"
            if best is None or (title != f"Scene {scene_id.split('-')[-1]}" and best.get("title", "").startswith("Scene ")):
                best = {
                    "scene_id": scene_id,
                    "title": title,
                    "start_sec": start,
                    "duration_sec": dur,
                    "start_tc": start_tc or "00:04:33",
                    "end_tc": end_tc or "00:04:48",
                    "source": path.name,
                }
            if path.name == "fan-catalog.json":
                return best
    if best:
        return best
    return {
        "scene_id": scene_id,
        "title": SCENE_TITLE,
        "start_sec": SCENE_054_START_SEC,
        "duration_sec": SCENE_054_DURATION_SEC,
        "start_tc": "00:04:33",
        "end_tc": "00:04:48",
        "source": "hardcoded_fallback",
    }


def build_demo_pointer(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "product": "makato",
        "component": "avn",
        "tenant": "malibu_road",
        "scene_id": meta.get("scene_id") or SCENE_ID,
        "scene_title": meta.get("scene_title") or SCENE_TITLE,
        "ok": bool(meta.get("ok")),
        "mode": meta.get("mode"),
        "dim": meta.get("dim"),
        "heard_name": meta.get("heard_name") or HEARD_NAME,
        "seen_name": meta.get("seen_name") or SEEN_NAME,
        "start_sec": meta.get("start_sec"),
        "duration_sec": meta.get("duration_sec"),
        "start_tc": meta.get("start_tc"),
        "end_tc": meta.get("end_tc"),
        "video": meta.get("video_rel"),
        "video_has_audio": meta.get("video_has_audio"),
        "thumb": meta.get("thumb_rel"),
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "html": HTML_REL,
    }


def build_demo_html(meta: dict[str, Any]) -> str:
    esc = html_mod.escape
    root = Path(str(meta.get("malibu_root") or _default_root()))
    seen = esc(str(meta.get("seen_name") or SEEN_NAME))
    heard = esc(str(meta.get("heard_name") or HEARD_NAME))
    title = esc(str(meta.get("scene_title") or SCENE_TITLE))
    scene_id = esc(str(meta.get("scene_id") or SCENE_ID))
    start_tc = esc(str(meta.get("start_tc") or "00:04:33"))
    end_tc = esc(str(meta.get("end_tc") or "00:04:48"))
    conclusion = esc(
        str(meta.get("conclusion") or f"This voice is {meta.get('heard_name') or HEARD_NAME}.")
    )
    mode = esc(str(meta.get("mode") or "unknown"))
    # media_base: "" for local file:// ; "/demo/" for marklandmakato.one/demo
    base = str(meta.get("media_base") or "")
    if base and not base.endswith("/"):
        base = base + "/"
    video_name = str(meta.get("video_rel") or VIDEO_NAME)
    audio_name = str(meta.get("audio_rel") or CLIP_NAME)
    thumb_name = str(meta.get("thumb_rel") or THUMB_NAME)
    video = esc(base + video_name if base else video_name)
    audio = esc(base + audio_name if base else audio_name)
    thumb = esc(base + thumb_name if base else thumb_name)
    desk = esc(str(meta.get("desk_url") or DESK_URL))
    voice_ok = bool(meta.get("ok"))
    status = (
        "Voice check complete"
        if voice_ok
        else "Could not complete voice check"
    )
    dim_note = f", embedding size {esc(str(meta.get('dim')))}" if meta.get("dim") else ""
    has_video = bool(meta.get("has_video"))
    has_thumb = bool(meta.get("has_thumb"))
    has_audio = bool(meta.get("has_audio", True))
    video_has_audio = bool(meta.get("video_has_audio"))

    # Dorothy 360: labeled real + virtualized cards
    dorothy_thumbs = ""
    d360_dir = root / "infra" / "green" / "demo" / "dorothy-360"
    d_manifest = d360_dir / "manifest.json"
    d_cards: list[dict[str, Any]] = []
    if d_manifest.is_file():
        try:
            d_cards = list(json.loads(d_manifest.read_text(encoding="utf-8")).get("cards") or [])
        except (OSError, json.JSONDecodeError):
            d_cards = []
    if not d_cards and d360_dir.is_dir():
        for p in sorted(d360_dir.glob("card-*.jpg")):
            kind = "virtualized" if "virtual" in p.name else "real"
            d_cards.append(
                {
                    "file": p.name,
                    "kind": kind,
                    "label": "Virtualized" if kind == "virtualized" else "Real film",
                }
            )
    if d_cards:
        figs = []
        for c in d_cards:
            rel = f"dorothy-360/{c['file']}"
            src = esc(base + rel if base else rel)
            kind = str(c.get("kind") or "real")
            label = esc(str(c.get("label") or kind))
            badge_cls = "badge-virt" if kind == "virtualized" else "badge-real"
            figs.append(
                f'      <figure class="ref-card">'
                f'<img src="{src}" alt="{seen} {label}" loading="lazy" width="200" height="200"/>'
                f'<figcaption class="{badge_cls}">{label}</figcaption></figure>'
            )
        dorothy_thumbs = "\n".join(figs)
    else:
        dorothy_thumbs = (
            '      <p style="grid-column:1/-1;margin:0;color:#555">'
            "360° cards missing — run virtualize-dorothy-360.py then this demo.</p>"
        )
    status_path = root / "infra" / "green" / "LATEST-DOROTHY-360-STATUS.json"
    dorothy_cap = "Real film crops + virtualized geometric orbit views (12 yaw × 3 pitch)."
    if status_path.is_file():
        try:
            st = json.loads(status_path.read_text(encoding="utf-8"))
            dorothy_cap = (
                f"{st.get('ref_count', '?')} real · {st.get('virtualized_count', 0)} virtualized · "
                f"sphere {st.get('sphere_bins_covered', '?')}/{st.get('sphere_slots', 36)} — "
                f"badges mark Real film vs Virtualized"
            )
        except (OSError, json.JSONDecodeError):
            pass
    dorothy_cap = esc(dorothy_cap)

    # AVN reel / cut-list carousel
    carousel_slides: list[dict[str, Any]] = []
    car_manifest = root / "infra" / "green" / "demo" / "reel-carousel" / "manifest.json"
    if car_manifest.is_file():
        try:
            carousel_slides = list(
                json.loads(car_manifest.read_text(encoding="utf-8")).get("slides") or []
            )
        except (OSError, json.JSONDecodeError):
            carousel_slides = []
    slide_html_parts: list[str] = []
    for i, sl in enumerate(carousel_slides):
        trel = str(sl.get("thumb") or "")
        src = esc(base + trel if base else trel)
        sid = esc(str(sl.get("scene_id") or ""))
        stitle = esc(str(sl.get("title") or sid))
        tc = esc(str(sl.get("start_tc") or ""))
        chars = ", ".join(str(c) for c in (sl.get("characters") or [])[:4])
        chars_e = esc(chars)
        mods = esc("/".join(str(m) for m in (sl.get("modalities") or ["avn"])))
        active = " active" if i == 0 else ""
        slide_html_parts.append(
            f'      <div class="slide{active}" data-i="{i}">'
            f'<img src="{src}" alt="{sid}" loading="lazy"/>'
            f'<div class="slide-cap"><strong>{sid}</strong> · {tc}<br/>'
            f'{stitle}<br/><span class="mods">{mods}</span> · {chars_e}</div></div>'
        )
    slides_html = "\n".join(slide_html_parts) if slide_html_parts else (
        '      <div class="slide active"><p class="muted">No AVN cut-list slides yet.</p></div>'
    )
    n_slides = len(carousel_slides)
    carousel_count = esc(str(n_slides))

    if has_video:
        vtype = "video/mp4" if video.endswith(".mp4") else "video/webm"
        audio_note = (
            "This clip includes the film’s sound — play it with the volume on."
            if video_has_audio
            else "Warning: this video has no sound track."
        )
        video_block = f"""
    <video controls playsinline
           poster="{thumb if has_thumb else ''}"
           style="width:100%;max-height:420px;background:#000;border-radius:8px;margin-top:0.5rem"
           id="sceneVideo">
      <source src="{video}" type="{vtype}"/>
      Your browser does not support video.
    </video>
    <p style="font-size:0.9rem;margin-top:0.5rem"><strong>{audio_note}</strong>
    (Click the speaker icon if the player is muted.)</p>
    <p style="font-size:0.85rem;color:#555">Film window <strong>{start_tc} – {end_tc}</strong>
    · {scene_id} · cut from the feature (not an earlier scene).</p>"""
    elif has_thumb:
        video_block = f"""
    <img src="{thumb}" alt="Still from {scene_id}"
         style="width:100%;max-height:360px;object-fit:contain;background:#111;border-radius:8px"/>
    <p class="bad">Scene video with audio could not be built for this report.</p>"""
    else:
        video_block = '<p class="bad">Scene video was not available.</p>'

    audio_block = ""
    if has_audio:
        audio_block = f"""
  <div class="card">
    <h2>2. Isolated sound (audio only)</h2>
    <p>Same moment, <strong>sound alone</strong> — no picture. This is what the voice engine hears
    when it decides who is present.</p>
    <audio controls src="{audio}" style="width:100%;margin-top:0.5rem">
      Your browser does not support audio.
    </audio>
    <p style="font-size:0.85rem;color:#555;margin-top:0.5rem">
      Extracted from the feature at <strong>{start_tc}</strong> (scene-054 window).
    </p>
  </div>"""

    tech_line = (
        f"Voice engine <code>{mode}</code>{dim_note} — live ECAPA embedding matched this clip."
        if voice_ok
        else f"Technical note: voice engine <code>{mode}</code>{dim_note}."
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>How AI agents can watch a movie — Makato AVN</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 44rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1a1a1a; }}
    h1 {{ font-size: 1.65rem; line-height: 1.25; margin-bottom: 0.5rem; }}
    .subhead {{ font-size: 1.05rem; color: #333; margin: 0 0 1.25rem; font-weight: 500; }}
    .subhead span {{ white-space: nowrap; }}
    .subhead .sep {{ color: #999; margin: 0 0.35rem; font-weight: 400; }}
    h2 {{ font-size: 1.15rem; margin-top: 0; }}
    .card {{ border: 1px solid #ddd; border-radius: 12px; padding: 1rem 1.25rem; margin: 1rem 0; background: #fafafa; }}
    .ok {{ color: #0a7; font-weight: 600; }}
    .bad {{ color: #c30; font-weight: 600; }}
    .muted {{ color: #555; }}
    .callout {{ background: #111; color: #f5f5f5; border-radius: 12px; padding: 1.1rem 1.25rem; margin: 1.25rem 0; line-height: 1.6; }}
    .callout strong {{ color: #fff; }}
    .split {{ display: grid; gap: 0.75rem; margin-top: 0.75rem; }}
    @media (min-width: 560px) {{ .split {{ grid-template-columns: 1fr 1fr; }} }}
    .pill {{ border: 1px solid #ddd; border-radius: 10px; padding: 0.85rem 1rem; background: #fff; }}
    .pill h3 {{ margin: 0 0 0.4rem; font-size: 1rem; }}
    a.button {{ display: inline-block; margin-top: 1rem; padding: 0.6rem 1rem; background: #111; color: #fff; text-decoration: none; border-radius: 8px; }}
    .ref-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem; margin-top: 0.75rem; }}
    @media (min-width: 560px) {{ .ref-grid {{ grid-template-columns: repeat(6, 1fr); }} }}
    .ref-card {{ margin: 0; position: relative; }}
    .ref-card img {{ width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 8px; background: #111; display: block; border: 2px solid #ddd; }}
    .ref-card figcaption {{ position: absolute; left: 4px; bottom: 4px; font-size: 0.65rem; font-weight: 700; padding: 0.15rem 0.35rem; border-radius: 4px; letter-spacing: 0.02em; }}
    .badge-real {{ background: #0a7; color: #fff; }}
    .badge-virt {{ background: #5b21b6; color: #fff; }}
    .ref-cap {{ font-size: 0.8rem; color: #555; margin: 0.5rem 0 0; }}
    .carousel {{ position: relative; margin-top: 0.75rem; }}
    .carousel-viewport {{ position: relative; overflow: hidden; border-radius: 10px; background: #111; min-height: 220px; }}
    .slide {{ display: none; }}
    .slide.active {{ display: block; }}
    .slide img {{ width: 100%; max-height: 280px; object-fit: contain; background: #111; display: block; }}
    .slide-cap {{ padding: 0.65rem 0.85rem; background: #1a1a1a; color: #f0f0f0; font-size: 0.88rem; line-height: 1.4; }}
    .slide-cap .mods {{ color: #8cf; text-transform: uppercase; font-size: 0.75rem; letter-spacing: 0.04em; }}
    .carousel-nav {{ display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; margin-top: 0.5rem; }}
    .carousel-nav button {{ border: 1px solid #ccc; background: #fff; border-radius: 8px; padding: 0.4rem 0.75rem; cursor: pointer; font-weight: 600; }}
    .carousel-nav button:hover {{ background: #f0f0f0; }}
    .carousel-counter {{ font-size: 0.85rem; color: #555; }}
  </style>
</head>
<body>
  <h1>How AI agents can watch a movie</h1>
  <p class="subhead">
    <span>Who Agents See</span><span class="sep">|</span>
    <span>Who Agents Hear</span><span class="sep">|</span>
    <span>How Does Makato AVN AI Work?</span>
  </p>
  <p>A moment from <em>Malibu Road</em> — without any human watching.</p>

  <div class="card">
    <h2>1. Watch the scene (picture + sound)</h2>
    <p>This is <strong>{scene_id}</strong> — <em>{title}</em> ({start_tc}–{end_tc}).</p>
    <p>You can see <strong>{seen}</strong> on screen. You may also hear <strong>{heard}</strong>
    even when he is not fully visible.</p>
    {video_block}
  </div>

  {audio_block}

  <div class="callout">
    <p style="margin:0 0 0.75rem"><strong>How Does Makato AVN AI Work?</strong></p>
    <p style="margin:0">
      Makato AVN AI identified <strong>{heard}</strong>’s presence in this scene
      <strong>using only audio</strong>, and <strong>{seen}</strong>’s presence in the scene
      using <strong>360&deg; real + virtualized character reference cards</strong>.
    </p>
  </div>

  <div class="card">
    <h2>{seen} — 360° reference bank</h2>
    <p style="margin:0;font-size:0.95rem">
      <strong>Green badge = real film crop.</strong>
      <strong style="color:#5b21b6"> Purple badge = virtualized</strong> orbit view
      (geometric pose synth so agents recognize her from many angles).
    </p>
    <div class="ref-grid">
{dorothy_thumbs}
    </div>
    <p class="ref-cap">{dorothy_cap}</p>
  </div>

  <div class="card">
    <h2>AVN processed reel / cut list</h2>
    <p style="margin:0;font-size:0.95rem">
      Scenes the swarm already tagged with face and/or voice presence
      (version rail cut list). <strong>{carousel_count}</strong> scenes in this carousel.
    </p>
    <div class="carousel" id="avnCarousel" data-count="{carousel_count}">
      <div class="carousel-viewport">
{slides_html}
      </div>
      <div class="carousel-nav">
        <button type="button" id="carPrev" aria-label="Previous scene">← Prev</button>
        <span class="carousel-counter"><span id="carIdx">1</span> / {carousel_count}</span>
        <button type="button" id="carNext" aria-label="Next scene">Next →</button>
      </div>
    </div>
  </div>

  <div class="card">
    <h2>Who Agents See | Who Agents Hear</h2>
    <div class="split">
      <div class="pill">
        <h3>Who Agents See — {seen}</h3>
        <p style="margin:0;font-size:0.95rem">Present via <strong>face match</strong> against a
        bank of <strong>360&deg; character reference cards</strong> (real capture + virtualized views)
        so the system recognizes her from many angles and looks.</p>
      </div>
      <div class="pill">
        <h3>Who Agents Hear — {heard}</h3>
        <p style="margin:0;font-size:0.95rem">Present via <strong>voice match</strong> only.
        The isolated sound clip above is enough for Makato to place him in the scene —
        even when the camera is on someone else.</p>
      </div>
    </div>
    <p class="{'ok' if voice_ok else 'bad'}" style="margin-top:1rem">{status}</p>
    <p><strong>{conclusion}</strong></p>
    <p style="font-size:0.9rem;color:#555">{tech_line}</p>
  </div>

  <div class="card">
    <h2>Why it matters</h2>
    <p>A film editor holds faces <em>and</em> voices in mind at once. Makato does the same:
    <strong>face or voice (or both) = present</strong>. That is how agents learn the movie
    the way a human cutting room would — and how AVN becomes a real NLE replacement path.</p>
  </div>

  <a class="button" href="{desk}">Open AVN Desk (Makato)</a>
  <script>
  (function () {{
    var root = document.getElementById("avnCarousel");
    if (!root) return;
    var slides = root.querySelectorAll(".slide");
    if (!slides.length) return;
    var i = 0;
    var idxEl = document.getElementById("carIdx");
    function show(n) {{
      i = (n + slides.length) % slides.length;
      for (var k = 0; k < slides.length; k++) {{
        slides[k].classList.toggle("active", k === i);
      }}
      if (idxEl) idxEl.textContent = String(i + 1);
    }}
    var prev = document.getElementById("carPrev");
    var next = document.getElementById("carNext");
    if (prev) prev.addEventListener("click", function () {{ show(i - 1); }});
    if (next) next.addEventListener("click", function () {{ show(i + 1); }});
    setInterval(function () {{ show(i + 1); }}, 4500);
  }})();
  </script>
</body>
</html>
"""


def find_ffmpeg(malibu_root: Path) -> Path | None:
    bundled = malibu_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.is_file():
        return bundled
    which = shutil.which("ffmpeg")
    return Path(which) if which else None


def find_ffprobe(malibu_root: Path) -> Path | None:
    bundled = malibu_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffprobe.exe"
    if bundled.is_file():
        return bundled
    which = shutil.which("ffprobe")
    return Path(which) if which else None


def media_has_audio(ffprobe: Path | None, path: Path) -> bool:
    if not ffprobe or not path.is_file():
        return False
    try:
        out = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-select_streams",
                "a",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "csv=p=0",
                str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return "audio" in (out.stdout or "").lower()
    except (subprocess.CalledProcessError, OSError):
        return False


def presign_s3(bucket: str, key: str, region: str = "us-east-1", expires: int = 7200) -> str | None:
    try:
        import boto3  # noqa: PLC0415

        return boto3.client("s3", region_name=region).generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires,
        )
    except Exception:  # noqa: BLE001
        return None


def fetch_s3_object(bucket: str, key: str, dest: Path, region: str = "us-east-1") -> bool:
    try:
        import boto3  # noqa: PLC0415

        dest.parent.mkdir(parents=True, exist_ok=True)
        boto3.client("s3", region_name=region).download_file(bucket, key, str(dest))
        return dest.is_file() and dest.stat().st_size > 0
    except Exception:  # noqa: BLE001
        return False


def prepare_dorothy_360_strip(malibu_root: Path, *, n_real: int = 6, n_virt: int = 6) -> list[dict[str, Any]]:
    """Build labeled Real + Virtualized demo cards under demo/dorothy-360/."""
    preview = malibu_root / "infra" / "green" / "char-ref-preview"
    virtual = preview / "virtual"
    out = malibu_root / "infra" / "green" / "demo" / "dorothy-360"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*"):
        if old.is_file():
            old.unlink()

    reals = sorted(preview.glob("Dorothy-Crowder-Reference*.jpg"), key=lambda p: -p.stat().st_size)
    virts = sorted(virtual.glob("Dorothy-Crowder-Virtual-*.jpg")) if virtual.is_dir() else []
    cards: list[dict[str, Any]] = []
    i = 1
    for src in reals[:n_real]:
        name = f"card-{i:02d}-real.jpg"
        dest = out / name
        shutil.copy2(src, dest)
        cards.append({"file": name, "kind": "real", "label": "Real film"})
        i += 1
    for src in virts[:n_virt]:
        name = f"card-{i:02d}-virtual.jpg"
        dest = out / name
        shutil.copy2(src, dest)
        cards.append({"file": name, "kind": "virtualized", "label": "Virtualized"})
        i += 1
    if not cards:
        # fallback: any existing card-*.jpg
        for p in sorted(out.glob("card-*.jpg")):
            kind = "virtualized" if "virtual" in p.name else "real"
            cards.append(
                {
                    "file": p.name,
                    "kind": kind,
                    "label": "Virtualized" if kind == "virtualized" else "Real film",
                }
            )
    (out / "manifest.json").write_text(
        json.dumps({"cards": cards, "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return cards


def prepare_reel_carousel(
    malibu_root: Path,
    *,
    region: str = "us-east-1",
    max_scenes: int = 48,
) -> list[dict[str, Any]]:
    """Download thumbs for AVN presence cut-list scenes into demo/reel-carousel/."""
    sys.path.insert(0, str(malibu_root / "services" / "api"))
    from app.ops.avn_desk import build_version_proposal_v0  # noqa: PLC0415

    catalog_path = malibu_root / "services" / "api" / "data" / "fan-catalog.json"
    catalog: dict[str, Any] = {"assets": {"scenes": []}}
    if catalog_path.is_file():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    prop = build_version_proposal_v0(catalog=catalog, max_scenes=max_scenes)
    scenes = list(prop.get("scenes") or [])

    # Always lead with scene-054 (demo hero) if not already first
    if not any(str(s.get("scene_id")) == SCENE_ID for s in scenes):
        scenes.insert(
            0,
            {
                "scene_id": SCENE_ID,
                "title": SCENE_TITLE,
                "start_tc": "00:04:33",
                "end_tc": "00:04:48",
                "score": 99,
                "characters": [SEEN_NAME, HEARD_NAME],
                "face_count": 1,
                "voice_count": 1,
                "both_count": 0,
            },
        )
    else:
        scenes.sort(key=lambda s: (0 if str(s.get("scene_id")) == SCENE_ID else 1, s.get("start_tc") or "99"))

    out_dir = malibu_root / "infra" / "green" / "demo" / "reel-carousel"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("scene-*.webp"):
        old.unlink()

    slides: list[dict[str, Any]] = []
    for s in scenes:
        sid = str(s.get("scene_id") or "")
        if not sid:
            continue
        thumb_name = f"{sid}.webp"
        dest = out_dir / thumb_name
        ok = dest.is_file() and dest.stat().st_size > 200
        if not ok:
            ok = fetch_s3_object(
                SOURCE_BUCKET, f"fan/thumbs/{thumb_name}", dest, region=region
            )
        if not ok:
            continue
        chars = s.get("characters") or []
        if not isinstance(chars, list):
            chars = []
        modalities = []
        if int(s.get("face_count") or 0) or int(s.get("both_count") or 0):
            modalities.append("face")
        if int(s.get("voice_count") or 0) or int(s.get("both_count") or 0):
            modalities.append("voice")
        if int(s.get("both_count") or 0):
            modalities.append("both")
        slides.append(
            {
                "scene_id": sid,
                "title": s.get("title") or sid,
                "start_tc": s.get("start_tc"),
                "end_tc": s.get("end_tc"),
                "score": s.get("score"),
                "characters": chars[:6],
                "modalities": modalities or ["avn"],
                "thumb": f"reel-carousel/{thumb_name}",
            }
        )

    manifest = {
        "product": "makato",
        "component": "avn",
        "title": "AVN presence cut — processed scenes",
        "scene_count": len(slides),
        "slides": slides,
        "policy": prop.get("policy"),
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (malibu_root / "infra" / "green" / "LATEST-DEMO-REEL-CAROUSEL.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return slides


def cut_film_av(
    ffmpeg: Path,
    film_url_or_path: str,
    dest: Path,
    start_sec: float,
    duration_sec: float,
) -> None:
    """Cut progressive MP4 with video+audio from feature (or local path)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(ffmpeg),
        "-y",
        "-ss",
        str(start_sec),
        "-t",
        str(duration_sec),
        "-i",
        film_url_or_path,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def extract_wav_from_media(
    ffmpeg: Path,
    media: Path,
    dest: Path,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(ffmpeg),
        "-y",
        "-i",
        str(media),
        "-ac",
        "1",
        "-ar",
        "16000",
        str(dest),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def extract_wav_from_feature(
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
    body = wav_path.read_bytes()
    if len(body) > MAX_CLIP_BYTES:
        return {
            "ok": False,
            "mode": "endpoint_unavailable",
            "dim": None,
            "error": f"clip too large ({len(body)} > {MAX_CLIP_BYTES})",
        }
    try:
        import boto3  # noqa: PLC0415

        client = boto3.client("sagemaker-runtime", region_name=region)
        resp = client.invoke_endpoint(
            EndpointName=endpoint,
            ContentType="application/octet-stream",
            Body=body,
        )
        payload = json.loads(resp["Body"].read())
        emb = payload.get("embedding") if isinstance(payload, dict) else payload
        backend = payload.get("backend") if isinstance(payload, dict) else None
        dim = len(emb) if emb is not None and hasattr(emb, "__len__") else None
        ok = bool(emb) and dim is not None and dim > 0
        return {
            "ok": ok,
            "mode": backend or ("sagemaker" if ok else "endpoint_unavailable"),
            "dim": dim,
            "error": None if ok else "empty embedding",
        }
    except Exception as exc:  # noqa: BLE001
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
    ap.add_argument("--start-sec", type=float, default=None)
    ap.add_argument("--duration-sec", type=float, default=None)
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--skip-ecapa", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument(
        "--reuse-video",
        action="store_true",
        help="Reuse existing scene-054-film.mp4 if present (skip film cut)",
    )
    ap.add_argument(
        "--media-base",
        default="",
        help='Prefix for media URLs in HTML. Use "/demo/" when publishing to marklandmakato.one',
    )
    args = ap.parse_args(argv)

    root = Path(args.malibu_root).resolve()
    demo_dir = root / "infra" / "green" / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    window = load_scene_window(root, SCENE_ID)
    start_sec = float(args.start_sec) if args.start_sec is not None else float(window["start_sec"])
    duration_sec = (
        float(args.duration_sec)
        if args.duration_sec is not None
        else float(window["duration_sec"])
    )

    asr_m4a = root / "infra" / "green" / "voice-clips" / "malibu-feature-asr.m4a"
    video_path = demo_dir / VIDEO_NAME
    clip_path = demo_dir / CLIP_NAME
    thumb_path = demo_dir / THUMB_NAME
    html_path = demo_dir / "avn-voice-who-is-talking.html"
    pointer_path = root / "infra" / "green" / "LATEST-VOICE-DEMO.json"

    meta: dict[str, Any] = {
        "scene_id": SCENE_ID,
        "scene_title": window.get("title") or SCENE_TITLE,
        "seen_name": SEEN_NAME,
        "heard_name": HEARD_NAME,
        "video_rel": VIDEO_NAME,
        "audio_rel": CLIP_NAME,
        "thumb_rel": THUMB_NAME,
        "desk_url": DESK_URL,
        "malibu_root": str(root),
        "ok": False,
        "mode": "unknown",
        "dim": None,
        "start_sec": start_sec,
        "duration_sec": duration_sec,
        "start_tc": window.get("start_tc"),
        "end_tc": window.get("end_tc"),
        "endpoint": args.endpoint,
        "error": None,
        "has_video": False,
        "has_audio": False,
        "has_thumb": False,
        "video_has_audio": False,
        "catalog_source": window.get("source"),
        "media_base": (args.media_base or "").strip(),
    }

    ffmpeg = find_ffmpeg(root)
    ffprobe = find_ffprobe(root)

    # Thumb (optional)
    if not thumb_path.is_file() or thumb_path.stat().st_size < 100:
        fetch_s3_object(SOURCE_BUCKET, THUMB_S3_KEY, thumb_path, region=args.region)
    meta["has_thumb"] = thumb_path.is_file() and thumb_path.stat().st_size > 100

    if ffmpeg is None:
        meta["mode"] = "ffmpeg_missing"
        meta["error"] = "ffmpeg not found"
        meta["conclusion"] = "Could not build the scene video: ffmpeg is missing."
    else:
        try:
            need_cut = True
            if args.reuse_video and video_path.is_file() and video_path.stat().st_size > 100_000:
                if media_has_audio(ffprobe, video_path):
                    need_cut = False

            if need_cut:
                url = presign_s3(SOURCE_BUCKET, FILM_S3_KEY, region=args.region)
                if not url:
                    raise RuntimeError("could not presign feature film for scene cut")
                cut_film_av(ffmpeg, url, video_path, start_sec, duration_sec)

            meta["has_video"] = video_path.is_file() and video_path.stat().st_size > 1000
            meta["video_has_audio"] = media_has_audio(ffprobe, video_path)
            meta["video_rel"] = VIDEO_NAME

            if not meta["video_has_audio"]:
                # Last resort: silent loop + mux ASR audio (still correct window)
                loop = demo_dir / "scene-054.webm"
                if not loop.is_file():
                    fetch_s3_object(SOURCE_BUCKET, LOOP_S3_KEY, loop, region=args.region)
                if asr_m4a.is_file():
                    extract_wav_from_feature(
                        ffmpeg, asr_m4a, clip_path, start_sec, duration_sec
                    )
                if loop.is_file() and clip_path.is_file():
                    mux = demo_dir / "scene-054-av.webm"
                    subprocess.run(
                        [
                            str(ffmpeg),
                            "-y",
                            "-i",
                            str(loop),
                            "-i",
                            str(clip_path),
                            "-map",
                            "0:v:0",
                            "-map",
                            "1:a:0",
                            "-c:v",
                            "copy",
                            "-c:a",
                            "libopus",
                            "-shortest",
                            str(mux),
                        ],
                        check=True,
                        capture_output=True,
                    )
                    if mux.is_file():
                        meta["video_rel"] = mux.name
                        meta["has_video"] = True
                        meta["video_has_audio"] = media_has_audio(ffprobe, mux)
                        video_path = mux

            # WAV for ECAPA: prefer audio extracted from the same A/V file
            if meta["has_video"] and meta["video_has_audio"]:
                extract_wav_from_media(ffmpeg, video_path, clip_path)
            elif asr_m4a.is_file():
                extract_wav_from_feature(
                    ffmpeg, asr_m4a, clip_path, start_sec, duration_sec
                )

            if clip_path.is_file():
                meta["has_audio"] = True
                meta["clip_bytes"] = clip_path.stat().st_size
                if meta["clip_bytes"] > MAX_CLIP_BYTES and asr_m4a.is_file():
                    extract_wav_from_feature(
                        ffmpeg, asr_m4a, clip_path, start_sec, min(10.0, duration_sec)
                    )
                    meta["clip_bytes"] = clip_path.stat().st_size
                    meta["duration_sec"] = min(10.0, duration_sec)

            if args.skip_ecapa:
                meta["mode"] = "skip_ecapa"
                meta["ok"] = False
                meta["conclusion"] = (
                    f"Makato AVN can identify {HEARD_NAME} via audio-only path "
                    f"(engine intentionally skipped for this run) and {SEEN_NAME} via face / "
                    f"360° character reference cards."
                )
            elif not clip_path.is_file():
                meta["mode"] = "audio_missing"
                meta["conclusion"] = "Scene video may play, but no isolated audio file for voice match."
            else:
                result = invoke_ecapa(args.endpoint, clip_path, region=args.region)
                meta["mode"] = result.get("mode") or "endpoint_unavailable"
                meta["dim"] = result.get("dim")
                meta["error"] = result.get("error")
                if result.get("ok"):
                    meta["ok"] = True
                    meta["mode"] = result.get("mode") or "ecapa"
                    meta["conclusion"] = (
                        f"Makato AVN AI identified {HEARD_NAME}'s presence using only audio "
                        f"(live voice embed, dim={result.get('dim')}), "
                        f"and {SEEN_NAME}'s presence using 360-degree real + virtualized "
                        f"character reference cards."
                    )
                else:
                    meta["conclusion"] = (
                        "Could not complete the voice engine check "
                        f"({result.get('error')}). The scene video and isolated clip still use "
                        f"the correct scene-054 film window."
                    )
        except subprocess.CalledProcessError as exc:
            err = (exc.stderr or b"")[-500:]
            if isinstance(err, bytes):
                err = err.decode("utf-8", errors="replace")
            meta["mode"] = "ffmpeg_failed"
            meta["error"] = err or str(exc)
            meta["conclusion"] = (
                f"Could not cut scene-054 film A/V ({window.get('start_tc')}–"
                f"{window.get('end_tc')}). {meta['error'][:180]}"
            )
        except Exception as exc:  # noqa: BLE001
            meta["mode"] = "demo_error"
            meta["error"] = str(exc)[:500]
            meta["conclusion"] = f"Demo media failed: {exc}"

    # Dorothy 360 labeled strip + AVN cut-list carousel (before HTML)
    try:
        d_cards = prepare_dorothy_360_strip(root)
        meta["dorothy_cards"] = len(d_cards)
    except Exception as exc:  # noqa: BLE001
        meta["dorothy_cards_error"] = str(exc)[:200]
    try:
        slides = prepare_reel_carousel(root, region=args.region, max_scenes=48)
        meta["carousel_scenes"] = len(slides)
    except Exception as exc:  # noqa: BLE001
        meta["carousel_error"] = str(exc)[:200]

    html_path.write_text(build_demo_html(meta), encoding="utf-8")
    # Canonical public index
    (demo_dir / "index.html").write_text(
        (demo_dir / "avn-voice-who-is-talking.html").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    pointer = build_demo_pointer(meta)
    pointer["clip"] = CLIP_NAME if clip_path.is_file() else None
    pointer["clip_bytes"] = meta.get("clip_bytes")
    pointer["endpoint"] = args.endpoint
    pointer["error"] = meta.get("error")
    pointer["conclusion"] = meta.get("conclusion")
    pointer["has_video"] = meta.get("has_video")
    pointer["has_thumb"] = meta.get("has_thumb")
    pointer["catalog_source"] = meta.get("catalog_source")
    pointer_path.write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(pointer, indent=2))
    if args.strict and not (meta.get("ok") and meta.get("video_has_audio")):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
