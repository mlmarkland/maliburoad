#!/usr/bin/env python3
"""Backfill fan/thumbs/*.webp for catalog assets (PR-11e)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from fan_catalog_build import make_thumb  # noqa: E402

IMAGE_COLLECTIONS = ("stills", "onesheets")
CATALOG_PATHS = (
    REPO_ROOT / "services" / "api" / "data" / "fan-catalog.json",
    REPO_ROOT / "hub" / "data" / "fan-catalog.json",
)


def load_catalog(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def local_source_path(source_dir: Path, source_key: str) -> Path | None:
    if not source_key or not source_key.startswith("fan/"):
        return None
    rel = source_key[len("fan/") :]
    candidate = source_dir / rel
    return candidate if candidate.exists() else None


def ffmpeg_bin(repo_root: Path) -> str | None:
    bundled = repo_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.exists():
        return str(bundled)
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return "ffmpeg"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def scene_thumb_from_mezzanine(
    *,
    mezzanine_mp4: Path,
    start_tc: str,
    out_path: Path,
    ffmpeg: str,
) -> bool:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        start_tc,
        "-i",
        str(mezzanine_mp4),
        "-frames:v",
        "1",
        "-q:v",
        "3",
        "-y",
        str(out_path.with_suffix(".jpg")),
    ]
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError:
        return False
    with out_path.with_suffix(".jpg").open("rb") as handle:
        from PIL import Image

        with Image.open(handle) as im:
            im = im.convert("RGB")
            im.thumbnail((400, 400), Image.Resampling.LANCZOS)
            im.save(out_path, "WEBP", quality=82, method=6)
    out_path.with_suffix(".jpg").unlink(missing_ok=True)
    return True


def iter_assets(catalog: dict):
    assets = catalog.get("assets") or {}
    for collection in (*IMAGE_COLLECTIONS, "scenes", "trailers"):
        for asset in assets.get(collection, []):
            yield collection, asset


def generate_thumbs(
    *,
    catalog_path: Path,
    source_dir: Path,
    thumb_dir: Path,
    force: bool,
    scenes: bool,
) -> tuple[int, int, list[str]]:
    catalog = load_catalog(catalog_path)
    created = 0
    skipped = 0
    missing: list[str] = []

    mezzanine_mp4 = source_dir / "film" / "source" / "MalibuRoad_MotionPicture.mp4"
    if not mezzanine_mp4.exists():
        alt = source_dir / "film" / "MalibuRoad_MotionPicture.mp4"
        mezzanine_mp4 = alt if alt.exists() else mezzanine_mp4
    ffmpeg = ffmpeg_bin(REPO_ROOT) if scenes else None

    for collection, asset in iter_assets(catalog):
        thumb_key = asset.get("thumb_key")
        if not thumb_key:
            continue
        thumb_name = Path(thumb_key).name
        out_path = thumb_dir / thumb_name
        if out_path.exists() and not force:
            skipped += 1
            continue

        if collection in IMAGE_COLLECTIONS:
            src = local_source_path(source_dir, asset.get("source_key", ""))
            if not src:
                missing.append(f"{asset['id']}: source file missing ({asset.get('source_key')})")
                continue
            make_thumb(src, thumb_dir, Path(thumb_name).stem)
            created += 1
            continue

        if collection in {"scenes", "trailers"} and scenes:
            if not ffmpeg or not mezzanine_mp4.exists():
                missing.append(f"{asset['id']}: mezzanine source required for scene thumb")
                continue
            start_tc = asset.get("start_tc")
            if not start_tc:
                missing.append(f"{asset['id']}: missing start_tc")
                continue
            if scene_thumb_from_mezzanine(
                mezzanine_mp4=mezzanine_mp4,
                start_tc=start_tc,
                out_path=out_path,
                ffmpeg=ffmpeg,
            ):
                created += 1
            else:
                missing.append(f"{asset['id']}: ffmpeg frame extract failed")
            continue

        if not out_path.exists():
            missing.append(f"{asset['id']}: thumb missing (use scene-detect or --scenes with mezzanine)")

    return created, skipped, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate fan catalog WebP thumbs")
    parser.add_argument(
        "--catalog",
        type=Path,
        default=CATALOG_PATHS[0],
        help="Path to fan-catalog.json",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=REPO_ROOT / "fan-ingest",
        help="Local fan-ingest staging directory",
    )
    parser.add_argument(
        "--thumb-dir",
        type=Path,
        default=None,
        help="Output thumb directory (default: <source-dir>/thumbs)",
    )
    parser.add_argument("--force", action="store_true", help="Regenerate existing thumbs")
    parser.add_argument(
        "--scenes",
        action="store_true",
        help="Extract scene thumbs from mezzanine MP4 via ffmpeg",
    )
    args = parser.parse_args()

    thumb_dir = args.thumb_dir or (args.source_dir / "thumbs")
    thumb_dir.mkdir(parents=True, exist_ok=True)

    created, skipped, missing = generate_thumbs(
        catalog_path=args.catalog,
        source_dir=args.source_dir,
        thumb_dir=thumb_dir,
        force=args.force,
        scenes=args.scenes,
    )

    print(f"Thumbs created: {created}")
    print(f"Thumbs skipped (existing): {skipped}")
    if missing:
        print(f"Missing / failed: {len(missing)}")
        for line in missing[:20]:
            print(f"  - {line}")
        if len(missing) > 20:
            print(f"  ... and {len(missing) - 20} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())