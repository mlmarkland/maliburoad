#!/usr/bin/env python3
"""TRUE novel-view synths of Dorothy via Grok Imagine image edit.

≥32 cinematic facial-view × height × roll transforms. Definitions:
  infra/green/DOROTHY-ANGLE-DEFINITIONS.md

Yaw = subject face relative to camera.
Height = camera vs eyeline (low=below looking up; high=above looking down).
Not subject gaze; not geometric warps.
"""
from __future__ import annotations

import argparse
import json
import os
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

_ID = (
    "Exact same woman as the reference photograph. "
    "Exact face fidelity — preserve exact facial features, bone structure, eyes, nose, lips, "
    "freckles, skin texture, blonde hair style, makeup, and peacock earring if visible. "
    "No morphing, no different person, no age change. "
)

_END = (
    "Photoreal cinematic still. No text, no watermark, no logo."
)


def _p(camera: str, framing: str = "Head-and-shoulders portrait.") -> str:
    return f"{_ID}Change ONLY the camera position, tilt, and framing. {camera} {framing} {_END}"


# Full cinematic orbit — indices 1..N map to A01..AN filenames
NOVEL_ANGLES: list[dict[str, Any]] = [
    # —— Eye-level yaw orbit (1–13) ——
    {
        "slug": "front-eye-level",
        "label": "Front · eye-level",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "FULL FACE, eye-level: camera at her eye line, she faces the lens squarely, "
            "both ears roughly equidistant, looking INTO the lens."
        ),
    },
    {
        "slug": "front-shoulder-level",
        "label": "Front · shoulder-level",
        "yaw_deg": 0,
        "pitch_deg": -5,
        "roll_deg": 0,
        "prompt": _p(
            "FULL FACE, shoulder-level camera (slightly below eyes, common cinematic height), "
            "lens almost level, she faces the lens, looking INTO the lens."
        ),
    },
    {
        "slug": "eighth-left-eye",
        "label": "⅛ left · eye-level",
        "yaw_deg": -18,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Slight left turn (~15–20°): almost full face, left cheek slightly closer, "
            "right ear beginning to hide, both eyes visible, looking INTO the lens."
        ),
    },
    {
        "slug": "quarter-left-eye",
        "label": "¼ left · eye-level",
        "yaw_deg": -35,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Clear quarter-turn left (~35°): left cheek nearer, right cheek recedes, "
            "both eyes still visible, looking INTO the lens."
        ),
    },
    {
        "slug": "three-quarter-left-eye",
        "label": "¾ left · eye-level",
        "yaw_deg": -45,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Classic THREE-QUARTER FACIAL VIEW from her LEFT (~45°): about ¾ of face "
            "visible, left cheek dominant, far cheek recedes, both eyes visible, looking INTO the lens."
        ),
    },
    {
        "slug": "profile-left-eye",
        "label": "Profile left · eye-level",
        "yaw_deg": -90,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. TRUE LEFT PROFILE (90°): only left side of face, nose silhouette, "
            "one eye, ear visible — classic profile / side view."
        ),
    },
    {
        "slug": "rear-three-quarter-left-eye",
        "label": "Rear ¾ left · eye-level",
        "yaw_deg": -135,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. REAR THREE-QUARTER from left (~135°): back of blonde hair dominant, "
            "partial left cheek/ear, face mostly turned away (lost profile)."
        ),
    },
    {
        "slug": "back-eye",
        "label": "Back · eye-level",
        "yaw_deg": 180,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. BACK OF HEAD view (180°): occiput and hair, face not visible or only a sliver. "
            "Recognizable hair and earring if worn."
        ),
    },
    {
        "slug": "rear-three-quarter-right-eye",
        "label": "Rear ¾ right · eye-level",
        "yaw_deg": 135,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. REAR THREE-QUARTER from right (~135° right): back of hair dominant, "
            "partial right cheek/ear, face mostly turned away."
        ),
    },
    {
        "slug": "profile-right-eye",
        "label": "Profile right · eye-level",
        "yaw_deg": 90,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. TRUE RIGHT PROFILE (90°): only right side of face, nose silhouette, "
            "one eye, ear visible."
        ),
    },
    {
        "slug": "three-quarter-right-eye",
        "label": "¾ right · eye-level",
        "yaw_deg": 45,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Classic THREE-QUARTER FACIAL VIEW from her RIGHT (~45°): about ¾ of face "
            "visible, right cheek dominant, both eyes visible, looking INTO the lens."
        ),
    },
    {
        "slug": "quarter-right-eye",
        "label": "¼ right · eye-level",
        "yaw_deg": 35,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Clear quarter-turn right (~35°): right cheek nearer, both eyes visible, "
            "looking INTO the lens."
        ),
    },
    {
        "slug": "eighth-right-eye",
        "label": "⅛ right · eye-level",
        "yaw_deg": 18,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Eye-level. Slight right turn (~15–20°): almost full face, right cheek slightly closer, "
            "looking INTO the lens."
        ),
    },
    # —— High angle (camera ABOVE eyeline, looking DOWN) ——
    {
        "slug": "front-high",
        "label": "Front · high angle",
        "yaw_deg": 0,
        "pitch_deg": 30,
        "roll_deg": 0,
        "prompt": _p(
            "HIGH-ANGLE SHOT (not subject looking down): camera ABOVE her forehead, lens aimed DOWN "
            "onto her face. She looks UP into the lens. Crown and hair parting larger; chin smaller. "
            "Full face toward camera."
        ),
    },
    {
        "slug": "three-quarter-left-high",
        "label": "¾ left · high angle",
        "yaw_deg": -45,
        "pitch_deg": 28,
        "roll_deg": 0,
        "prompt": _p(
            "HIGH-ANGLE + three-quarter LEFT: camera above eyeline looking DOWN; head turned ~45° left; "
            "she looks UP into the lens. Crown visible; not eye-level."
        ),
    },
    {
        "slug": "profile-left-high",
        "label": "Profile left · high angle",
        "yaw_deg": -90,
        "pitch_deg": 28,
        "roll_deg": 0,
        "prompt": _p(
            "HIGH-ANGLE LEFT PROFILE: camera above looking DOWN along a true left profile silhouette "
            "(90°). Top of head visible; not eye-level profile."
        ),
    },
    {
        "slug": "three-quarter-right-high",
        "label": "¾ right · high angle",
        "yaw_deg": 45,
        "pitch_deg": 28,
        "roll_deg": 0,
        "prompt": _p(
            "HIGH-ANGLE + three-quarter RIGHT: camera above looking DOWN; head ~45° right; "
            "she looks UP into the lens."
        ),
    },
    {
        "slug": "profile-right-high",
        "label": "Profile right · high angle",
        "yaw_deg": 90,
        "pitch_deg": 28,
        "roll_deg": 0,
        "prompt": _p(
            "HIGH-ANGLE RIGHT PROFILE: camera above looking DOWN along true right profile (90°)."
        ),
    },
    # —— Low angle (camera BELOW eyeline, looking UP) ——
    {
        "slug": "front-low",
        "label": "Front · low angle",
        "yaw_deg": 0,
        "pitch_deg": -30,
        "roll_deg": 0,
        "prompt": _p(
            "LOW-ANGLE SHOT (not subject gazing at sky): camera BELOW her chin/eyeline, lens aimed UP "
            "into her face. She looks INTO the lens (not past it into the sky). "
            "Underside of chin/jaw visible; more ceiling/sky above head; not eye-level."
        ),
    },
    {
        "slug": "three-quarter-left-low",
        "label": "¾ left · low angle",
        "yaw_deg": -45,
        "pitch_deg": -28,
        "roll_deg": 0,
        "prompt": _p(
            "LOW-ANGLE + three-quarter LEFT: camera below looking UP; head ~45° left; "
            "she looks INTO the lens; underside of jaw visible."
        ),
    },
    {
        "slug": "profile-left-low",
        "label": "Profile left · low angle",
        "yaw_deg": -90,
        "pitch_deg": -28,
        "roll_deg": 0,
        "prompt": _p(
            "LOW-ANGLE LEFT PROFILE: camera below looking UP along true left profile (90°); "
            "chin/jaw from below."
        ),
    },
    {
        "slug": "three-quarter-right-low",
        "label": "¾ right · low angle",
        "yaw_deg": 45,
        "pitch_deg": -28,
        "roll_deg": 0,
        "prompt": _p(
            "LOW-ANGLE + three-quarter RIGHT: camera below looking UP; head ~45° right; "
            "she looks INTO the lens."
        ),
    },
    {
        "slug": "profile-right-low",
        "label": "Profile right · low angle",
        "yaw_deg": 90,
        "pitch_deg": -28,
        "roll_deg": 0,
        "prompt": _p(
            "LOW-ANGLE RIGHT PROFILE: camera below looking UP along true right profile (90°)."
        ),
    },
    # —— Extremes + roll + OTS + framing ——
    {
        "slug": "front-worms-eye",
        "label": "Front · worm’s-eye",
        "yaw_deg": 0,
        "pitch_deg": -50,
        "roll_deg": 0,
        "prompt": _p(
            "WORM'S-EYE (extreme low angle): camera near ground/chest-low looking steeply UP "
            "at her face; full face; she looks INTO the lens; strong foreshortening from below."
        ),
    },
    {
        "slug": "front-overhead",
        "label": "Front · overhead",
        "yaw_deg": 0,
        "pitch_deg": 70,
        "roll_deg": 0,
        "prompt": _p(
            "OVERHEAD / near bird's-eye on the head: camera high above looking almost straight DOWN "
            "at crown and face; top of head dominates; she looks UP into the lens."
        ),
    },
    {
        "slug": "front-dutch-left",
        "label": "Front · Dutch left",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "roll_deg": -22,
        "prompt": _p(
            "DUTCH ANGLE (canted): full face eye-level but camera ROLLED ~20° so the horizon tilts "
            "diagonally left — not a high/low angle. She looks INTO the lens."
        ),
    },
    {
        "slug": "front-dutch-right",
        "label": "Front · Dutch right",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "roll_deg": 22,
        "prompt": _p(
            "DUTCH ANGLE (canted): full face eye-level but camera ROLLED ~20° so the horizon tilts "
            "diagonally right. She looks INTO the lens."
        ),
    },
    {
        "slug": "ots-rear-left",
        "label": "OTS · rear-left",
        "yaw_deg": -150,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Over-the-shoulder solo: camera just behind her LEFT shoulder looking forward with her; "
            "rear three-quarter, partial cheek/ear, back of hair; not a front close-up."
        ),
    },
    {
        "slug": "ots-rear-right",
        "label": "OTS · rear-right",
        "yaw_deg": 150,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "Over-the-shoulder solo: camera just behind her RIGHT shoulder; rear three-quarter; "
            "back of hair; partial cheek — not a front face close-up."
        ),
    },
    {
        "slug": "front-ecu-eyes",
        "label": "Front · ECU eyes",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "EXTREME CLOSE-UP framing of the eyes and upper face only, FULL FACE to camera, eye-level. "
            "Crop forehead to bridge of nose — NOT a rear view, NOT a profile, NOT over-the-shoulder. "
            "Both eyes centered, looking INTO the lens.",
            framing="Extreme close-up only.",
        ),
    },
    {
        "slug": "three-quarter-left-cu",
        "label": "¾ left · close-up",
        "yaw_deg": -45,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "CLOSE-UP of the face, three-quarter LEFT (~45°), eye-level, looking INTO the lens. "
            "Tight head crop — not rear, not profile 90°.",
            framing="Close-up portrait.",
        ),
    },
    {
        "slug": "front-mcu",
        "label": "Front · MCU",
        "yaw_deg": 0,
        "pitch_deg": 0,
        "roll_deg": 0,
        "prompt": _p(
            "MEDIUM CLOSE-UP: full face eye-level, head and shoulders in frame, looking INTO the lens. "
            "More body than a tight CU; not a wide shot.",
            framing="Medium close-up.",
        ),
    },
    {
        "slug": "three-quarter-right-low-cu",
        "label": "¾ right · low · CU",
        "yaw_deg": 45,
        "pitch_deg": -25,
        "roll_deg": 0,
        "prompt": _p(
            "CLOSE-UP + LOW-ANGLE + three-quarter RIGHT: camera below looking UP; head ~45° right; "
            "she looks INTO the lens.",
            framing="Close-up portrait.",
        ),
    },
    {
        "slug": "front-high-cu",
        "label": "Front · high · CU",
        "yaw_deg": 0,
        "pitch_deg": 28,
        "roll_deg": 0,
        "prompt": _p(
            "CLOSE-UP + HIGH-ANGLE full face: camera above looking DOWN; she looks UP into the lens; "
            "crown visible.",
            framing="Close-up portrait.",
        ),
    },
]


