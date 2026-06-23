"""Fan job shared types — status enum and API contracts."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class FanJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    QUEUED_EXTERNAL = "queued_external"
    COMPLETE = "complete"
    FAILED = "failed"


class FanJobIn(BaseModel):
    preset_id: str | None = None
    workflow: Literal["custom", "quick", "guided"] | None = None
    guided_preset_id: str | None = None
    guided_scope: str | None = None
    guided_prompt: str | None = None
    source_type: Literal["still", "onesheet", "scene", "trailer", "film"] | None = None
    asset_id: str | None = None
    template_id: str | None = None
    style_id: str | None = None
    source_id: str | None = None
    scene_id: str | None = None
    aspect: str = "1:1"
    user_text: str | None = None
    output_mode: Literal["static", "animated", "short_video", "long_remix"] | None = "static"
    audio_mode: Literal["retain_if_supported", "generate"] | None = "retain_if_supported"
    gen_adapter: str | None = None
    gen_resolution: Literal["720p", "480p"] | None = None
    gen_target_sec: int | None = None
    gen_extend_sec: int | None = None
    start_tc: str | None = None
    end_tc: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    source_job_id: str | None = None

    @model_validator(mode="after")
    def validate_slice_pair(self):
        if (self.start_tc is None) ^ (self.end_tc is None):
            raise ValueError("start_tc and end_tc must be provided together")
        return self

    @model_validator(mode="after")
    def validate_job_mode(self):
        if self.source_job_id:
            return self
        if self.workflow == "guided":
            if not self.guided_preset_id:
                raise ValueError("guided workflow requires guided_preset_id")
            if self.preset_id:
                raise ValueError("preset_id and guided workflow are mutually exclusive")
            return self
        if self.preset_id:
            if self.workflow in {"custom", "quick", "guided"}:
                raise ValueError("preset_id and workflow modes are mutually exclusive")
            return self
        if self.workflow in {"custom", "quick"}:
            if not self.source_type or not self.asset_id or not self.template_id or not self.style_id:
                raise ValueError("custom/quick workflow requires source_type, asset_id, template_id, style_id")
            return self
        if self.template_id and self.style_id:
            return self
        raise ValueError(
            "Provide exactly one of: preset_id, workflow=custom|quick|guided, or template_id+style_id"
        )


class GrokProgressOut(BaseModel):
    applicable: bool = False
    planned_calls: int | None = None
    trim_sec: int | None = None
    step_count: int | None = None
    current_step: int | None = None
    current_label: str | None = None
    phase: str | None = None
    api_calls_used: int | None = None
    steps: list[dict[str, str]] = Field(default_factory=list)
    summary: str | None = None


class CharacterRefViewOut(BaseModel):
    slot_id: str
    slot_label: str | None = None
    tier: str | None = None
    lens_class: str | None = None
    framing: str | None = None
    url: str
    source_key: str | None = None


class CharacterRefOut(BaseModel):
    character_id: str
    display_name: str
    views: list[CharacterRefViewOut] = Field(default_factory=list)


class FanJobPlanOut(BaseModel):
    grok_progress: GrokProgressOut | None = None
    resolved_prompt: str | None = None
    prompt_source: str | None = None
    prompt_max_length: int | None = None
    character_refs: list[CharacterRefOut] | None = None
    missing_live_characters: list[str] | None = None


class FanJobOut(BaseModel):
    fan_job_id: str
    template_id: str
    style_id: str
    status: FanJobStatus
    created_at: str
    preview_url: str | None = None
    share_id: str | None = None
    share_url: str | None = None
    output_type: str | None = None
    outputs: list[str] = Field(default_factory=list)
    message: str | None = None
    preset_id: str | None = None
    workflow: str | None = None
    guided_preset_id: str | None = None
    guided_scope: str | None = None
    output_mode: str | None = None
    audio_mode: str | None = None
    start_tc: str | None = None
    end_tc: str | None = None
    duration_sec: float | None = None
    aspect: str | None = None
    gen_adapter: str | None = None
    external_job_id: str | None = None
    external_timeout_sec: int | None = None
    external_deadline_at: str | None = None
    grok_progress: GrokProgressOut | None = None