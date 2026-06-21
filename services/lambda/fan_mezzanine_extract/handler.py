"""Lambda handler for fan mezzanine FFmpeg extract (PR-10d)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Handler zip includes app/ at task root (see deploy-aws.ps1).
sys.path.insert(0, "/var/task")
sys.path.insert(0, str(Path(__file__).resolve().parent))


def handler(event, context):
    from app.config import settings
    from app.fan.mezzanine_extract import process_mezzanine_extract_job

    if event.get("creative_source_bucket"):
        settings.creative_source_bucket = event["creative_source_bucket"]
    if event.get("fan_derived_bucket"):
        settings.fan_derived_bucket = event["fan_derived_bucket"]
    if event.get("aws_region"):
        settings.aws_region = event["aws_region"]
    if event.get("mezzanine_source_key"):
        settings.mezzanine_source_key = event["mezzanine_source_key"]

    os.environ.setdefault("FFMPEG_PATH", "/var/task/bin/ffmpeg")

    try:
        if event.get("extract_kind") == "preview":
            from app.fan.preview_clip import process_preview_extract_job

            result = process_preview_extract_job(dict(event))
        else:
            result = process_mezzanine_extract_job(dict(event))
            result = {
                "output_key": result["outputs"][0],
                "output_type": result.get("output_type", "video"),
                "message": result.get("message"),
            }
        return {
            "output_key": result["output_key"],
            "output_type": result.get("output_type", "video"),
            "message": result.get("message"),
        }
    except Exception as exc:
        return {"error": str(exc)}