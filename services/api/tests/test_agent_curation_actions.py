"""Smoke tests for agent-curation ops push-button API (no live AWS job)."""
from __future__ import annotations

from app.ops.agent_curation_actions import SECONDARY_CAST_SLUGS, AgentCurationRunBody


def test_secondary_cast_slugs():
    assert "paul-garcon" in SECONDARY_CAST_SLUGS
    assert "old-wise" in SECONDARY_CAST_SLUGS
    assert "william-billy" in SECONDARY_CAST_SLUGS
    assert "labianca" in SECONDARY_CAST_SLUGS
    assert len(SECONDARY_CAST_SLUGS) == 8


def test_run_body_modes():
    b = AgentCurationRunBody(mode="identity_secondary", soft_max=10)
    assert b.mode == "identity_secondary"
    assert b.web_bootstrap is True
    assert b.scan_film is True
