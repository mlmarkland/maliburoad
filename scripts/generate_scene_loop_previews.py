#!/usr/bin/env python3
"""Backfill fan/loops/*.webm scene loop previews for Scene Scout (PR-SS-LOOP-1)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATHS = (
    REPO_ROOT / "services" / "api" / "data" / "fan-catalog.json",
    REPO_ROOT / "hub" / "data" / "fan-catalog.json",
)
LOOP_PREFIX = "fan/loops/"
MAX_LOOP_SEC = 15.0


def load_catalog(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_catalog(path: Path, catalog: dict) -> None:
    path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def ffmpeg_bin(repo_root: Path) -> str | None:
    bundled = repo_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.exists():
        return str(bundled)
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return "ffmpeg"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def scene_loop_from_mezzanine(
    *,
    mezzanine_mp4: Path,
    start_tc: str,
    duration_sec: float,
    out_path: Path,
    ffmpeg: str,
) -> bool:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    duration = min(max(duration_sec, 0.5), MAX_LOOP_SEC)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        start_tc,
        "-i",
        str(mezzanine_mp4),
        "-t",
        f"{duration:.3f}",
        "-vf",
        "scale=320:-2:flags=fast_bilinear,fps=8,format=yuv420p",
        "-an",
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "42",
        "-b:v",
        "0",
        "-y",
        str(out_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return out_path.exists() and out_path.stat().st_size >= 2048


def patch_catalog_loops(catalog: dict) -> int:
    patched = 0
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        scene_id = scene.get("id")
        if not scene_id:
            continue
        key = f"{LOOP_PREFIX}{scene_id}.webm"
        if scene.get("loop_preview_key") != key:
            scene["loop_preview_key"] = key
            patched += 1
    return patched


def generate_loops(
    *,
    catalog_path: Path,
    source_dir: Path,
    loop_dir: Path,
    force: bool,
    patch_only: bool,
) -> tuple[int, int, list[str]]:
    catalog = load_catalog(catalog_path)
    created = 0
    skipped = 0
    missing: list[str] = []

    if patch_only:
        patched = patch_catalog_loops(catalog)
        save_catalog(catalog_path, catalog)
        print(f"Catalog patched: {patched} loop_preview_key entries")
        return 0, 0, []

    mezzanine_mp4 = source_dir / "film" / "source" / "MalibuRoad_MotionPicture.mp4"
    ffmpeg = ffmpeg_bin(REPO_ROOT)
    if not ffmpeg or not mezzanine_mp4.exists():
        raise SystemExit("ffmpeg and mezzanine MP4 required (fan-ingest/film/source/)")

    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        scene_id = scene.get("id")
        start_tc = scene.get("start_tc")
        duration_sec = float(scene.get("duration_sec") or 0)
        if not scene_id or not start_tc or duration_sec <= 0:
            missing.append(f"{scene_id or '?'}: missing start_tc/duration_sec")
            continue
        out_path = loop_dir / f"{scene_id}.webm"
        if out_path.exists() and not force and out_path.stat().st_size >= 2048:
            skipped += 1
            continue
        if scene_loop_from_mezzanine(
            mezzanine_mp4=mezzanine_mp4,
            start_tc=start_tc,
            duration_sec=duration_sec,
            out_path=out_path,
            ffmpeg=ffmpeg,
        ):
            created += 1
        else:
            missing.append(f"{scene_id}: ffmpeg loop encode failed")

    patched = patch_catalog_loops(catalog)
    save_catalog(catalog_path, catalog)
    print(f"Catalog patched: {patched} loop_preview_key entries")
    return created, skipped, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate scene loop preview WebMs")
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATHS[0])
    parser.add_argument("--source-dir", type=Path, default=REPO_ROOT / "fan-ingest")
    parser.add_argument("--loop-dir", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--patch-catalog-only", action="store_true")
    args = parser.parse_args()
    loop_dir = args.loop_dir or (args.source_dir / "loops")
    loop_dir.mkdir(parents=True, exist_ok=True)
    created, skipped, missing = generate_loops(
        catalog_path=args.catalog,
        source_dir=args.source_dir,
        loop_dir=loop_dir,
        force=args.force,
        patch_only=args.patch_catalog_only,
    )
    print(f"Loops created: {created}")
    print(f"Loops skipped: {skipped}")
    for line in missing[:20]:
        print(f"  - {line}")
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())