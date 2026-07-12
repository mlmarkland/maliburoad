"""Emit Makato AVN evidence edges for Knowledge Galaxy (from live catalog)."""
from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

BUCKET_OPS = os.environ.get(
    "CORPORATE_OPS_BUCKET", "markland-corporate-ops-100002491542"
)
BUCKET_GREEN = os.environ.get(
    "CREATIVE_SOURCE_BUCKET", "maliburoad-creatives-source-371397508650"
)
EDGES_KEY = "ops/avn/edges/malibu_road/latest.jsonl"
# Green spoke path (Lambda can always write here)
EDGES_KEY_GREEN = "fan/agent-curation/avn-edges-malibu-road.jsonl"
SUMMARY_KEY = "ops/avn/LATEST-AVN-GALAXY-EMIT.json"
SUMMARY_KEY_GREEN = "fan/agent-curation/LATEST-AVN-GALAXY-EMIT.json"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(name: str) -> str:
    n = unicodedata.normalize("NFKD", name)
    n = "".join(c for c in n if not unicodedata.combining(c))
    n = n.lower().strip()
    n = re.sub(r"[^a-z0-9]+", "-", n).strip("-")
    return n or "unknown"


def _tc_to_sec(tc: str | None) -> float | None:
    if not tc:
        return None
    parts = str(tc).split(":")
    try:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except (ValueError, IndexError):
        return None


def edges_from_catalog(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    now = _utcnow()
    edges: list[dict[str, Any]] = []
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    for sc in scenes:
        sid = sc.get("id")
        if not sid:
            continue
        md = sc.get("metadata") or {}
        evidence = md.get("character_evidence") or {}
        if not isinstance(evidence, dict):
            continue
        t0 = _tc_to_sec(sc.get("start_tc"))
        try:
            dur = float(sc.get("duration_sec") or 0) or None
        except (TypeError, ValueError):
            dur = None
        t1 = (t0 + dur) if t0 is not None and dur else None
        for name, srcs in evidence.items():
            src_list = srcs if isinstance(srcs, list) else [srcs]
            for mod in src_list:
                if mod not in {
                    "face_match",
                    "voice_match",
                    "continuity_cluster",
                    "bible_mention",
                }:
                    continue
                eid = _slug(str(name))
                edge_id = f"malibu_road|{eid}|{sid}|{mod}|{t0 or 0}"
                edges.append(
                    {
                        "edge_id": edge_id,
                        "tenant_id": "malibu_road",
                        "entity_id": eid,
                        "entity_display": str(name),
                        "segment_id": sid,
                        "segment_kind": "scene",
                        "modality": mod,
                        "score": 0.96
                        if mod == "face_match"
                        else 0.95
                        if mod == "voice_match"
                        else 0.88
                        if mod == "continuity_cluster"
                        else 0.75,
                        "t0": t0,
                        "t1": t1,
                        "provenance_uri": (
                            "s3://maliburoad-creatives-source-371397508650/"
                            f"fan/catalog.json#scenes/{sid}"
                        ),
                        "observed_at": md.get("presence_corrected_at")
                        or md.get("agent_tagged_at")
                        or now,
                        "policy": "avn_presence_galaxy_v1",
                        "extras": {
                            "source_list": list(src_list),
                            "hitl": md.get("enrichment_source") == "avn_presence_hitl",
                        },
                    }
                )
    return edges


def emit_galaxy_edges(*, publish_s3: bool = True, max_edges: int = 8000) -> dict[str, Any]:
    from app.ops.catalog import load_mutable_catalog

    catalog = load_mutable_catalog()
    edges = edges_from_catalog(catalog)[: max(1, int(max_edges))]
    summary: dict[str, Any] = {
        "product": "makato",
        "component": "avn",
        "emitted_at": _utcnow(),
        "tenant_id": "malibu_road",
        "edge_count": len(edges),
        "schema": "docs/product/avn-evidence-edge.schema.json",
        "sample_edge_ids": [e["edge_id"] for e in edges[:5]],
        "scene_054_edge_count": sum(
            1 for e in edges if e.get("segment_id") == "scene-054"
        ),
        "policy": "avn_presence_galaxy_v1",
    }
    if publish_s3:
        import boto3

        body = ("\n".join(json.dumps(e, ensure_ascii=False) for e in edges) + "\n").encode(
            "utf-8"
        )
        s3 = boto3.client("s3")
        # Primary: green creatives (tenant spoke — Lambda role can write)
        try:
            s3.put_object(
                Bucket=BUCKET_GREEN,
                Key=EDGES_KEY_GREEN,
                Body=body,
                ContentType="application/x-ndjson",
            )
            summary["s3_uri"] = f"s3://{BUCKET_GREEN}/{EDGES_KEY_GREEN}"
            s3.put_object(
                Bucket=BUCKET_GREEN,
                Key=SUMMARY_KEY_GREEN,
                Body=(json.dumps(summary, indent=2) + "\n").encode("utf-8"),
                ContentType="application/json",
            )
            summary["summary_s3"] = f"s3://{BUCKET_GREEN}/{SUMMARY_KEY_GREEN}"
        except Exception as exc:
            logger.exception("galaxy emit green s3 failed")
            summary["publish_error"] = str(exc)[:300]
            summary["status"] = "FAILED"
            return summary
        # Optional dual-write corporate-ops (may deny cross-account)
        try:
            s3.put_object(
                Bucket=BUCKET_OPS,
                Key=EDGES_KEY,
                Body=body,
                ContentType="application/x-ndjson",
            )
            summary["corporate_ops_s3"] = f"s3://{BUCKET_OPS}/{EDGES_KEY}"
            s3.put_object(
                Bucket=BUCKET_OPS,
                Key=SUMMARY_KEY,
                Body=(json.dumps(summary, indent=2) + "\n").encode("utf-8"),
                ContentType="application/json",
            )
        except Exception as exc:
            summary["corporate_ops_note"] = f"skipped: {str(exc)[:160]}"
    summary["status"] = "COMPLETED"
    return summary
