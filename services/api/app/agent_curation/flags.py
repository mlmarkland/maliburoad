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
    "run_character_refs": True,
    "character_ref_web_images": True,
    "character_ref_tier_b": True,
    "character_ref_samples": 3,
    "character_ref_targets": [
        "Raymond Forrester",
        "Sally Dorsey",
        "Dorothy Crowder",
        "Hugo Von Brandt",
    ],
    # AC identity expand (face-crop singles + distinction pairs; local char-ref-preview)
    "run_identity_expand": True,
    "identity_expand_threshold": 96.0,
    "identity_expand_soft_max": 24,
    "identity_expand_film_samples": 280,
    "identity_expand_scan_film": True,
    "identity_expand_scan_thumbs": True,
    "identity_expand_reset_collection": False,
    "identity_web_bootstrap": False,  # never auto web-seed obscure cast
    "identity_chunk_samples": 8,  # Lambda film chunk size
    # null = all cast-bible characters that have ≥1 local seed
    "identity_expand_slugs": None,
    # Scene tag enrich (cast names from bible/face/neighbor; Track E)
    "run_scene_tag_enrich": True,
    "scene_tag_max_chars": 6,
    "scene_tag_face_threshold": 96.0,
    "scene_tag_use_face_match": True,
    "scene_tag_use_voice_match": True,  # off-screen speech = in scene (needs voice_by_scene data)
    "scene_tag_voice_activity_path": (
        "s3://maliburoad-creatives-source-371397508650/fan/agent-curation/voice-by-scene.json"
    ),
    "scene_tag_seed_faces_from_evidence": True,  # Lambda-safe; skip per-scene Rekognition
    "scene_tag_replace_agent": True,
    "scene_tag_use_bible_mention": True,
    "scene_tag_use_neighbor": False,
    "scene_tag_use_continuity": True,
    "scene_tag_continuity_gap_sec": 18.0,
    "scene_tag_overwrite_stubs": True,
    "scene_tag_respect_ops_manual": True,
    "scene_tag_fill_metadata": True,
    # ASR / Transcribe diarization (P2 face-voice plane; off until audio + IAM ready)
    "run_asr_diarize": False,
    "asr_audio_key": "fan/audio/malibu-feature.wav",
    # Voice enroll / SageMaker ECAPA (P3; off until endpoint + audio ready)
    "run_voice_enroll": False,
    "voice_embed_endpoint": "",
    # C: automatic AVN voice identity after ingest / full_curation (off by default)
    "run_avn_voice_identity_on_ingest": False,
    "publish_s3": True,
    "rebuild_hub": False,
    "note": "Cast bible SSOT. Identity: face-crop ≥96%, film-only secondary, web_bootstrap OFF. Kill via AGENT_CURATION_AUTOPUBLISH=0.",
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
