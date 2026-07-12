#!/usr/bin/env python3
"""Generate TRUE novel-view synthetic angles of Dorothy via Grok Imagine img2img.

Not geometric warps. Each output is an AI image edit from a film seed, prompted
for a distinct camera orbit. Writes:

  infra/green/char-ref-preview/synth/Dorothy-Crowder-Synth-A{nn}-{slug}.jpg
  infra/green/LATEST-DOROTHY-360-SYNTH.json

Requires green AWS creds for Secrets Manager (maliburoad-imagine) + S3 presign.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
SYNTH_DIR = PREVIEW / "synth"
OUT_REPORT = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-SYNTH.json"
SOURCE_BUCKET = "maliburoad-creatives-source-371397508650"
XAI_BASE = "https://api.x.ai/v1"
IMAGE_MODEL = "grok-imagine-image-quality"

# 10 distinct novel camera angles (yaw-ish orbit + pitch variants)
NOVEL_ANGLES: list[dict[str, Any]] = [
    {
        "slug": "front-level",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity and hair as the reference photo. "
            "Photoreal film still. Camera directly in front, eye-level, "
            "neutral three-quarter soft key light. Keep likeness exact. "
            "No text, no watermark, portrait head-and-shoulders."
        ),
    },
    {
        "slug": "yaw-30-left",
        "yaw_deg": -30,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera orbit 30 degrees to her left (subject turns slightly right of frame). "
            "Eye-level. Keep wardrobe and hair consistent. No text."
        ),
    },
    {
        "slug": "yaw-60-left",
        "yaw_deg": -60,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera orbit 60 degrees left profile-three-quarter. "
            "Show left cheek and ear. Eye-level. Exact likeness. No text."
        ),
    },
    {
        "slug": "yaw-90-left-profile",
        "yaw_deg": -90,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "True left profile, camera 90 degrees left. "
            "Silhouette of nose and jaw accurate to her. Eye-level. No text."
        ),
    },
    {
        "slug": "yaw-30-right",
        "yaw_deg": 30,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera orbit 30 degrees to her right. Eye-level. Exact likeness. No text."
        ),
    },
    {
        "slug": "yaw-60-right",
        "yaw_deg": 60,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera orbit 60 degrees right three-quarter. Eye-level. Exact likeness. No text."
        ),
    },
    {
        "slug": "yaw-90-right-profile",
        "yaw_deg": 90,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "True right profile, camera 90 degrees right. Eye-level. Exact likeness. No text."
        ),
    },
    {
        "slug": "low-angle-15",
        "yaw_deg": 0,
        "pitch_deg": -15,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera slightly below eye-level looking up about 15 degrees, "
            "subtle heroic low angle. Front-three-quarter. Exact likeness. No text."
        ),
    },
    {
        "slug": "high-angle-15",
        "yaw_deg": 15,
        "pitch_deg": 15,
        "prompt": (
            "Same woman, same face identity as the reference. Photoreal. "
            "Camera slightly above looking down about 15 degrees. "
            "Soft high angle, front-three-quarter. Exact likeness. No text."
        ),
    },
    {
        "slug": "back-three-quarter",
        "yaw_deg": 150,
        "pitch_deg": 0,
        "prompt": (
            "Same woman, same hair and identity as the reference. Photoreal. "
            "Camera behind her left shoulder, back three-quarter view, "
            "partial cheek and ear visible, looking away. Exact likeness. No text."
        ),
    },
]


def _api_key() -> str:
    # Prefer env, else Secrets Manager via app adapters when path works
    for env in ("XAI_API_KEY", "GROK_API_KEY", "MALIBUROAD_IMAGINE_KEY"):
        v = (os.environ.get(env) or "").strip()
        if v:
            return v
    try:
        import boto3  # noqa: PLC0415

        sm = boto3.client("secretsmanager", region_name=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
        for sid in ("maliburoad-imagine", "maliburoad/gen/agent_curation"):
            try:
                raw = sm.get_secret_value(SecretId=sid).get("SecretString") or ""
            except Exception:
                continue
            raw = raw.strip()
            if raw.startswith("{"):
                data = json.loads(raw)
                for k in ("maliburoad-imagine", "api_key", "XAI_API_KEY", "key", "token"):
                    if isinstance(data.get(k), str) and data[k].strip():
                        return data[k].strip()
                for v in data.values():
                    if isinstance(v, str) and v.strip().startswith("xai-"):
                        return v.strip()
            elif raw:
                return raw
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"no Grok Imagine API key: {exc}") from exc
    raise SystemExit("no Grok Imagine API key configured")


def _presign_local_or_upload(seed: Path, region: str) -> str:
    """Upload seed to S3 under demo-synth/ and return a long-lived presigned GET URL."""
    import boto3  # noqa: PLC0415

    s3 = boto3.client("s3", region_name=region)
    key = f"fan/char-ref-preview/synth-seeds/{seed.name}"
    s3.upload_file(
        str(seed),
        SOURCE_BUCKET,
        key,
        ExtraArgs={"ContentType": "image/jpeg"},
    )
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": SOURCE_BUCKET, "Key": key},
        ExpiresIn=3600,
    )


def _headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def _submit_edit(api_key: str, image_url: str, prompt: str) -> str:
    body = {
        "model": IMAGE_MODEL,
        "prompt": prompt,
        "image": {"url": image_url, "type": "image_url"},
    }
    with httpx.Client(timeout=90.0) as client:
        resp = client.post(
            f"{XAI_BASE}/images/edits",
            headers=_headers(api_key),
            json=body,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"submit HTTP {resp.status_code}: {resp.text[:400]}")
        data = resp.json()
    rid = data.get("request_id")
    if rid:
        return str(rid)
    # sync URL path
    url = data.get("url") or ((data.get("data") or [{}])[0] or {}).get("url")
    if url:
        return f"sync:{url}"
    raise RuntimeError(f"no request_id in response: {json.dumps(data)[:300]}")


def _poll_result(api_key: str, request_id: str, timeout_sec: int = 180) -> str:
    if request_id.startswith("sync:"):
        return request_id[5:]
    deadline = time.time() + timeout_sec
    last: dict[str, Any] = {}
    with httpx.Client(timeout=45.0) as client:
        while time.time() < deadline:
            resp = client.get(
                f"{XAI_BASE}/images/{request_id}",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"poll HTTP {resp.status_code}: {resp.text[:300]}")
            last = resp.json()
            status = str(last.get("status") or "").lower()
            url = last.get("url")
            if not url and isinstance(last.get("data"), list) and last["data"]:
                url = (last["data"][0] or {}).get("url")
            if not url and isinstance(last.get("image"), dict):
                url = last["image"].get("url")
            if url and status in {"", "completed", "done", "succeeded", "success"}:
                return str(url)
            if status in {"failed", "error"}:
                raise RuntimeError(f"generation failed: {json.dumps(last)[:400]}")
            time.sleep(2.5)
    raise RuntimeError(f"timeout waiting for {request_id}: {json.dumps(last)[:300]}")


def _download_jpg(url: str, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return dest.stat().st_size


def pick_seed(malibu_root: Path) -> Path:
    refs = sorted(
        (malibu_root / "infra" / "green" / "char-ref-preview").glob(
            "Dorothy-Crowder-Reference*.jpg"
        ),
        key=lambda p: -p.stat().st_size,
    )
    if not refs:
        raise SystemExit("no Dorothy-Crowder-Reference*.jpg seeds")
    # Prefer larger mid-quality face crops (skip tiny ones)
    for p in refs:
        if p.stat().st_size >= 40_000:
            return p
    return refs[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--malibu-root", default=str(ROOT))
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--seed", default="", help="Optional path to seed JPG")
    args = ap.parse_args()

    root = Path(args.malibu_root)
    seed = Path(args.seed) if args.seed else pick_seed(root)
    if not seed.is_file():
        raise SystemExit(f"seed missing: {seed}")

    SYNTH_DIR.mkdir(parents=True, exist_ok=True)
    api_key = _api_key()
    seed_url = _presign_local_or_upload(seed, args.region)
    print(f"seed={seed.name} url_ok={bool(seed_url)}")

    angles = NOVEL_ANGLES[: max(1, min(10, args.count))]
    results: list[dict[str, Any]] = []
    for i, ang in enumerate(angles, start=1):
        out_name = f"Dorothy-Crowder-Synth-A{i:02d}-{ang['slug']}.jpg"
        out_path = SYNTH_DIR / out_name
        if out_path.is_file() and out_path.stat().st_size > 5000 and not args.force:
            print(f"[{i}/10] reuse {out_name}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "path": str(out_path.relative_to(root)).replace("\\", "/"),
                    "bytes": out_path.stat().st_size,
                    "kind": "synth_novel_view",
                    "yaw_deg": ang["yaw_deg"],
                    "pitch_deg": ang["pitch_deg"],
                    "reused": True,
                    "source_seed": str(seed.relative_to(root)).replace("\\", "/"),
                }
            )
            continue
        print(f"[{i}/10] synth {ang['slug']} …", flush=True)
        try:
            rid = _submit_edit(api_key, seed_url, ang["prompt"])
            url = _poll_result(api_key, rid)
            nbytes = _download_jpg(url, out_path)
            # also upload to S3 bank path
            try:
                import boto3  # noqa: PLC0415

                key = f"fan/char-ref-preview/synth/{out_name}"
                boto3.client("s3", region_name=args.region).upload_file(
                    str(out_path),
                    SOURCE_BUCKET,
                    key,
                    ExtraArgs={"ContentType": "image/jpeg"},
                )
                s3_uri = f"s3://{SOURCE_BUCKET}/{key}"
            except Exception as exc:  # noqa: BLE001
                s3_uri = None
                print(f"  warn s3 upload: {exc}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "path": str(out_path.relative_to(root)).replace("\\", "/"),
                    "bytes": nbytes,
                    "kind": "synth_novel_view",
                    "yaw_deg": ang["yaw_deg"],
                    "pitch_deg": ang["pitch_deg"],
                    "reused": False,
                    "request_id": rid if not rid.startswith("sync:") else None,
                    "source_seed": str(seed.relative_to(root)).replace("\\", "/"),
                    "s3_uri": s3_uri,
                    "prompt": ang["prompt"],
                }
            )
            print(f"  ok {nbytes} bytes")
        except Exception as exc:  # noqa: BLE001
            print(f"  FAIL {exc}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "kind": "synth_novel_view",
                    "error": str(exc)[:400],
                    "ok": False,
                }
            )

    ok_cards = [r for r in results if r.get("path") and not r.get("error")]
    report = {
        "character": "Dorothy Crowder",
        "character_id": "dorothy-crowder",
        "method": "grok_imagine_image_edit_novel_view",
        "model": IMAGE_MODEL,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": str(seed.relative_to(root)).replace("\\", "/"),
        "requested": len(angles),
        "succeeded": len(ok_cards),
        "virtualized_360": len(ok_cards) >= 10,
        "cards": results,
        "notes": (
            "True AI novel-view synth from film seed via Grok Imagine image edit. "
            "Not geometric warp. Product may claim virtualized only when succeeded>=10."
        ),
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"succeeded": report["succeeded"], "out": str(OUT_REPORT)}, indent=2))
    return 0 if len(ok_cards) >= 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
