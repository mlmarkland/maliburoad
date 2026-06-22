"""Tier B/C/D synthetic batch runner (PR-CR-2/CR-3) — Grok img2img scaffolding, dry-run default."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from app.config import settings
from app.gen.clients.common import presign_creative_source
from app.ops.catalog import load_mutable_catalog, publish_catalog
from app.ops.character_ref_pipeline import assign_synthetic_view, synthetic_jobs_for_tier
from app.ops.character_ref_types import SYNTHETIC_TIERS
from app.ops.characters import _find_character, generate_synthetics


def run_synthetic_tier(
    character_id: str,
    *,
    tier: str = "B",
    dry_run: bool = True,
    poll_timeout_sec: int = 120,
) -> dict[str, Any]:
    tier = tier.upper()
    if tier not in SYNTHETIC_TIERS:
        raise ValueError(f"Unsupported synthetic tier: {tier}")
    catalog = load_mutable_catalog()
    character = _find_character(catalog, character_id)
    if not character:
        raise ValueError(f"Unknown character: {character_id}")

    queued = [v for v in character.get("views") or [] if v.get("tier") == tier and v.get("status") == "synthetic_pending"]
    if not queued:
        generate_synthetics(character_id, tier=tier)
        catalog = load_mutable_catalog()
        character = _find_character(catalog, character_id)
        if not character:
            raise ValueError(f"Unknown character after queue: {character_id}")

    jobs = synthetic_jobs_for_tier(character, tier, presign_fn=presign_creative_source)
    completed: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for job in jobs:
        if dry_run:
            skipped.append({**job, "mode": "dry_run"})
            continue
        if not job.get("anchor_image_url"):
            skipped.append({**job, "error": "missing anchor_image_url"})
            continue
        try:
            output = _execute_grok_image_edit(
                image_url=job["anchor_image_url"],
                prompt=job["prompt"],
                poll_timeout_sec=poll_timeout_sec,
            )
        except ValueError as exc:
            skipped.append({**job, "error": str(exc)})
            continue

        assign_synthetic_view(
            character,
            slot_id=job["slot_id"],
            source_key=job["output_source_key"],
            lens_class=job.get("lens_class"),
            derived_from_slot_id=job.get("derived_from_slot_id"),
        )
        _upload_synthetic_jpeg(job["output_source_key"], output["jpeg_bytes"])
        completed.append({**job, "request_id": output.get("request_id")})

    if completed and not dry_run:
        publish_catalog(catalog)

    return {
        "character_id": character_id,
        "tier": tier,
        "dry_run": dry_run,
        "jobs_planned": len(jobs),
        "jobs_completed": len(completed),
        "jobs_skipped": len(skipped),
        "completed": completed,
        "skipped": skipped if dry_run else [row for row in skipped if row.get("error")],
    }


def _execute_grok_image_edit(*, image_url: str, prompt: str, poll_timeout_sec: int) -> dict[str, Any]:
    import httpx

    from app.gen.clients.grok_imagine import fetch_grok_image, parse_grok_image_result, submit_grok_image_edit

    request_id = submit_grok_image_edit(image_url=image_url, prompt=prompt)
    deadline = time.time() + poll_timeout_sec
    while time.time() < deadline:
        data = fetch_grok_image(request_id)
        status = (data.get("status") or "").lower()
        if status in {"completed", "done", "succeeded", "success"}:
            image_result_url = parse_grok_image_result(data)
            if not image_result_url:
                raise ValueError("Grok image completed without URL")
            with httpx.Client(timeout=60.0) as client:
                response = client.get(image_result_url)
                response.raise_for_status()
                return {"request_id": request_id, "jpeg_bytes": response.content}
        if status in {"failed", "error"}:
            raise ValueError(f"Grok image job failed: {data}")
        time.sleep(2.0)
    raise ValueError(f"Grok image job timed out after {poll_timeout_sec}s")


def _upload_synthetic_jpeg(source_key: str, jpeg_bytes: bytes) -> None:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate tier B/C/D synthetic character refs from Tier A anchors (dry-run default)"
    )
    parser.add_argument("--character", required=True)
    parser.add_argument("--tier", default="B", choices=sorted(SYNTHETIC_TIERS))
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--execute", action="store_true", help="Call Grok img2img and upload results")
    args = parser.parse_args(argv)
    dry_run = not args.execute
    try:
        result = run_synthetic_tier(args.character, tier=args.tier.upper(), dry_run=dry_run)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())