"""Offline character-ref frame mining runner (PR-CR-2) — FFmpeg extract + heuristic bucket."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from app.config import settings
from app.fan.catalog import get_scene
from app.fan.mezzanine_extract import _mezzanine_source_key, _presigned_source_url, resolve_ffmpeg
from app.fan.timecode import format_tc, parse_tc
from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.character_ref_pipeline import (
    candidate_source_key,
    detect_face_bbox_fallback,
    merge_manifest_stub,
    merge_slot_candidates,
    pipeline_manifest_key,
)
from app.ops.characters import (
    _find_character,
    load_character_taxonomy,
    load_pipeline_manifest,
    save_pipeline_manifest,
)
from app.ops.viewport import _run_ffmpeg_frame_jpeg, _stub_frame_jpeg


def put_candidate_jpeg(source_key: str, jpeg_bytes: bytes, *, dry_run: bool) -> None:
    if dry_run:
        return
    if not settings.creative_source_bucket:
        raise ValueError("creative_source_bucket is not configured")
    import boto3

    client = boto3.client("s3", region_name=settings.aws_region)
    client.put_object(
        Bucket=settings.creative_source_bucket,
        Key=source_key,
        Body=jpeg_bytes,
        ContentType="image/jpeg",
    )


def sample_timecodes_for_scene(scene: dict[str, Any], *, samples: int = 5) -> list[str]:
    start = parse_tc(scene.get("start_tc") or "00:00:00")
    end = parse_tc(scene.get("end_tc") or scene.get("start_tc") or "00:00:06")
    duration = max(1.0, float(end - start))
    if samples <= 1:
        return [format_tc(start + duration / 2)]
    step = duration / (samples + 1)
    return [format_tc(start + step * (index + 1)) for index in range(samples)]


def extract_frame_jpeg(timecode: str, *, ffmpeg_bin: str | None) -> tuple[bytes, bool]:
    start_sec = parse_tc(timecode)
    input_url = _presigned_source_url(_mezzanine_source_key())
    if ffmpeg_bin:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "frame.jpg"
            _run_ffmpeg_frame_jpeg(
                input_url=input_url,
                start_sec=start_sec,
                output_path=out_path,
                ffmpeg_bin=ffmpeg_bin,
            )
            return out_path.read_bytes(), True
    return _stub_frame_jpeg(), False


def mine_character_frames(
    character_id: str,
    *,
    dry_run: bool = True,
    samples_per_scene: int = 5,
    tier: str = "A",
) -> dict[str, Any]:
    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")
    scenes = character.get("source_scenes") or []
    if not scenes:
        raise ValueError("No linked source_scenes — run character-ref-link-scenes first")

    taxonomy = load_character_taxonomy()
    ffmpeg_bin = resolve_ffmpeg()
    mined_frames: list[dict[str, Any]] = []

    for scene_id in scenes:
        scene = get_scene(scene_id)
        if not scene:
            continue
        for timecode in sample_timecodes_for_scene(scene, samples=samples_per_scene):
            jpeg_bytes, used_ffmpeg = extract_frame_jpeg(timecode, ffmpeg_bin=ffmpeg_bin)
            bbox = detect_face_bbox_fallback(1920, 1080)
            try:
                from app.agent_curation.rekognition_faces import detect_faces_bytes

                faces = detect_faces_bytes(jpeg_bytes)
                if faces:
                    top = max(faces, key=lambda f: float(f.get("confidence") or 0))
                    rb = top.get("bbox") or {}
                    # Rekognition returns Left/Top style via our parse as left/top
                    left = float(rb.get("left") if "left" in rb else rb.get("x") or 0)
                    top_y = float(rb.get("top") if "top" in rb else rb.get("y") or 0)
                    width = float(rb.get("width") if "width" in rb else rb.get("w") or 0.22)
                    height = float(rb.get("height") if "height" in rb else rb.get("h") or 0.3)
                    bbox = {
                        "x": left,
                        "y": top_y,
                        "w": width,
                        "h": height,
                        "frame_w": 1920.0,
                        "frame_h": 1080.0,
                        "method": "rekognition",
                        "confidence": top.get("confidence"),
                    }
            except Exception:
                pass
            mined_frames.append(
                {
                    "scene_id": scene_id,
                    "timecode": timecode,
                    "frame_w": 1920,
                    "frame_h": 1080,
                    "framing": "full",
                    "face_bbox": bbox,
                    "ffmpeg": used_ffmpeg,
                    "_jpeg_bytes": jpeg_bytes,
                }
            )

    existing_manifest = load_pipeline_manifest(character_id)
    manifest = merge_manifest_stub(existing_manifest, character)
    prior = (manifest.get("mining") or {}).get("candidates_by_slot") or {}
    candidates_by_slot = merge_slot_candidates(prior, mined_frames, taxonomy, tier=tier)

    upload_count = 0
    for slot_id, candidates in candidates_by_slot.items():
        for cand in candidates:
            scene_id = cand.get("scene_id") or "scene"
            timecode = cand.get("timecode") or "00:00:00"
            source_key = candidate_source_key(character_id, slot_id, scene_id, timecode)
            cand["source_key"] = source_key
            jpeg = cand.pop("_jpeg_bytes", None)
            if jpeg is None:
                frame = next((f for f in mined_frames if f.get("scene_id") == scene_id and f.get("timecode") == timecode), None)
                jpeg = (frame or {}).get("_jpeg_bytes")
            if jpeg:
                put_candidate_jpeg(source_key, jpeg, dry_run=dry_run)
                upload_count += 1

    manifest["mining"] = {
        "last_run": manifest.get("updated_at"),
        "dry_run": dry_run,
        "tier": tier,
        "samples_per_scene": samples_per_scene,
        "candidates_by_slot": candidates_by_slot,
    }
    manifest_key = None if dry_run else save_pipeline_manifest(character, manifest)

    return {
        "character_id": character_id,
        "dry_run": dry_run,
        "scenes_processed": len(scenes),
        "frames_sampled": len(mined_frames),
        "candidates_uploaded": 0 if dry_run else upload_count,
        "slots_with_candidates": len(candidates_by_slot),
        "manifest_key": manifest_key or pipeline_manifest_key(character_id),
        "ffmpeg": bool(ffmpeg_bin),
        "candidates_by_slot": candidates_by_slot,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mine character-ref anchor candidates from linked scenes")
    parser.add_argument("--character", required=True, help="Character id slug")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Plan only (default)")
    parser.add_argument("--execute", action="store_true", help="Upload candidates + save manifest to S3")
    parser.add_argument("--samples", type=int, default=5, help="Frames per linked scene")
    parser.add_argument("--tier", default="A", help="Taxonomy tier to bucket (default A)")
    args = parser.parse_args(argv)
    dry_run = not args.execute
    try:
        result = mine_character_frames(
            args.character,
            dry_run=dry_run,
            samples_per_scene=max(1, args.samples),
            tier=args.tier.upper(),
        )
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps({k: v for k, v in result.items() if k != "candidates_by_slot"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())