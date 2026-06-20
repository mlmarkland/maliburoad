from datetime import datetime, timedelta, timezone

from app.fan.jobs import FanJobStatus
from app.gen.gc import (
    apply_external_gc_deadline,
    compute_external_timeout_sec,
    external_job_timed_out,
    fail_external_job_gc,
)
from app.gen.live_dispatch import maybe_poll_external_job


def test_still_animated_shorter_than_film_remix():
    still = compute_external_timeout_sec(
        {
            "source_type": "still",
            "output_mode": "animated",
            "user_text": "neon pulse",
        }
    )
    film = compute_external_timeout_sec(
        {
            "source_type": "film",
            "output_mode": "long_remix",
            "duration_sec": 60,
            "user_text": "x" * 400,
            "gen_adapter": "grok_imagine",
            "grok_chain": {"target_sec": 60},
        }
    )
    assert still < film
    assert 300 <= still <= 7200
    assert 300 <= film <= 7200


def test_longer_prompt_increases_timeout():
    short = compute_external_timeout_sec(
        {"source_type": "scene", "output_mode": "animated", "user_text": "zoom"}
    )
    long = compute_external_timeout_sec(
        {
            "source_type": "scene",
            "output_mode": "animated",
            "user_text": "x" * 500,
            "style_id": "psychedelic",
        }
    )
    assert long >= short


def test_external_job_timed_out_fails_poll():
    now = datetime(2026, 6, 14, 12, 0, tzinfo=timezone.utc)
    item = {
        "fan_job_id": "job-gc-1",
        "template_id": "scene_clip",
        "style_id": "raw",
        "created_at": now.isoformat(),
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "external_job_id": "xai-stale",
        "source_type": "still",
        "output_mode": "animated",
    }
    apply_external_gc_deadline(item, now=now)
    item["external_deadline_at"] = (now - timedelta(seconds=1)).isoformat()

    result = maybe_poll_external_job(item)
    assert result["status"] == FanJobStatus.FAILED.value
    msg = (result.get("message") or "").lower()
    assert "timed out" in msg or "took too long" in msg


def test_fail_external_job_gc_clears_chain():
    item = {
        "fan_job_id": "job-gc-2",
        "template_id": "scene_clip",
        "style_id": "raw",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": FanJobStatus.QUEUED_EXTERNAL.value,
        "gen_adapter": "grok_imagine",
        "source_type": "scene",
        "output_mode": "long_remix",
        "external_timeout_sec": 900,
        "grok_chain": {"phase": "extend"},
    }
    result = fail_external_job_gc(item)
    assert result["status"] == FanJobStatus.FAILED.value
    assert "grok_chain" not in result


def test_not_timed_out_before_deadline():
    now = datetime(2026, 6, 14, 12, 0, tzinfo=timezone.utc)
    item = apply_external_gc_deadline(
        {
            "source_type": "still",
            "output_mode": "animated",
        },
        now=now,
    )
    assert external_job_timed_out(item, now=now) is False