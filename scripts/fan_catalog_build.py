#!/usr/bin/env python3
"""Build fan/catalog.json from local fan-ingest staging (PR-11a)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("Pillow required: pip install Pillow", file=sys.stderr)
    sys.exit(1)

DIRECTOR = "Montgomery Markland"
MEZZANINE_PLAYLIST = "fan/film/mezzanine/master.m3u8"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTS = {".mp4"}


def slugify(name: str) -> str:
    stem = Path(name).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return slug or "asset"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


def aspect_label(w: int, h: int) -> str:
    if w <= 0 or h <= 0:
        return "unknown"
    g = gcd(w, h)
    return f"{w // g}:{h // g}"


def probe_image(path: Path) -> dict:
    with Image.open(path) as im:
        w, h = im.size
    return {"width": w, "height": h, "aspect": aspect_label(w, h)}


def probe_video(path: Path, ffprobe: str) -> dict:
    raw = subprocess.check_output(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        text=True,
    )
    data = json.loads(raw)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    duration = float(data.get("format", {}).get("duration") or 0)
    fps_raw = video.get("r_frame_rate") or video.get("avg_frame_rate") or "24/1"
    if "/" in str(fps_raw):
        num, den = str(fps_raw).split("/", 1)
        fps = float(num) / float(den) if float(den) else 24.0
    else:
        fps = float(fps_raw)
    return {
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "aspect": aspect_label(int(video.get("width") or 0), int(video.get("height") or 0)),
        "duration_sec": round(duration, 3),
        "codec": video.get("codec_name"),
        "fps": round(fps, 3),
        "has_audio": bool(audio),
    }


def suggested_title(slug: str) -> str:
    return slug.replace("-", " ").title()


def suggested_tags(source_type: str, aspect: str) -> list[str]:
    tags = ["malibu-road"]
    if source_type == "still":
        tags.extend(["still", "frame"])
    elif source_type == "onesheet":
        tags.extend(["onesheet", "poster"])
    elif source_type == "trailer":
        tags.append("trailer")
    if aspect in ("16:9", "9:16"):
        tags.append(aspect.replace(":", "x"))
    return tags


def allowed_templates(source_type: str) -> list[str]:
    if source_type == "still":
        return ["meme_card", "quote_card", "poster_style"]
    if source_type == "onesheet":
        return ["poster_style", "meme_card"]
    return ["trailer_recut"]


def make_thumb(src: Path, thumb_dir: Path, asset_id: str) -> Path:
    thumb_dir.mkdir(parents=True, exist_ok=True)
    out = thumb_dir / f"{asset_id}.webp"
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((400, 400), Image.Resampling.LANCZOS)
        im.save(out, "WEBP", quality=82, method=6)
    return out


def load_detected_scenes(root: Path) -> list[dict] | None:
    scenes_path = root / "film" / "scenes.json"
    if not scenes_path.exists():
        return None
    data = json.loads(scenes_path.read_text(encoding="utf-8"))
    catalog_path = root / "_build" / "catalog-scenes.json"
    if catalog_path.exists():
        return json.loads(catalog_path.read_text(encoding="utf-8"))
    return [
        {
            "id": scene["id"],
            "title": scene.get("title", scene["id"]),
            "source_type": "scene",
            "slice_mode": scene.get("slice_mode", "mezzanine"),
            "start_tc": scene["start_tc"],
            "end_tc": scene["end_tc"],
            "duration_sec": scene.get("duration_sec"),
            "spoiler_tier": scene.get("spoiler_tier", 0),
            "is_spoiler": scene.get("is_spoiler", False),
            "thumb_key": scene.get("thumb_key"),
            "mezzanine_playlist": scene.get("mezzanine_playlist", MEZZANINE_PLAYLIST),
            "metadata": {
                "suggested_title": scene.get("title", scene["id"]),
                "marketing_blurb": None,
                "decode_blurb": None,
                "characters": [],
                "cast": [],
                "director": DIRECTOR,
                "start_tc": scene["start_tc"],
                "end_tc": scene["end_tc"],
                "duration_sec": scene.get("duration_sec"),
                "tags": ["scene", "auto-detect"],
                "enrichment_pass": 2,
            },
            "ops": {"pinned_as_preset_scene": False, "sort_order": None, "needs_review": True},
        }
        for scene in data.get("scenes", [])
    ]


def stub_scenes(duration_sec: float) -> list[dict]:
    if duration_sec <= 0:
        return []
    chunk = 20
    count = min(7, max(1, math.floor(duration_sec / chunk)))
    scenes = []
    for i in range(count):
        start = i * chunk
        end = min(duration_sec, start + chunk)
        if end - start < 5:
            break
        scenes.append(
            {
                "id": f"trailer-scene-{i + 1:02d}",
                "title": f"Trailer Beat {i + 1}",
                "source_type": "scene",
                "slice_mode": "mezzanine",
                "start_tc": fmt_tc(start),
                "end_tc": fmt_tc(end),
                "duration_sec": round(end - start, 3),
                "spoiler_tier": 0,
                "is_spoiler": False,
                "thumb_key": f"fan/thumbs/scene-trailer-scene-{i + 1:02d}.webp",
                "mezzanine_playlist": MEZZANINE_PLAYLIST,
                "metadata": {
                    "suggested_title": f"Trailer Beat {i + 1}",
                    "marketing_blurb": None,
                    "decode_blurb": None,
                    "characters": [],
                    "cast": [],
                    "director": DIRECTOR,
                    "tags": ["trailer", "scene"],
                    "enrichment_pass": 2,
                },
                "ops": {"pinned_as_preset_scene": i == 0, "sort_order": i + 1},
            }
        )
    return scenes


def fmt_tc(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def build_asset(
    path: Path,
    source_type: str,
    s3_folder: str,
    thumb_dir: Path,
    ffprobe: str | None,
    now_iso: str,
) -> tuple[dict, Path | None]:
    asset_id = slugify(path.name)
    ext = path.suffix.lower()
    source_key = f"fan/{s3_folder}/{asset_id}{ext}"
    thumb_key = f"fan/thumbs/{asset_id}.webp"
    stat = path.stat()
    meta = {
        "ingested_at": now_iso,
        "created_at": iso_utc(stat.st_ctime),
        "file_size": stat.st_size,
        "content_hash": sha256_file(path),
        "mime": mime_for(ext),
        "suggested_title": suggested_title(asset_id),
        "marketing_blurb": None,
        "decode_blurb": None,
        "characters": [],
        "cast": [],
        "director": DIRECTOR,
        "start_tc": None,
        "end_tc": None,
        "duration_sec": None,
        "tags": suggested_tags(source_type, "unknown"),
        "enrichment_pass": 2,
    }

    thumb_path = None
    if ext in IMAGE_EXTS:
        probe = probe_image(path)
        meta.update(probe)
        meta["tags"] = suggested_tags(source_type, probe["aspect"])
        thumb_path = make_thumb(path, thumb_dir, asset_id)
    elif ext in VIDEO_EXTS and ffprobe:
        probe = probe_video(path, ffprobe)
        meta.update(probe)
        meta["tags"] = suggested_tags(source_type, probe["aspect"])

    asset = {
        "id": asset_id,
        "title": meta["suggested_title"],
        "source_type": source_type,
        "source_key": source_key,
        "thumb_key": thumb_key,
        "is_spoiler": False,
        "allowedTemplates": allowed_templates(source_type),
        "metadata": meta,
        "ops": {
            "pinned_as_preset_still": False,
            "pinned_as_preset_onesheet": False,
            "sort_order": None,
        },
    }
    return asset, thumb_path


def mime_for(ext: str) -> str:
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".m3u8": "application/vnd.apple.mpegurl",
        ".ts": "video/mp2t",
    }.get(ext, "application/octet-stream")


def build_presets(stills: list, onesheets: list, scenes: list) -> list[dict]:
    def earliest(items: list) -> dict | None:
        if not items:
            return None
        return sorted(items, key=lambda a: a["metadata"]["created_at"])[0]

    presets = []
    sort = 1

    still = earliest(stills)
    if still:
        presets.append(
            {
                "id": "preset-still-meme-classic",
                "label": f"{still['title']} · meme",
                "description": "Still → classic meme card",
                "template_id": "meme_card",
                "style_id": "classic",
                "aspect": "1:1",
                "source_type": "still",
                "asset_id": still["id"],
                "featured": True,
                "sort": sort,
            }
        )
        sort += 1

    onesheet = earliest(onesheets)
    if onesheet:
        presets.append(
            {
                "id": "preset-onesheet-neo-noir-9x16",
                "label": f"{onesheet['title']} · neo-noir",
                "description": "One-sheet → neo-noir vertical poster",
                "template_id": "poster_style",
                "style_id": "neo_noir",
                "aspect": "9:16",
                "source_type": "onesheet",
                "asset_id": onesheet["id"],
                "featured": True,
                "sort": sort,
            }
        )
        sort += 1

    scene = scenes[0] if scenes else None
    if scene:
        presets.append(
            {
                "id": "preset-scene-raw-9x16",
                "label": f"{scene['title']} · raw clip",
                "description": "Scene slice → raw 9:16 clip",
                "template_id": "scene_clip",
                "style_id": "raw",
                "aspect": "9:16",
                "source_type": "scene",
                "asset_id": scene["id"],
                "featured": True,
                "sort": sort,
            }
        )

    return presets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default="fan-ingest")
    parser.add_argument("--out", required=True)
    parser.add_argument("--ffprobe", default="")
    args = parser.parse_args()

    root = Path(args.source_dir)
    thumb_dir = root / "_build" / "thumbs"
    now_iso = iso_utc(datetime.now(tz=timezone.utc).timestamp())

    stills, onesheets, trailers = [], [], []
    uploads: list[tuple[Path, str, str]] = []

    for path in sorted((root / "stills").glob("*")):
        if path.suffix.lower() not in IMAGE_EXTS:
            continue
        asset, thumb = build_asset(path, "still", "stills", thumb_dir, args.ffprobe or None, now_iso)
        stills.append(asset)
        uploads.append((path, asset["source_key"], asset["metadata"]["mime"]))
        if thumb:
            uploads.append((thumb, asset["thumb_key"], "image/webp"))

    for path in sorted((root / "onesheets").glob("*")):
        if path.suffix.lower() not in IMAGE_EXTS:
            continue
        asset, thumb = build_asset(path, "onesheet", "onesheets", thumb_dir, args.ffprobe or None, now_iso)
        onesheets.append(asset)
        uploads.append((path, asset["source_key"], asset["metadata"]["mime"]))
        if thumb:
            uploads.append((thumb, asset["thumb_key"], "image/webp"))

    for path in sorted((root / "trailers").glob("*.mp4")):
        asset, _ = build_asset(path, "trailer", "trailers", thumb_dir, args.ffprobe or None, now_iso)
        trailers.append(asset)
        uploads.append((path, asset["source_key"], "video/mp4"))

    mezzanine_dir = root / "film" / "mezzanine"
    mezzanine_playlist = mezzanine_dir / "master.m3u8"
    film_mezzanine = None
    duration_sec = 0.0
    if mezzanine_playlist.exists() and args.ffprobe:
        duration_sec = probe_video(mezzanine_playlist, args.ffprobe)["duration_sec"]
        film_mezzanine = {
            "id": "mezzanine-trailer-v1",
            "source_type": "film_mezzanine",
            "playlist_key": MEZZANINE_PLAYLIST,
            "duration_sec": duration_sec,
            "fps": 24,
            "resolution": "1080p",
            "metadata": {
                "ingested_at": now_iso,
                "created_at": now_iso,
                "enrichment_pass": 1,
                "director": DIRECTOR,
            },
        }
        for f in sorted(mezzanine_dir.iterdir()):
            if f.name == ".gitkeep":
                continue
            rel = f"fan/film/mezzanine/{f.name}"
            uploads.append((f, rel, mime_for(f.suffix.lower())))

    detected = load_detected_scenes(root)
    scenes = detected if detected is not None else stub_scenes(duration_sec)

    scenes_path = root / "film" / "scenes.json"
    if scenes_path.exists():
        uploads.append((scenes_path, "fan/film/scenes.json", "application/json"))
    scene_manifest = root / "_build" / "scene-upload-manifest.json"
    if scene_manifest.exists():
        for entry in json.loads(scene_manifest.read_text(encoding="utf-8")):
            key = entry["key"]
            if key == "fan/film/scenes.json":
                continue
            uploads.append((Path(entry["file"]), key, entry.get("content_type", "image/webp")))

    catalog = {
        "version": "1",
        "updatedAt": now_iso,
        "assets": {
            "stills": stills,
            "onesheets": onesheets,
            "trailers": trailers,
            "scenes": scenes,
            "film": {"mezzanine": film_mezzanine, "full": None},
        },
        "presets": build_presets(stills, onesheets, scenes),
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")

    manifest = root / "_build" / "upload-manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps([{"file": str(p), "key": k, "content_type": ct} for p, k, ct in uploads], indent=2) + "\n",
        encoding="utf-8",
    )

    print(json.dumps({"assets": len(uploads), "stills": len(stills), "onesheets": len(onesheets), "scenes": len(scenes), "out": str(out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())