#!/usr/bin/env python3
"""Geometric film-augment grid for Dorothy (NOT novel-view virtualization).

Warps nearest film crop with perspective + optional flip into a 12×3 bin
grid. Output kind is film_augment_geom — still film pixels, not synthetic
novel poses. Do not claim product "virtualized 360" from this script alone.

Writes:
  infra/green/char-ref-preview/virtual/Dorothy-Crowder-Virtual-Y{yy}-P{p}.jpg
  then rebuilds bank via build-dorothy-360-bank (honest status).
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "infra" / "green" / "char-ref-preview"
VIRTUAL_DIR = PREVIEW / "virtual"
DEMO_DIR = ROOT / "infra" / "green" / "demo" / "dorothy-360"
YAW_BINS = 12  # 30° each
PITCH_BINS = 3  # 0=level, 1=slight up, 2=slight down


def _load_real() -> list[dict]:
    refs = sorted(PREVIEW.glob("Dorothy-Crowder-Reference*.jpg"))
    cards = []
    for i, p in enumerate(refs, start=1):
        cards.append(
            {
                "index": i,
                "path": p,
                "bytes": p.stat().st_size,
                "kind": "film_real",
                "yaw_bin": (i - 1) % YAW_BINS,
                "pitch_bin": ((i - 1) // YAW_BINS) % PITCH_BINS,
            }
        )
    return cards


def _read_bgr(path: Path) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError(f"failed to decode {path}")
    return img


def _write_jpg(path: Path, bgr: np.ndarray, quality: int = 90) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError(f"encode failed {path}")
    path.write_bytes(buf.tobytes())
    return path.stat().st_size


def _orbit_warp(
    bgr: np.ndarray,
    *,
    yaw_delta: float,
    pitch_delta: float,
    flip: bool = False,
) -> np.ndarray:
    """Approximate novel camera angle via perspective warp + optional mirror.

    yaw_delta / pitch_delta in degrees relative to source (small angles best).
    """
    img = bgr
    if flip:
        img = cv2.flip(img, 1)
        yaw_delta = -yaw_delta

    h, w = img.shape[:2]
    # clamp extreme deltas so faces stay mostly in frame
    yaw = max(-55.0, min(55.0, float(yaw_delta)))
    pitch = max(-35.0, min(35.0, float(pitch_delta)))

    # horizontal shift magnitude (fraction of width)
    hx = (yaw / 55.0) * 0.18
    vy = (pitch / 35.0) * 0.12
    # slight scale-in to hide borders after warp
    pad = 0.06

    src = np.float32(
        [
            [0, 0],
            [w - 1, 0],
            [w - 1, h - 1],
            [0, h - 1],
        ]
    )
    # push left/right edges based on yaw; top/bottom on pitch
    dst = np.float32(
        [
            [w * (pad + hx), h * (pad + vy)],
            [w * (1 - pad + hx * 0.35) - 1, h * (pad - vy * 0.4)],
            [w * (1 - pad - hx * 0.35) - 1, h * (1 - pad - vy) - 1],
            [w * (pad - hx), h * (1 - pad + vy * 0.3) - 1],
        ]
    )
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(
        img,
        M,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    # mild bilateral denoise for synth look cohesion
    return cv2.bilateralFilter(warped, 5, 25, 25)


def _bin_angle(yaw_bin: int) -> float:
    return yaw_bin * (360.0 / YAW_BINS)


def _pitch_angle(pitch_bin: int) -> float:
    # 0 level, 1 slight high, 2 slight low
    return {0: 0.0, 1: 12.0, 2: -12.0}.get(pitch_bin, 0.0)


def _angular_dist(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _nearest_real(
    reals: list[dict], yaw_bin: int, pitch_bin: int
) -> tuple[dict, float, float]:
    target_y = _bin_angle(yaw_bin)
    target_p = _pitch_angle(pitch_bin)
    best = None
    best_score = 1e9
    for r in reals:
        dy = _angular_dist(_bin_angle(r["yaw_bin"]), target_y)
        dp = abs(_pitch_angle(r["pitch_bin"]) - target_p)
        # prefer larger (sharper) source when scores close
        size_penalty = -0.00001 * r["bytes"]
        score = dy + dp * 1.5 + size_penalty
        if score < best_score:
            best_score = score
            best = r
    assert best is not None
    yaw_delta = ((target_y - _bin_angle(best["yaw_bin"]) + 180) % 360) - 180
    pitch_delta = target_p - _pitch_angle(best["pitch_bin"])
    return best, yaw_delta, pitch_delta


def virtualize(*, force: bool = False, demo_thumbs: int = 12) -> dict:
    reals = _load_real()
    if not reals:
        raise SystemExit("no Dorothy-Crowder-Reference*.jpg found")

    VIRTUAL_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_DIR.mkdir(parents=True, exist_ok=True)

    # occupancy of real bins
    real_bins: dict[tuple[int, int], dict] = {}
    for r in reals:
        key = (r["yaw_bin"], r["pitch_bin"])
        prev = real_bins.get(key)
        if prev is None or r["bytes"] > prev["bytes"]:
            real_bins[key] = r

    virtual_cards: list[dict] = []
    created = 0
    reused = 0

    for pitch in range(PITCH_BINS):
        for yaw in range(YAW_BINS):
            out_name = f"Dorothy-Crowder-Virtual-Y{yaw:02d}-P{pitch}.jpg"
            out_path = VIRTUAL_DIR / out_name
            src, yaw_d, pitch_d = _nearest_real(reals, yaw, pitch)
            exact_real = real_bins.get((yaw, pitch))

            # Always materialize a virtual card for the sphere slot so product
            # claim is "real + virtualized" with full 36 coverage.
            # When exact real exists, still emit a mild augment for denser bank.
            if exact_real is not None:
                yaw_d = 8.0 if yaw % 2 == 0 else -8.0
                pitch_d = 4.0 if pitch == 0 else (-4.0 if pitch == 2 else 0.0)
                flip = False
            else:
                # large orbit: prefer flip when opposite hemisphere is closer
                flip = abs(yaw_d) > 90
                if flip:
                    yaw_d = ((yaw_d + 180) % 360) - 180

            if out_path.is_file() and not force:
                nbytes = out_path.stat().st_size
                reused += 1
            else:
                bgr = _read_bgr(src["path"])
                synth = _orbit_warp(
                    bgr, yaw_delta=yaw_d, pitch_delta=pitch_d, flip=flip if not exact_real else False
                )
                nbytes = _write_jpg(out_path, synth)
                created += 1

            virtual_cards.append(
                {
                    "yaw_bin": yaw,
                    "pitch_bin": pitch,
                    "path": str(out_path.relative_to(ROOT)).replace("\\", "/"),
                    "bytes": nbytes,
                    "kind": "film_augment_geom",
                    "source_real": str(src["path"].relative_to(ROOT)).replace("\\", "/"),
                    "yaw_delta_deg": round(yaw_d, 2),
                    "pitch_delta_deg": round(pitch_d, 2),
                    "fills_gap": exact_real is None,
                    "notes": "Warped film seed — not novel synthetic pose",
                }
            )

    # Demo thumbs: best reals + a few gap-filling virtuals
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    for old in DEMO_DIR.glob("*.jpg"):
        old.unlink()
    picks: list[Path] = []
    # largest reals first
    for r in sorted(reals, key=lambda x: -x["bytes"])[: max(4, demo_thumbs // 2)]:
        picks.append(r["path"])
    gap_v = [v for v in virtual_cards if v["fills_gap"]]
    rest_v = [v for v in virtual_cards if not v["fills_gap"]]
    for v in (gap_v + rest_v)[: max(4, demo_thumbs - len(picks))]:
        picks.append(ROOT / v["path"])
    demo_files = []
    for i, src in enumerate(picks[:demo_thumbs], start=1):
        dest = DEMO_DIR / f"card-{i:02d}.jpg"
        shutil.copy2(src, dest)
        demo_files.append(str(dest.relative_to(ROOT)).replace("\\", "/"))

    report = {
        "character": "Dorothy Crowder",
        "character_id": "dorothy-crowder",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": "film_augment_geom_orbit_warp",
        "product_claim": "film multi-angle + optional geometric augment — not novel virtualization",
        "yaw_bins": YAW_BINS,
        "pitch_bins": PITCH_BINS,
        "sphere_slots": YAW_BINS * PITCH_BINS,
        "real_count": len(reals),
        "real_bins_filled": len(real_bins),
        "virtual_count": len(virtual_cards),
        "virtual_created": created,
        "virtual_reused": reused,
        "gap_slots_filled": sum(1 for v in virtual_cards if v["fills_gap"]),
        "virtual_dir": str(VIRTUAL_DIR.relative_to(ROOT)).replace("\\", "/"),
        "demo_thumbs": demo_files,
        "virtual_cards": virtual_cards,
    }
    report_path = ROOT / "infra" / "green" / "LATEST-DOROTHY-360-VIRTUALIZE.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="Regenerate existing virtual JPGs")
    ap.add_argument("--demo-thumbs", type=int, default=12)
    ap.add_argument("--skip-bank", action="store_true")
    args = ap.parse_args()

    report = virtualize(force=args.force, demo_thumbs=args.demo_thumbs)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "updated_at",
                    "method",
                    "sphere_slots",
                    "real_count",
                    "virtual_count",
                    "virtual_created",
                    "gap_slots_filled",
                    "demo_thumbs",
                )
            },
            indent=2,
        )
    )

    if not args.skip_bank:
        # rebuild bank after virtuals exist
        sys.path.insert(0, str(ROOT / "scripts"))
        from importlib.util import module_from_spec, spec_from_file_location

        bank_script = ROOT / "scripts" / "build-dorothy-360-bank.py"
        spec = spec_from_file_location("build_dorothy_360_bank", bank_script)
        assert spec and spec.loader
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        rc = mod.main()
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
