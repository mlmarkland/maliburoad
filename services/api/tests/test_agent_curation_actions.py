"""Smoke tests for agent-curation ops push-button API (no live AWS job)."""
from __future__ import annotations

from app.agent_curation.job_lock import LOCK_NAME_IDENTITY, lock_for_mode, try_acquire, release
from app.ops.agent_curation_actions import SECONDARY_CAST_SLUGS, AgentCurationRunBody


def test_secondary_cast_slugs():
    assert "paul-garcon" in SECONDARY_CAST_SLUGS
    assert "old-wise" in SECONDARY_CAST_SLUGS
    assert "william-billy" in SECONDARY_CAST_SLUGS
    assert "labianca" in SECONDARY_CAST_SLUGS
    assert "robert-malark" in SECONDARY_CAST_SLUGS
    assert len(SECONDARY_CAST_SLUGS) == 8


def test_run_body_modes():
    b = AgentCurationRunBody(mode="identity_secondary", soft_max=10)
    assert b.mode == "identity_secondary"
    assert b.web_bootstrap is False  # film-only default
    assert b.scan_film is True
    assert b.chunk_samples == 8


def test_run_body_dry_run_defaults():
    b = AgentCurationRunBody(mode="dry_run_curation", dry_run=True)
    assert b.dry_run is True
    assert b.reset_collection is False


def test_lock_for_mode_identity():
    assert lock_for_mode("identity_expand") == LOCK_NAME_IDENTITY
    assert lock_for_mode("identity_subset") == LOCK_NAME_IDENTITY


def test_try_acquire_single_flight(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_CURATION_LOCK_S3", "0")
    # force local lock path via repo-less /tmp — use unique name
    name = f"test_lock_{tmp_path.name}"
    ok1, p1 = try_acquire(name, job_id="job-a", ttl_sec=120)
    assert ok1 is True
    ok2, p2 = try_acquire(name, job_id="job-b", ttl_sec=120)
    assert ok2 is False
    assert p2 and p2.get("job_id") == "job-a"
    assert release(name, job_id="job-a") is True
    ok3, _ = try_acquire(name, job_id="job-c", ttl_sec=120)
    assert ok3 is True
    release(name, job_id="job-c")
