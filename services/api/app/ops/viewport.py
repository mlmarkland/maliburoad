"""Director viewport — scrub film source, mark heroes, capture character anchors (PR-OPS-VIEWPORT)."""

from __future__ import annotations

import io
import re
import subprocess
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.browse import enrich_catalog_browse
from app.fan.mezzanine_extract import _mezzanine_source_key, _presigned_source_url, resolve_ffmpeg
from app.fan.mezzanine_pointer import active_playlist_key, load_active_mezzanine_pointer
from app.fan.timecode import format_tc, parse_tc, validate_fan_slice
from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.catalog import ops_film_structure
from app.ops.characters import (
    _anchor_source_key,
    _find_character,
    load_character_taxonomy,
    patch_character,
)
from app.ops.hero import _apply_hero_stub, _hero_scenes, hero_summary

DEFAULT_HERO_PAD_SEC = 3.0
MAX_HERO_SLICE_SEC = 60.0
SCENE_ID_RE = re.compile(r"^scene-(\d+)$")


def _put_creative_object(key: str, body: bytes, content_type: str) -> None:
    if not settings.creative_source_bucket:
        raise ValueError("Creative source bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    client.put_object(
        Bucket=settings.creative_source_bucket,
        Key=key,
        Body=body,
        ContentType=content_type,
    )


def _presign_get(key: str, *, expires_in: int = 3600) -> str:
    return _presigned_source_url(key)


def _film_mezzanine(catalog: dict[str, Any]) -> dict[str, Any]:
    return ((catalog.get("assets") or {}).get("film") or {}).get("mezzanine") or {}


def _scene_markers(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """Lightweight scene index for playhead → scene resolution in the viewport."""
    markers: list[dict[str, Any]] = []
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        start_tc = scene.get("start_tc")
        end_tc = scene.get("end_tc")
        if not start_tc or not end_tc:
            continue
        try:
            start_sec = parse_tc(start_tc)
            end_sec = parse_tc(end_tc)
        except ValueError:
            continue
        browse = scene.get("browse") or {}
        markers.append(
            {
                "id": scene.get("id"),
                "title": scene.get("title"),
                "start_tc": start_tc,
                "end_tc": end_tc,
                "start_sec": round(start_sec, 3),
                "end_sec": round(end_sec, 3),
                "hero_scene": bool((scene.get("ops") or {}).get("hero_scene")),
                "era_label": browse.get("era_label"),
                "segment_label": browse.get("segment_label"),
            }
        )
    markers.sort(key=lambda m: m["start_sec"])
    return markers


def _hero_markers(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    markers = []
    for scene in _hero_scenes(catalog):
        markers.append(
            {
                "id": scene.get("id"),
                "title": scene.get("title"),
                "start_tc": scene.get("start_tc"),
                "end_tc": scene.get("end_tc"),
                "duration_sec": scene.get("duration_sec"),
                "needs_review": (scene.get("ops") or {}).get("needs_review"),
                "hero_rank": (scene.get("ops") or {}).get("hero_rank"),
            }
        )
    return markers


def _tier_a_slots(taxonomy: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"slot_id": s["slot_id"], "label": s.get("label"), "tier": s.get("tier")}
        for s in taxonomy.get("slots") or []
        if s.get("tier") == "A"
    ]


def viewport_playback() -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    mezzanine = _film_mezzanine(catalog)
    pointer = load_active_mezzanine_pointer()
    playlist_key = active_playlist_key(pointer) or mezzanine.get("playlist_key")
    source_key = _mezzanine_source_key()
    film = ops_film_structure()
    taxonomy = load_character_taxonomy()
    from app.ops.characters import _characters

    characters = []
    for character in _characters(catalog):
        characters.append(
            {
                "id": character.get("id"),
                "display_name": character.get("display_name"),
                "actor_name": character.get("actor_name"),
                "status": character.get("status"),
            }
        )
    scene_markers = _scene_markers(catalog)
    return {
        "playback_url": _presign_get(source_key),
        "source_key": source_key,
        "playlist_key": playlist_key,
        "active_profile": (pointer or {}).get("active_profile") or mezzanine.get("active_profile"),
        "duration_sec": film["duration_sec"],
        "duration_tc": film["duration_tc"],
        "fps": mezzanine.get("fps"),
        "resolution": mezzanine.get("resolution"),
        "hero_markers": _hero_markers(catalog),
        "scene_markers": scene_markers,
        "scene_count": len(scene_markers),
        "characters": characters,
        "tier_a_slots": _tier_a_slots(taxonomy),
        "default_hero_pad_sec": DEFAULT_HERO_PAD_SEC,
    }


def _scene_at_timecode(catalog: dict[str, Any], timecode: str) -> dict[str, Any] | None:
    pos = parse_tc(timecode)
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        start = scene.get("start_tc")
        end = scene.get("end_tc")
        if not start or not end:
            continue
        try:
            if parse_tc(start) <= pos < parse_tc(end):
                return scene
        except ValueError:
            continue
    return None


def _next_director_scene_id(catalog: dict[str, Any]) -> str:
    max_num = 0
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        match = SCENE_ID_RE.match(scene.get("id") or "")
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"scene-{max_num + 1:03d}"


def _default_hero_slice(timecode: str, *, film_duration_sec: float) -> dict[str, str | float]:
    center = parse_tc(timecode)
    start = max(0.0, center - DEFAULT_HERO_PAD_SEC)
    end = min(film_duration_sec, center + DEFAULT_HERO_PAD_SEC)
    if end - start < 1.0:
        end = min(film_duration_sec, start + 1.0)
    return validate_fan_slice(
        format_tc(start),
        format_tc(end),
        film_duration_sec=film_duration_sec,
        max_slice_sec=MAX_HERO_SLICE_SEC,
    )


def mark_hero_at_playhead(
    *,
    timecode: str,
    start_tc: str | None = None,
    end_tc: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_mutable_catalog())
    film = ops_film_structure()
    duration_sec = float(film["duration_sec"])

    if start_tc and end_tc:
        slice_info = validate_fan_slice(
            start_tc,
            end_tc,
            film_duration_sec=duration_sec,
            max_slice_sec=MAX_HERO_SLICE_SEC,
        )
    else:
        slice_info = _default_hero_slice(timecode, film_duration_sec=duration_sec)

    existing = _scene_at_timecode(catalog, timecode)
    scenes = (catalog.setdefault("assets", {})).setdefault("scenes", [])
    heroes = _hero_scenes(catalog)
    existing_is_hero = bool(existing and (existing.get("ops") or {}).get("hero_scene"))
    next_rank = max(((s.get("ops") or {}).get("hero_rank") or 0) for s in heroes) + 1 if heroes else 1

    if existing:
        asset = existing
        for index, scene in enumerate(scenes):
            if scene.get("id") == asset.get("id"):
                asset = scenes[index]
                break
        asset["start_tc"] = slice_info["start_tc"]
        asset["end_tc"] = slice_info["end_tc"]
        asset["duration_sec"] = slice_info["duration_sec"]
        asset.setdefault("metadata", {})
        asset["metadata"]["start_tc"] = slice_info["start_tc"]
        asset["metadata"]["end_tc"] = slice_info["end_tc"]
        asset["metadata"]["duration_sec"] = slice_info["duration_sec"]
        asset["metadata"]["enrichment_source"] = "ops_viewport"
        if title:
            asset["title"] = title.strip()
    else:
        scene_id = _next_director_scene_id(catalog)
        pointer = load_active_mezzanine_pointer()
        playlist = active_playlist_key(pointer) or _film_mezzanine(catalog).get("playlist_key")
        asset = {
            "id": scene_id,
            "title": (title or f"Director pick · {slice_info['start_tc']}").strip(),
            "source_type": "scene",
            "slice_mode": "mezzanine",
            "start_tc": slice_info["start_tc"],
            "end_tc": slice_info["end_tc"],
            "duration_sec": slice_info["duration_sec"],
            "spoiler_tier": 0,
            "is_spoiler": False,
            "thumb_key": f"fan/thumbs/{scene_id}.webp",
            "mezzanine_playlist": playlist,
            "metadata": {
                "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "director": "Montgomery Markland",
                "enrichment_source": "ops_viewport",
                "start_tc": slice_info["start_tc"],
                "end_tc": slice_info["end_tc"],
                "duration_sec": slice_info["duration_sec"],
                "characters": [],
                "mood_tags": [],
                "locations": [],
            },
            "ops": {},
        }
        scenes.append(asset)

    rank = (asset.get("ops") or {}).get("hero_rank") if existing_is_hero else next_rank
    _apply_hero_stub(asset, rank=rank or next_rank)
    catalog = enrich_catalog_browse(catalog)
    published = publish_catalog(catalog)
    updated = next(
        s for s in (published.get("assets") or {}).get("scenes") or [] if s.get("id") == asset["id"]
    )
    return {
        "asset": deepcopy(updated),
        "created": not bool(existing),
        "summary": hero_summary(published),
        "updatedAt": published["updatedAt"],
    }


def _run_ffmpeg_frame_jpeg(
    *,
    input_url: str,
    start_sec: float,
    output_path: Path,
    ffmpeg_bin: str,
) -> None:
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        input_url,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        "-y",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "ffmpeg frame extract failed").strip()
        raise ValueError(f"FFmpeg frame extract failed: {detail[:500]}")