def _api_key() -> str:
    for env in ("XAI_API_KEY", "GROK_API_KEY", "MALIBUROAD_IMAGINE_KEY"):
        v = (os.environ.get(env) or "").strip()
        if v:
            return v
    import boto3  # noqa: PLC0415

    sm = boto3.client(
        "secretsmanager", region_name=os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    )
    for sid in ("maliburoad-imagine", "maliburoad/gen/agent_curation"):
        try:
            raw = (sm.get_secret_value(SecretId=sid).get("SecretString") or "").strip()
        except Exception:
            continue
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
    raise SystemExit("no Grok Imagine API key")


def _presign_seed(seed: Path, region: str) -> str:
    import boto3  # noqa: PLC0415

    s3 = boto3.client("s3", region_name=region)
    key = f"fan/char-ref-preview/synth-seeds/{seed.name}"
    s3.upload_file(str(seed), SOURCE_BUCKET, key, ExtraArgs={"ContentType": "image/jpeg"})
    return s3.generate_presigned_url(
        "get_object", Params={"Bucket": SOURCE_BUCKET, "Key": key}, ExpiresIn=7200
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
            f"{XAI_BASE}/images/edits", headers=_headers(api_key), json=body
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"submit HTTP {resp.status_code}: {resp.text[:500]}")
        data = resp.json()
    rid = data.get("request_id")
    if rid:
        return str(rid)
    url = data.get("url") or ((data.get("data") or [{}])[0] or {}).get("url")
    if url:
        return f"sync:{url}"
    raise RuntimeError(f"no request_id: {json.dumps(data)[:300]}")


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
                raise RuntimeError(f"failed: {json.dumps(last)[:400]}")
            time.sleep(2.0)
    raise RuntimeError(f"timeout {request_id}: {json.dumps(last)[:300]}")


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
        raise SystemExit("no Dorothy film seeds")
    for p in refs:
        if p.stat().st_size >= 50_000:
            return p
    return refs[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--malibu-root", default=str(ROOT))
    ap.add_argument("--count", type=int, default=0, help="0 = all angles in catalog")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--seed", default="")
    ap.add_argument(
        "--only",
        default="",
        help="Comma-separated slugs to regenerate",
    )
    ap.add_argument(
        "--list",
        action="store_true",
        help="Print angle catalog and exit",
    )
    args = ap.parse_args()

    if args.list:
        for i, a in enumerate(NOVEL_ANGLES, 1):
            print(
                f"{i:02d}  {a['label']:28}  yaw={a['yaw_deg']:+4d}  "
                f"pitch={a['pitch_deg']:+3d}  roll={a.get('roll_deg', 0):+3d}  {a['slug']}"
            )
        print(f"total={len(NOVEL_ANGLES)}")
        return 0

    root = Path(args.malibu_root)
    seed = Path(args.seed) if args.seed else pick_seed(root)
    if not seed.is_file():
        raise SystemExit(f"seed missing: {seed}")

    SYNTH_DIR.mkdir(parents=True, exist_ok=True)
    only_slugs = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else set()
    n = args.count if args.count > 0 else len(NOVEL_ANGLES)
    angles = NOVEL_ANGLES[: max(1, min(len(NOVEL_ANGLES), n))]

    if args.force and not only_slugs:
        for old in SYNTH_DIR.glob("Dorothy-Crowder-Synth-*.jpg"):
            old.unlink()

    api_key = _api_key()
    seed_url = _presign_seed(seed, args.region)
    print(f"seed={seed.name} catalog={len(NOVEL_ANGLES)} run={len(angles)} only={only_slugs or 'all'}")

    prior_by_slug: dict[str, dict[str, Any]] = {}
    if OUT_REPORT.is_file():
        try:
            for row in json.loads(OUT_REPORT.read_text(encoding="utf-8")).get("cards") or []:
                if isinstance(row, dict) and row.get("slug"):
                    prior_by_slug[str(row["slug"])] = row
        except (OSError, json.JSONDecodeError):
            pass

    results: list[dict[str, Any]] = []
    for i, ang in enumerate(angles, start=1):
        out_name = f"Dorothy-Crowder-Synth-A{i:02d}-{ang['slug']}.jpg"
        out_path = SYNTH_DIR / out_name
        force_this = args.force or (ang["slug"] in only_slugs)

        if only_slugs and ang["slug"] not in only_slugs:
            if prior_by_slug.get(ang["slug"]) and Path(
                root / prior_by_slug[ang["slug"]].get("path", "x")
            ).is_file():
                row = dict(prior_by_slug[ang["slug"]])
                row["index"] = i
                results.append(row)
                print(f"[{i:02d}/{len(angles)}] keep {ang['label']}")
                continue
            if out_path.is_file() and out_path.stat().st_size > 8000:
                results.append(
                    {
                        "index": i,
                        "slug": ang["slug"],
                        "label": ang["label"],
                        "path": str(out_path.relative_to(root)).replace("\\", "/"),
                        "bytes": out_path.stat().st_size,
                        "kind": "synth_novel_view",
                        "yaw_deg": ang["yaw_deg"],
                        "pitch_deg": ang["pitch_deg"],
                        "roll_deg": ang.get("roll_deg", 0),
                        "reused": True,
                        "source_seed": str(seed.relative_to(root)).replace("\\", "/"),
                    }
                )
                print(f"[{i:02d}/{len(angles)}] keep file {ang['label']}")
                continue

        if out_path.is_file() and out_path.stat().st_size > 8000 and not force_this:
            print(f"[{i:02d}/{len(angles)}] reuse {ang['label']}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "label": ang["label"],
                    "path": str(out_path.relative_to(root)).replace("\\", "/"),
                    "bytes": out_path.stat().st_size,
                    "kind": "synth_novel_view",
                    "yaw_deg": ang["yaw_deg"],
                    "pitch_deg": ang["pitch_deg"],
                    "roll_deg": ang.get("roll_deg", 0),
                    "reused": True,
                    "source_seed": str(seed.relative_to(root)).replace("\\", "/"),
                }
            )
            continue

        print(f"[{i:02d}/{len(angles)}] synth {ang['label']} …", flush=True)
        try:
            rid = _submit_edit(api_key, seed_url, ang["prompt"])
            url = _poll_result(api_key, rid)
            nbytes = _download_jpg(url, out_path)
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
                print(f"  warn s3: {exc}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "label": ang["label"],
                    "path": str(out_path.relative_to(root)).replace("\\", "/"),
                    "bytes": nbytes,
                    "kind": "synth_novel_view",
                    "yaw_deg": ang["yaw_deg"],
                    "pitch_deg": ang["pitch_deg"],
                    "roll_deg": ang.get("roll_deg", 0),
                    "reused": False,
                    "request_id": None if rid.startswith("sync:") else rid,
                    "source_seed": str(seed.relative_to(root)).replace("\\", "/"),
                    "s3_uri": s3_uri,
                    "prompt": ang["prompt"],
                }
            )
            print(f"  ok {nbytes}b")
        except Exception as exc:  # noqa: BLE001
            print(f"  FAIL {exc}")
            results.append(
                {
                    "index": i,
                    "slug": ang["slug"],
                    "label": ang["label"],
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
        "catalog_size": len(NOVEL_ANGLES),
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": str(seed.relative_to(root)).replace("\\", "/"),
        "requested": len(angles),
        "succeeded": len(ok_cards),
        "virtualized_360": len(ok_cards) >= 32,
        "definitions": "infra/green/DOROTHY-ANGLE-DEFINITIONS.md",
        "cards": results,
        "notes": (
            "Cinematic facial yaw × camera height × roll × framing. "
            "High=camera above looking down; low=camera below looking up. "
            "Not geometric warps."
        ),
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"succeeded": report["succeeded"], "requested": report["requested"]}, indent=2))
    return 0 if ok_cards else 1


if __name__ == "__main__":
    raise SystemExit(main())
