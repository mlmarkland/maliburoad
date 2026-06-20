"""Timecode helpers for mezzanine scene slices (PR-11e)."""

from __future__ import annotations

import re

TC_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?$")

MAX_FAN_SLICE_SEC = 60.0


def parse_tc(tc: str) -> float:
    match = TC_RE.match((tc or "").strip())
    if not match:
        raise ValueError(f"Invalid timecode: {tc}")
    h, m, s, frac = match.groups()
    base = int(h) * 3600 + int(m) * 60 + int(s)
    if frac:
        base += int(frac.ljust(3, "0")[:3]) / 1000.0
    return float(base)


def format_tc(seconds: float) -> str:
    total = max(0.0, float(seconds))
    h = int(total // 3600)
    rem = total % 3600
    m = int(rem // 60)
    s = rem % 60
    whole = int(s)
    ms = int(round((s - whole) * 1000))
    if ms >= 1000:
        whole += 1
        ms = 0
    if whole >= 60:
        m += 1
        whole = 0
    if m >= 60:
        h += 1
        m = 0
    if ms:
        return f"{h:02d}:{m:02d}:{whole:02d}.{ms:03d}"
    return f"{h:02d}:{m:02d}:{whole:02d}"


def slice_duration_sec(start_tc: str, end_tc: str) -> float:
    start = parse_tc(start_tc)
    end = parse_tc(end_tc)
    if end <= start:
        raise ValueError("end_tc must be after start_tc")
    return end - start


def clamp_fan_slice(
    start_tc: str,
    end_tc: str,
    *,
    max_duration_sec: float,
    film_duration_sec: float | None = None,
) -> dict[str, str | float]:
    """Keep start_tc fixed; shorten end_tc when duration exceeds max_duration_sec."""
    start = parse_tc(start_tc)
    end = parse_tc(end_tc)
    duration = end - start
    if duration <= float(max_duration_sec) + 0.05:
        return validate_fan_slice(start_tc, end_tc, film_duration_sec=film_duration_sec)
    capped_end = start + float(max_duration_sec)
    return validate_fan_slice(
        format_tc(start),
        format_tc(capped_end),
        film_duration_sec=film_duration_sec,
    )


def validate_fan_slice(
    start_tc: str,
    end_tc: str,
    *,
    film_duration_sec: float | None = None,
    max_slice_sec: float = MAX_FAN_SLICE_SEC,
) -> dict[str, str | float]:
    start = parse_tc(start_tc)
    end = parse_tc(end_tc)
    if end <= start:
        raise ValueError("end_tc must be after start_tc")
    duration = end - start
    if duration > max_slice_sec:
        raise ValueError(f"Slice exceeds {int(max_slice_sec)}s fan limit")
    if film_duration_sec is not None:
        if start < 0 or end > film_duration_sec + 0.05:
            raise ValueError("Slice range exceeds film duration")
    return {
        "start_tc": format_tc(start),
        "end_tc": format_tc(end),
        "duration_sec": round(duration, 3),
    }