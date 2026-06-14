#!/usr/bin/env python3
"""S3-native aggressive scene detect for PR-11i Fargate task."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
from PIL import Image
from scenedetect import ContentDetector, detect

DIRECTOR = "Montgomery Markland"
MEZZANINE_PLAYLIST = "fan/film/mezzanine/master.m3u8"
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


def merge_short(pairs: list[tuple[float, float]], min_dur: float) -> list[tuple[float, float]]:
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


def split_long(pairs: list[tuple[float, float]], max_dur: float) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for start, end in pairs:
        cursor = start
        while cursor < end:
            chunk_end = min(cursor + max_dur, end)
            if chunk_end - cursor >= MIN_SCENE_SEC:
                out.append((cursor, chunk_end))
            cursor = chunk_end
    return out


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
        text=True,
    )
    return float(json.loads(raw).get("format", {}).get("duration") or 0)


def extract_thumb(video: Path, at_sec: float, out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{at_sec:.3f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(frame)],
            check=True,
            capture_output=True,
        )
        with Image.open(frame) as im:
            im.convert("RGB").thumbnail((THUMB_WIDTH, THUMB_WIDTH), Image.Resampling.LANCZOS)
            im.save(out, "WEBP", quality=82, method=6)


def main() -> int:
    bucket = os.environ["SOURCE_S3_BUCKET"]
    source_key = os.environ["SOURCE_S3_KEY"]
    scenes_key = os.environ.get("SCENES_S3_KEY", "fan/film/scenes.json")
    threshold = float(os.environ.get("DETECT_THRESHOLD", "15"))
    thumb_prefix = os.environ.get("THUMB_PREFIX", "fan/thumbs/")

    s3 = boto3.client("s3")
    with tempfile.TemporaryDirectory() as tmp:
        local_video = Path(tmp) / Path(source_key).name
        print(f"Downloading s3://{bucket}/{source_key}")
        s3.download_file(bucket, source_key, str(local_video))

        scene_list = detect(str(local_video), ContentDetector(threshold=threshold, min_scene_len=12))
        pairs = [(a.get_seconds(), b.get_seconds()) for a, b in scene_list]
        pairs = merge_short(pairs, MIN_SCENE_SEC)
        pairs = split_long(pairs, MAX_SCENE_SEC)
        duration = probe_duration(local_video)
        if pairs and pairs[-1][1] < duration - 0.5:
            pairs.append((pairs[-1][1], duration))

        detected_at = iso_utc()
        api_scenes = []
        catalog_scenes = []
        for idx, (start, end) in enumerate(pairs, start=1):
            dur = round(end - start, 3)
            scene_id = f"scene-{idx:03d}"
            title = f"Scene {idx:03d}"
            thumb_key = f"{thumb_prefix}{scene_id}.webp"
            thumb_local = Path(tmp) / f"{scene_id}.webp"
            extract_thumb(local_video, start + dur / 2, thumb_local)
            s3.upload_file(str(thumb_local), bucket, thumb_key, ExtraArgs={"ContentType": "image/webp"})

            api_scenes.append(
                {
                    "id": scene_id,
                    "title": title,
                    "description": f"Auto-detected beat {idx} (aggressive/cloud).",
                    "start_tc": fmt_tc(start),
                    "end_tc": fmt_tc(end),
                    "duration_sec": dur,
                    "spoiler_tier": 0,
                    "is_spoiler": False,
                    "slice_mode": "mezzanine",
                    "mezzanine_playlist": MEZZANINE_PLAYLIST,
                    "thumb_key": thumb_key,
                    "detect_confidence": "draft",
                }
            )
            catalog_scenes.append(
                {
                    "id": scene_id,
                    "title": title,
                    "source_type": "scene",
                    "slice_mode": "mezzanine",
                    "start_tc": fmt_tc(start),
                    "end_tc": fmt_tc(end),
                    "duration_sec": dur,
                    "spoiler_tier": 0,
                    "is_spoiler": False,
                    "thumb_key": thumb_key,
                    "mezzanine_playlist": MEZZANINE_PLAYLIST,
                    "metadata": {
                        "ingested_at": detected_at,
                        "created_at": detected_at,
                        "suggested_title": title,
                        "director": DIRECTOR,
                        "tags": ["scene", "auto-detect", "aggressive", "cloud"],
                        "enrichment_pass": 2,
                        "detect_mode": "aggressive",
                        "detect_threshold": threshold,
                    },
                    "ops": {"pinned_as_preset_scene": idx == 1, "sort_order": idx, "needs_review": True},
                }
            )

        scenes_doc = {
            "version": "1",
            "detectedAt": detected_at,
            "detectMode": "aggressive",
            "detectThreshold": threshold,
            "source_video": source_key,
            "mezzanine_playlist": MEZZANINE_PLAYLIST,
            "duration_sec": round(duration, 3),
            "scene_count": len(api_scenes),
            "scenes": api_scenes,
        }
        scenes_body = json.dumps(scenes_doc, indent=2) + "\n"
        s3.put_object(Bucket=bucket, Key=scenes_key, Body=scenes_body.encode(), ContentType="application/json")
        s3.put_object(
            Bucket=bucket,
            Key="fan/_build/catalog-scenes.json",
            Body=(json.dumps(catalog_scenes, indent=2) + "\n").encode(),
            ContentType="application/json",
        )

    print(json.dumps({"scenes": len(api_scenes), "scenes_key": scenes_key, "duration_sec": round(duration, 3)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())