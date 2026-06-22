"""Fan job shared types — status enum and API contracts."""

from __future__ import annotations

from enum import Enum


class FanJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    QUEUED_EXTERNAL = "queued_external"
    COMPLETE = "complete"
    FAILED = "failed"