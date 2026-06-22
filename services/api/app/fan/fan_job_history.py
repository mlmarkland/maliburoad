"""Visitor fan-job history — paginated listing (wave4 ENG fan_job_store phase 2)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.fan import fan_job_store
from app.fan.fan_job_types import FanJobStatus
from app.fan.worker import presigned_preview_url


class FanJobHistoryItem(BaseModel):
    fan_job_id: str
    status: FanJobStatus
    created_at: str
    template_id: str
    style_id: str
    scene_id: str | None = None
    output_mode: str | None = None
    workflow: str | None = None
    preview_url: str | None = None
    share_url: str | None = None
    source_job_id: str | None = None
    root_job_id: str | None = None
    chain_depth: int | None = None


class FanJobHistoryOut(BaseModel):
    jobs: list[FanJobHistoryItem] = Field(default_factory=list)
    next_cursor: str | None = None


def _history_row(item: dict) -> FanJobHistoryItem:
    preview = item.get("preview_url")
    if not preview and item.get("outputs"):
        preview = presigned_preview_url(item["outputs"][0])
    return FanJobHistoryItem(
        fan_job_id=item["fan_job_id"],
        status=FanJobStatus(item["status"]),
        created_at=item["created_at"],
        template_id=item.get("template_id") or "",
        style_id=item.get("style_id") or "",
        scene_id=item.get("scene_id"),
        output_mode=item.get("output_mode"),
        workflow=item.get("workflow"),
        preview_url=preview,
        share_url=item.get("share_url"),
        source_job_id=item.get("source_job_id"),
        root_job_id=item.get("root_job_id"),
        chain_depth=item.get("chain_depth"),
    )


VISITOR_HISTORY_GSI = fan_job_store.VISITOR_HISTORY_GSI


def list_visitor_job_history(
    visitor_id: str,
    *,
    limit: int = 20,
    cursor: str | None = None,
) -> FanJobHistoryOut:
    limit = max(1, min(limit, 50))
    items = fan_job_store.query_by_visitor(visitor_id)
    if items is None:
        items = [item for item in fan_job_store.scan_all() if item.get("visitor_id") == visitor_id]
        items.sort(key=lambda row: row.get("created_at", ""), reverse=True)

    start_index = 0
    if cursor:
        for index, item in enumerate(items):
            if item["fan_job_id"] == cursor:
                start_index = index + 1
                break

    page = items[start_index : start_index + limit]
    next_cursor = (
        page[-1]["fan_job_id"]
        if len(page) == limit and start_index + limit < len(items)
        else None
    )
    return FanJobHistoryOut(
        jobs=[_history_row(item) for item in page],
        next_cursor=next_cursor,
    )