def _stub_frame_jpeg() -> bytes:
    from PIL import Image

    image = Image.new("RGB", (640, 360), color=(24, 12, 36))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def capture_frame_at_timecode(
    *,
    timecode: str,
    character_id: str,
    slot_id: str,
    lens_class: str | None = None,
) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")

    taxonomy = load_character_taxonomy()
    slot = next((s for s in taxonomy.get("slots") or [] if s.get("slot_id") == slot_id), None)
    if not slot:
        raise ValueError(f"Unknown slot_id: {slot_id}")

    start_sec = parse_tc(timecode)
    source_key = _mezzanine_source_key()
    anchor_key = _anchor_source_key(character_id, slot_id, lens_class)
    input_url = _presigned_source_url(source_key)

    ffmpeg_bin = resolve_ffmpeg()
    if ffmpeg_bin:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "frame.jpg"
            _run_ffmpeg_frame_jpeg(
                input_url=input_url,
                start_sec=start_sec,
                output_path=out_path,
                ffmpeg_bin=ffmpeg_bin,
            )
            jpeg_bytes = out_path.read_bytes()
    else:
        jpeg_bytes = _stub_frame_jpeg()

    _put_creative_object(anchor_key, jpeg_bytes, "image/jpeg")

    scene = _scene_at_timecode(catalog, timecode)
    sheet = patch_character(
        character_id,
        {
            "action": "assign_anchor",
            "slot_id": slot_id,
            "lens_class": lens_class,
            "source_key": anchor_key,
            "scene_id": scene.get("id") if scene else None,
            "timecode": format_tc(start_sec),
            "source": "frame",
        },
    )
    return {
        "source_key": anchor_key,
        "preview_url": _presign_get(anchor_key),
        "timecode": format_tc(start_sec),
        "character_id": character_id,
        "slot_id": slot_id,
        "lens_class": lens_class,
        "sheet": sheet,
        "ffmpeg": bool(ffmpeg_bin),
    }