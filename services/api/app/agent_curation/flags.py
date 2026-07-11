from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from app.agent_curation.paths import flags_path, in_lambda

logger = logging.getLogger(__name__)

_DEFAULTS: dict[str, Any] = {
    "autopublish": True,
    "confidence_threshold": 0.55,
    "seo_threshold": 0.5,
    "max_heroes": 40,
    "run_caption_seo": True,
    "run_chop_rank": True,
    "run_characters": True,
    "run_scorecard_loop": True,
    "use_grok": True,
    "use_rekognition": True,
    "use_rekognition_collection": True,
    "virtual_refs": False,
    "max_virtual_refs": 0,
    "publish_s3": True,
    "rebuild_hub": False,
    "note": "Set autopublish false or AGENT_CURATION_AUTOPUBLISH=0 to freeze. Grok 4.5 + Rekognition on by default.",
}

_S3_FLAGS_BUCKET = os.environ.get(
    "AGENT_CURATION_FLAGS_BUCKET", "maliburoad-creatives-source-371397508650"
)
_S3_FLAGS_KEY = os.environ.get("AGENT_CURATION_FLAGS_KEY", "fan/agent-curation/flags.json")


def _load_s3_flags() -> dict[str, Any]:
    try:
        import boto3

        raw = (
            boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))
            .get_object(Bucket=_S3_FLAGS_BUCKET, Key=_S3_FLAGS_KEY)["Body"]
            .read()
            .decode("utf-8")
        )
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_flags() -> dict[str, Any]:
    env = (os.environ.get("AGENT_CURATION_AUTOPUBLISH") or "").strip().lower()
    flags: dict[str, Any] = dict(_DEFAULTS)
    path = flags_path()
    if path and path.exists():
        try:
            flags.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    elif in_lambda():
        # Kill-switch / overrides live on S3 for Lambda runners
        remote = _load_s3_flags()
        if remote:
            flags.update(remote)
    if env in {"0", "false", "no", "off"}:
        flags["autopublish"] = False
    if env in {"1", "true", "yes", "on"}:
        flags["autopublish"] = True
    return flags


def write_default_flags() -> Path | None:
    """Seed local flags file when running from a checkout. No-op on Lambda."""
    path = flags_path()
    if path is None:
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(json.dumps(_DEFAULTS, indent=2) + "\n", encoding="utf-8")
        return path
    except OSError as exc:
        logger.warning("Could not write default flags: %s", exc)
        return None
