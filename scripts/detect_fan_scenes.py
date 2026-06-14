#!/usr/bin/env python3
"""Aggressive scene detection for fan mezzanine (PR-11b)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    from scenedetect import ContentDetector, detect
except ImportError:
    print("Install PySceneDetect: pip install scenedetect", file=sys.stderr)
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Install Pillow: pip install Pillow", file=sys.stderr)
    sys.exit(1)

DIRECTOR = "Montgomery Markland"
MEZZANINE_PLAYLIST = "fan/film/mezzanine/master.m3u8"
DETECT_MODE = "aggressive"
DETECT_THRESHOLD = 15.0
MIN_SCENE_LEN_FRAMES = 12
MIN_SCENE_SEC = 3.0
MAX_SCENE_SEC = 90.0
THUMB_WIDTH = 400


def iso_utc() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fmt_tc(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def resolve_ffmpeg_tools(script_dir: Path) -> tuple[str, str]:
    bundled = script_dir / "tools" / "ffmpeg" / "bin"
    ffmpeg = bundled / "ffmpeg.exe"
    ffprobe = bundled / "ffprobe.exe"
    if ffmpeg.exists() and ffprobe.exists():
        return str(ffmpeg), str(ffprobe)
    import shutil

    ffmpeg_cmd = shutil.which("ffmpeg")
    ffprobe_cmd = shutil.which("ffprobe")
    if ffmpeg_cmd and ffprobe_cmd:
        return ffmpeg_cmd, ffprobe_cmd
    raise RuntimeError("ffmpeg/ffprobe not found. Run build-mezzanine.ps1 first.")


def resolve_detect_source(root: Path) -> Path:
    trailer = sorted((root / "trailers").glob("*.mp4"), key=lambda p: p.stat().st_size, reverse=True)
    if trailer:
        return trailer[0]
    source = sorted((root / "film" / "source").glob("*.mp4"), key=lambda p: p.stat().st_size, reverse=True)
    if source:
        return source[0]
    playlist = root / "film" / "mezzanine" / "master.m3u8"
    if playlist.exists():
        return playlist
    raise FileNotFoundError(f"No video source under {root}")


def probe_duration(path: Path, ffprobe: str) -> float:
    raw = subprocess.check_output(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
        text=True,
    )
    data = json.loads(raw)
    return float(data.get("format", {}).get("duration") or 0)


def merge_short_scenes(pairs: list[tuple[float, float]], min_dur: float) -> list[tuple[float, float]]:
    if not pairs:
        return []
    buffer: list[tuple[float, float]] = []
    for start, end in pairs:
        if not buffer:
            buffer.append((start, end))
            continue
        b_start, b_end = buffer[-1]
        if (b_end - b_start) < min_dur:
            buffer[-1] = (b_start, end)
        else:
            buffer.append((start, end))
    if len(buffer) > 1 and (buffer[-1][1] - buffer[-1][0]) < min_dur:
        last_start, last_end = buffer.pop()
        prev_start, _ = buffer[-1]
        buffer[-1] = (prev_start, last_end)
    return buffer


def split_long_scenes(pairs: list[tuple[float, float]], max_dur: float) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for start, end in pairs:
        dur = end - start
        if dur <= max_dur:
            out.append((start, end))
            continue
        cursor = start
        while cursor < end:
            chunk_end = min(cursor + max_dur, end)
            if chunk_end - cursor >= MIN_SCENE_SEC:
                out.append((cursor, chunk_end))
            cursor = chunk_end
    return out


def extract_thumb(ffmpeg: str, video: Path, at_sec: float, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.jpg"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                f"{at_sec:.3f}",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(frame),
            ],
            check=True,
            capture_output=True,
        )
        with Image.open(frame) as im:
            im = im.convert("RGB")
            im.thumbnail((THUMB_WIDTH, THUMB_WIDTH), Image.Resampling.LANCZOS)
            im.save(out, "WEBP", quality=82, method=6)


def build_scene_records(
    pairs: list[tuple[float, float]],
    *,
    thumb_dir: Path,
    video_path: Path,
    ffmpeg: str,
    detected_at: str,
    threshold: float,
) -> tuple[list[dict], list[dict], list[dict]]:
    api_scenes: list[dict] = []
    catalog_scenes: list[dict] = []
    uploads: list[dict] = []

    for idx, (start, end) in enumerate(pairs, start=1):
        duration = round(end - start, 3)
        scene_id = f"scene-{idx:03d}"
        title = f"Scene {idx:03d}"
        mid = start + (duration / 2)
        thumb_file = thumb_dir / f"{scene_id}.webp"
        thumb_key = f"fan/thumbs/{scene_id}.webp"
        extract_thumb(ffmpeg, video_path, mid, thumb_file)

        api_scene = {
            "id": scene_id,
            "title": title,
            "description": f"Auto-detected beat {idx} ({DETECT_MODE} mode).",
            "start_tc": fmt_tc(start),
            "end_tc": fmt_tc(end),
            "duration_sec": duration,
            "spoiler_tier": 0,
            "is_spoiler": False,
            "slice_mode": "mezzanine",
            "mezzanine_playlist": MEZZANINE_PLAYLIST,
            "thumb_key": thumb_key,
            "detect_confidence": "draft",
        }
        api_scenes.append(api_scene)

        catalog_scenes.append(
            {
                "id": scene_id,
                "title": title,
                "source_type": "scene",
                "slice_mode": "mezzanine",
                "start_tc": fmt_tc(start),
                "end_tc": fmt_tc(end),
                "duration_sec": duration,
                "spoiler_tier": 0,
                "is_spoiler": False,
                "thumb_key": thumb_key,
                "mezzanine_playlist": MEZZANINE_PLAYLIST,
                "metadata": {
                    "ingested_at": detected_at,
                    "created_at": detected_at,
                    "suggested_title": title,
                    "marketing_blurb": None,
                    "decode_blurb": None,
                    "characters": [],
                    "cast": [],
                    "director": DIRECTOR,
                    "start_tc": fmt_tc(start),
                    "end_tc": fmt_tc(end),
                    "duration_sec": duration,
                    "tags": ["scene", "auto-detect", DETECT_MODE],
                    "enrichment_pass": 2,
                    "detect_mode": DETECT_MODE,
                    "detect_threshold": threshold,
                },
                "ops": {
                    "pinned_as_preset_scene": idx == 1,
                    "sort_order": idx,
                    "needs_review": True,
                },
            }
        )
        uploads.append({"file": str(thumb_file), "key": thumb_key, "content_type": "image/webp"})

    return api_scenes, catalog_scenes, uploads


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggressive PySceneDetect pass for fan mezzanine")
    parser.add_argument("--source-dir", default="fan-ingest")
    parser.add_argument("--video", default="", help="Override detect source video")
    parser.add_argument("--threshold", type=float, default=DETECT_THRESHOLD)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    threshold = args.threshold

    repo_root = Path(__file__).resolve().parent.parent
    root = Path(args.source_dir)
    if not root.is_absolute():
        root = repo_root / root

    script_dir = Path(__file__).resolve().parent
    ffmpeg, ffprobe = resolve_ffmpeg_tools(script_dir)
    video_path = Path(args.video) if args.video else resolve_detect_source(root)
    duration = probe_duration(video_path, ffprobe)
    detected_at = iso_utc()

    scene_list = detect(
        str(video_path),
        ContentDetector(threshold=threshold, min_scene_len=MIN_SCENE_LEN_FRAMES),
    )
    pairs = [(scene[0].seconds, scene[1].seconds) for scene in scene_list]
    pairs = merge_short_scenes(pairs, MIN_SCENE_SEC)
    pairs = split_long_scenes(pairs, MAX_SCENE_SEC)
    if pairs and pairs[-1][1] < duration - 0.5:
        pairs.append((pairs[-1][1], duration))

    thumb_dir = root / "_build" / "thumbs"
    api_scenes, catalog_scenes, thumb_uploads = build_scene_records(
        pairs,
        thumb_dir=thumb_dir,
        video_path=video_path,
        ffmpeg=ffmpeg,
        detected_at=detected_at,
        threshold=threshold,
    )

    scenes_doc = {
        "version": "1",
        "detectedAt": detected_at,
        "detectMode": DETECT_MODE,
        "detectThreshold": threshold,
        "source_video": (
            str(video_path.relative_to(root))
            if root in video_path.parents or video_path == root
            else str(video_path)
        ),
        "mezzanine_playlist": MEZZANINE_PLAYLIST,
        "duration_sec": round(duration, 3),
        "scene_count": len(api_scenes),
        "scenes": api_scenes,
    }

    out_dir = root / "film"
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_path = out_dir / "scenes.json"
    build_dir = root / "_build"
    build_dir.mkdir(parents=True, exist_ok=True)

    if not args.dry_run:
        scenes_path.write_text(json.dumps(scenes_doc, indent=2) + "\n", encoding="utf-8")
        (build_dir / "catalog-scenes.json").write_text(json.dumps(catalog_scenes, indent=2) + "\n", encoding="utf-8")
        api_scenes_path = {"scenes": api_scenes}
        for rel in ("services/api/data/fan-scenes.json", "hub/data/fan-scenes.json"):
            target = repo_root / rel
            target.write_text(json.dumps(api_scenes_path, indent=2) + "\n", encoding="utf-8")
        manifest_path = build_dir / "scene-upload-manifest.json"
        scenes_upload = {
            "file": str(scenes_path),
            "key": "fan/film/scenes.json",
            "content_type": "application/json",
        }
        manifest_path.write_text(
            json.dumps([scenes_upload, *thumb_uploads], indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        json.dumps(
            {
                "video": str(video_path),
                "duration_sec": round(duration, 3),
                "scenes": len(api_scenes),
                "detect_mode": DETECT_MODE,
                "threshold": threshold,
                "out": str(scenes_path),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())