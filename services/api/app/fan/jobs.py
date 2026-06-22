import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Callable, Iterator, Literal

logger = logging.getLogger(__name__)

from pydantic import BaseModel, Field, model_validator

from app.config import settings
from app.fan.catalog import catalog_source_for_job, get_scene, get_template, resolve_source
from app.fan.catalog_api import (
    decoder_unlocked,
    resolve_custom_job,
    resolve_preset_job,
)
from app.fan.rate_limit import check_rate_limit
from app.fan.worker import (
    presigned_preview_url,
    process_fan_job,
    stream_derived_download,
    validate_user_text,
)
from app.gen.adapters import _load_capabilities

_EXTERNAL_GEN_OUTPUT_MODES = frozenset({"animated", "long_remix"})
MAX_CHAIN_DEPTH = 3
_EXTEND_PARENT_COPY_KEYS = (
    "template_id",
    "style_id",
    "source_id",
    "scene_id",
    "aspect",
    "workflow",
    "guided_preset_id",
    "guided_scope",
    "guided_prompt",
    "output_mode",
    "audio_mode",
    "gen_adapter",
    "gen_resolution",
    "source_type",
    "catalog_asset_id",
    "source_key",
    "user_text",
    "gen_target_sec",
    "gen_extend_sec",
    "preset_id",
    "remix_prompt",
)


def _needs_external_gen(
    output_mode: str | None,
    *,
    gen_adapter: str | None = None,
    source_type: str | None = None,
) -> bool:
    mode = output_mode or "static"
    if mode in _EXTERNAL_GEN_OUTPUT_MODES:
        return True
    return bool(
        mode == "static"
        and gen_adapter
        and (source_type or "") in {"still", "onesheet"}
    )

_memory_jobs: dict[str, dict] = {}
_JOB_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}$")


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


def _dynamodb_table():
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.fan_jobs_table)


def _public_site_base() -> str:
    """Public fan-facing URLs use the hub domain, not the API host."""
    return settings.canonical_url.rstrip("/")


def _share_url(share_id: str) -> str:
    return f"{_public_site_base()}/s/{share_id}"


def _short_url(share_id: str) -> str:
    return _share_url(share_id)


def _validate_grok_fields(fields: dict) -> None:
    adapter = fields.get("gen_adapter")
    if adapter not in {None, "grok_imagine"}:
        return
    if fields.get("gen_adapter") == "grok_imagine" or fields.get("source_type") in {
        "still",
        "onesheet",
    }:
        from app.gen.clients.grok_imagine import validate_grok_job_fields

        validate_grok_job_fields(fields)


def _validate_gen_prompt(
    user_text: str | None,
    output_mode: str | None,
    gen_adapter: str | None,
) -> None:
    if not user_text or not _needs_external_gen(
        output_mode, gen_adapter=gen_adapter
    ):
        return
    if not gen_adapter:
        return
    info = _load_capabilities().get("adapters", {}).get(gen_adapter, {})
    if not info.get("prompt_supported"):
        return
    max_len = int(info.get("prompt_max_length", 500))
    if len(user_text) > max_len:
        label = info.get("label", gen_adapter)
        raise ValueError(f"prompt exceeds {max_len} characters for {label}")


def _validate_template_fields(
    template_id: str,
    style_id: str,
    aspect: str,
    user_text: str | None,
    *,
    output_mode: str | None = None,
    gen_adapter: str | None = None,
    source_type: str | None = None,
) -> None:
    template = get_template(template_id)
    if not template:
        raise ValueError(f"Unknown template: {template_id}")
    styles = {style["id"] for style in template.get("styles", [])}
    if style_id not in styles:
        if _needs_external_gen(
            output_mode,
            gen_adapter=gen_adapter,
            source_type=source_type,
        ):
            from app.gen.clients.common import style_prompt_fragment

            if style_prompt_fragment(style_id):
                pass
            else:
                raise ValueError(f"Invalid style_id for template {template_id}")
        else:
            raise ValueError(f"Invalid style_id for template {template_id}")
    aspects = set(template.get("aspects", []))
    if aspects and aspect not in aspects:
        raise ValueError(f"Invalid aspect. Allowed: {', '.join(sorted(aspects))}")
    user_text_cfg = template.get("userText")
    if (
        user_text_cfg
        and user_text_cfg.get("required")
        and not user_text
        and not _needs_external_gen(
            output_mode, gen_adapter=gen_adapter, source_type=source_type
        )
    ):
        raise ValueError("user_text is required for this template")
    if user_text_cfg and user_text and not _needs_external_gen(
        output_mode, gen_adapter=gen_adapter, source_type=source_type
    ):
        max_len = int(user_text_cfg.get("maxLength", 200))
        if len(user_text) > max_len:
            raise ValueError(f"user_text exceeds {max_len} characters")


def _validate_extend_parent(parent: dict, visitor_id: str) -> str:
    if parent.get("visitor_id") != visitor_id:
        raise PermissionError("Not your remix")
    if parent.get("status") != FanJobStatus.COMPLETE.value:
        raise ValueError("Parent job not complete")
    key = (parent.get("outputs") or [""])[0]
    if not isinstance(key, str) or not key.startswith(f"fan/{parent['fan_job_id']}/"):
        raise ValueError("Invalid parent output")
    if parent.get("output_mode") not in {"animated", "long_remix"}:
        raise ValueError("Extend only supported for Grok video remixes")
    return key


def _build_extend_fields(body: FanJobIn, parent: dict, parent_output_key: str) -> dict:
    fields = {key: parent.get(key) for key in _EXTEND_PARENT_COPY_KEYS if parent.get(key) is not None}
    if body.user_text is not None:
        fields["user_text"] = validate_user_text(body.user_text)
    if body.gen_extend_sec is not None:
        fields["gen_extend_sec"] = body.gen_extend_sec
    if body.gen_target_sec is not None:
        fields["gen_target_sec"] = body.gen_target_sec
    if body.guided_prompt is not None:
        guided_prompt = (body.guided_prompt or "").strip() or None
        if guided_prompt and len(guided_prompt) > 380:
            raise ValueError("guided_prompt exceeds 380 characters")
        fields["guided_prompt"] = guided_prompt
    fields["gen_adapter"] = "grok_imagine"
    fields["extend_parent_output_key"] = parent_output_key
    fields.pop("start_tc", None)
    fields.pop("end_tc", None)
    _validate_gen_prompt(
        fields.get("user_text"),
        fields.get("output_mode"),
        fields.get("gen_adapter"),
    )
    _validate_grok_fields(fields)
    return fields


def _fields_for_job(
    body: FanJobIn,
    *,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> dict:
    if body.source_job_id:
        from app.fan.visitor import require_visitor_id

        visitor_id = require_visitor_id(cookie_header)
        parent_id = body.source_job_id.strip()
        if not _JOB_ID_RE.fullmatch(parent_id):
            raise ValueError("Invalid parent job id")
        parent = _load_item(parent_id)
        if not parent:
            raise ValueError("Parent job not found")
        parent_output_key = _validate_extend_parent(parent, visitor_id)
        parent_depth = int(parent.get("chain_depth") or 0)
        if parent_depth >= MAX_CHAIN_DEPTH:
            raise ValueError("Remix chain depth limit reached")
        fields = _build_extend_fields(body, parent, parent_output_key)
        fields["_extend_meta"] = {
            "source_job_id": parent["fan_job_id"],
            "root_job_id": parent.get("root_job_id") or parent["fan_job_id"],
            "chain_depth": parent_depth + 1,
        }
        return fields
    return _validate_request(
        body,
        cookie_header=cookie_header,
        decoder_header=decoder_header,
    )


def _validate_request(
    body: FanJobIn,
    *,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> dict:
    unlocked = decoder_unlocked(cookie_header=cookie_header, decoder_header=decoder_header)
    user_text = validate_user_text(body.user_text)

    if body.workflow == "guided":
        from app.fan.guided_remix import resolve_guided_job

        guided_prompt = (body.guided_prompt or "").strip() or None
        if guided_prompt and len(guided_prompt) > 380:
            raise ValueError("guided_prompt exceeds 380 characters")
        fields = resolve_guided_job(
            body.guided_preset_id or "",
            scope_id=body.guided_scope,
            scene_id=body.scene_id,
            aspect=body.aspect,
            user_text=user_text,
            guided_prompt=guided_prompt,
            audio_mode=body.audio_mode,
            gen_resolution=body.gen_resolution,
            decoder_unlocked=unlocked,
        )
        _validate_template_fields(
            fields["template_id"],
            fields["style_id"],
            fields["aspect"],
            fields.get("user_text"),
            output_mode=fields.get("output_mode"),
            gen_adapter=fields.get("gen_adapter"),
            source_type=fields.get("source_type"),
        )
        _validate_gen_prompt(user_text, fields.get("output_mode"), fields.get("gen_adapter"))
        _validate_grok_fields(fields)
        return fields

    if body.preset_id:
        fields = resolve_preset_job(
            body.preset_id,
            user_text=user_text,
            output_mode=body.output_mode,
            audio_mode=body.audio_mode,
            gen_adapter=body.gen_adapter,
            start_tc=body.start_tc,
            end_tc=body.end_tc,
            decoder_unlocked=unlocked,
        )
        _validate_template_fields(
            fields["template_id"],
            fields["style_id"],
            fields["aspect"],
            user_text,
            output_mode=fields.get("output_mode"),
            gen_adapter=fields.get("gen_adapter"),
            source_type=fields.get("source_type"),
        )
        _validate_gen_prompt(user_text, fields.get("output_mode"), fields.get("gen_adapter"))
        fields["user_text"] = user_text
        fields["gen_resolution"] = body.gen_resolution
        fields["gen_target_sec"] = body.gen_target_sec
        fields["gen_extend_sec"] = body.gen_extend_sec
        _validate_grok_fields(fields)
        return fields

    if body.workflow in {"custom", "quick"}:
        fields = resolve_custom_job(
            source_type=body.source_type or "still",
            asset_id=body.asset_id or "",
            template_id=body.template_id or "",
            style_id=body.style_id or "",
            aspect=body.aspect,
            user_text=user_text,
            output_mode=body.output_mode,
            audio_mode=body.audio_mode,
            gen_adapter=body.gen_adapter,
            gen_target_sec=body.gen_target_sec,
            gen_extend_sec=body.gen_extend_sec,
            start_tc=body.start_tc,
            end_tc=body.end_tc,
            decoder_unlocked=unlocked,
            workflow=body.workflow or "custom",
        )
        if fields.get("source_type") in {"still", "onesheet"} and fields.get("output_mode") in {
            "static",
            "animated",
        }:
            fields["gen_adapter"] = body.gen_adapter or "grok_imagine"
        _validate_template_fields(
            fields["template_id"],
            fields["style_id"],
            fields["aspect"],
            user_text,
            output_mode=fields.get("output_mode"),
            gen_adapter=fields.get("gen_adapter"),
            source_type=fields.get("source_type"),
        )
        from app.fan.remix_prompt import enrich_custom_remix_prompt, needs_remix_llm

        if needs_remix_llm(fields):
            enrich_custom_remix_prompt(fields)
        _validate_gen_prompt(fields.get("user_text"), fields.get("output_mode"), fields.get("gen_adapter"))
        fields["gen_resolution"] = body.gen_resolution
        _validate_grok_fields(fields)
        return fields

    template_id = body.template_id or ""
    style_id = body.style_id or ""
    _validate_template_fields(
        template_id,
        style_id,
        body.aspect,
        user_text,
        output_mode=body.output_mode,
    )
    _validate_gen_prompt(user_text, body.output_mode, body.gen_adapter)

    if get_template(template_id).get("requiresScene"):
        if not body.scene_id:
            raise ValueError("scene_id is required for this template")
        if not get_scene(body.scene_id):
            raise ValueError(f"Unknown scene_id: {body.scene_id}")
    elif get_template(template_id).get("sources"):
        if not resolve_source(template_id, body.source_id):
            raise ValueError("Invalid source_id for template")

    return {
        "template_id": template_id,
        "style_id": style_id,
        "source_id": body.source_id,
        "scene_id": body.scene_id,
        "aspect": body.aspect,
        "user_text": user_text,
        "output_mode": body.output_mode or "static",
        "audio_mode": body.audio_mode or "retain_if_supported",
        "gen_adapter": body.gen_adapter,
        "gen_resolution": body.gen_resolution,
        "utm_source": body.utm_source,
        "utm_medium": body.utm_medium,
        "utm_campaign": body.utm_campaign,
    }


def _dynamo_value(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _dynamo_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_dynamo_value(item) for item in value]
    return value


def _serialize(item: dict) -> dict:
    return {
        "fan_job_id": item["fan_job_id"],
        "template_id": item["template_id"],
        "style_id": item["style_id"],
        "status": item["status"],
        "created_at": item["created_at"],
        "source_id": item.get("source_id"),
        "scene_id": item.get("scene_id"),
        "aspect": item.get("aspect"),
        "user_text": item.get("user_text"),
        "client_ip": item.get("client_ip"),
        "outputs": item.get("outputs", []),
        "output_type": item.get("output_type"),
        "preview_url": item.get("preview_url"),
        "share_id": item.get("share_id"),
        "share_url": item.get("share_url"),
        "message": item.get("message"),
        "preset_id": item.get("preset_id"),
        "workflow": item.get("workflow"),
        "guided_preset_id": item.get("guided_preset_id"),
        "guided_scope": item.get("guided_scope"),
        "source_type": item.get("source_type"),
        "catalog_asset_id": item.get("catalog_asset_id"),
        "source_key": item.get("source_key"),
        "output_mode": item.get("output_mode"),
        "audio_mode": item.get("audio_mode"),
        "gen_adapter": item.get("gen_adapter"),
        "gen_resolution": item.get("gen_resolution"),
        "gen_target_sec": item.get("gen_target_sec"),
        "gen_extend_sec": item.get("gen_extend_sec"),
        "start_tc": item.get("start_tc"),
        "end_tc": item.get("end_tc"),
        "duration_sec": _dynamo_value(item.get("duration_sec")),
        "utm_source": item.get("utm_source"),
        "utm_medium": item.get("utm_medium"),
        "utm_campaign": item.get("utm_campaign"),
        "external_job_id": item.get("external_job_id"),
        "external_timeout_sec": item.get("external_timeout_sec"),
        "external_started_at": item.get("external_started_at"),
        "external_deadline_at": item.get("external_deadline_at"),
        "grok_chain": _dynamo_value(item.get("grok_chain")),
        "kling_chain": _dynamo_value(item.get("kling_chain")),
        "visitor_id": item.get("visitor_id"),
        "source_job_id": item.get("source_job_id"),
        "root_job_id": item.get("root_job_id"),
        "chain_depth": item.get("chain_depth"),
        "extend_parent_output_key": item.get("extend_parent_output_key"),
        "character_refs": item.get("character_refs"),
    }


def _deserialize(item: dict) -> dict:
    out = dict(item)
    duration = out.get("duration_sec")
    if isinstance(duration, Decimal):
        out["duration_sec"] = float(duration)
    return out


def _save(item: dict) -> None:
    payload = _serialize(item)
    if settings.use_dynamodb:
        table = _dynamodb_table()
        table.put_item(Item=payload)
    else:
        _memory_jobs[item["fan_job_id"]] = payload


def _load_item(fan_job_id: str) -> dict | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.get_item(Key={"fan_job_id": fan_job_id})
        item = response.get("Item")
        return _deserialize(item) if item else None
    raw = _memory_jobs.get(fan_job_id)
    return _deserialize(raw) if raw else None


def _schedule_fan_job_processing(fan_job_id: str) -> None:
    if not settings.use_dynamodb:
        return
    function_name = os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "").strip()
    if not function_name:
        logger.warning("fan job %s queued but AWS_LAMBDA_FUNCTION_NAME is unset", fan_job_id)
        return
    try:
        import boto3

        client = boto3.client("lambda", region_name=settings.aws_region)
        client.invoke(
            FunctionName=function_name,
            InvocationType="Event",
            Payload=json.dumps(
                {"maliburoad_action": "process_fan_job", "fan_job_id": fan_job_id}
            ),
        )
    except Exception:
        logger.exception("async fan job dispatch failed for %s", fan_job_id)


def process_fan_job_by_id(fan_job_id: str) -> None:
    item = _load_item(fan_job_id)
    if not item:
        logger.warning("process_fan_job_by_id: unknown job %s", fan_job_id)
        return
    if item["status"] not in {
        FanJobStatus.QUEUED.value,
        FanJobStatus.RUNNING.value,
    }:
        return
    try:
        _maybe_process(item)
    except Exception as exc:
        logger.exception("async fan job %s failed", fan_job_id)
        item = _load_item(fan_job_id) or item
        if item["status"] in {
            FanJobStatus.QUEUED.value,
            FanJobStatus.RUNNING.value,
        }:
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
            _save(item)


def _grok_progress_out(item: dict) -> GrokProgressOut | None:
    from app.gen.clients.grok_imagine import grok_progress_from_item

    snapshot = grok_progress_from_item(item)
    if not snapshot:
        return None
    return GrokProgressOut(**snapshot)


def infer_prompt_source(fields: dict) -> str:
    from app.gen.clients.common import style_prompt_fragment

    workflow = (fields.get("workflow") or "").strip()
    if workflow == "guided" or (fields.get("guided_prompt") or "").strip():
        return "guided"
    user_text = (fields.get("user_text") or "").strip()
    style_id = (fields.get("style_id") or "").strip()
    style_frag = style_prompt_fragment(style_id) if style_id else None
    if user_text and not style_frag:
        return "user_text"
    if style_id and not user_text:
        return "style_pack"
    if fields.get("template_id"):
        return "template"
    return "default"


def _resolved_prompt_for_plan(fields: dict) -> tuple[str | None, str | None, int | None]:
    adapter = fields.get("gen_adapter")
    if adapter not in {None, "grok_imagine"}:
        return None, None, None
    mode = fields.get("output_mode")
    if mode not in {"animated", "long_remix", "static"}:
        return None, None, None
    from app.gen.clients.common import build_prompt

    prompt = build_prompt(fields)
    source = infer_prompt_source(fields)
    max_len = 500 if mode == "static" else 380
    return prompt, source, max_len


def _missing_live_characters(fields: dict, refs: list[dict]) -> list[str]:
    from app.fan.character_refs import _scene_character_names, _match_character
    from app.fan.catalog import load_fan_catalog

    names = _scene_character_names(fields)
    if not names:
        return []
    catalog = load_fan_catalog()
    characters = (catalog.get("assets") or {}).get("characters") or []
    ref_ids = {r.get("character_id") for r in refs}
    missing = []
    for name in names:
        character = _match_character(characters, name)
        if not character or character.get("id") not in ref_ids:
            missing.append(name)
    return missing


def plan_fan_job(
    body: FanJobIn,
    *,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> FanJobPlanOut:
    fields = _fields_for_job(
        body,
        cookie_header=cookie_header,
        decoder_header=decoder_header,
    )
    from app.fan.character_refs import resolve_character_refs_for_job

    character_refs = resolve_character_refs_for_job(fields)
    if character_refs:
        fields["character_refs"] = character_refs
    prompt, source, max_len = _resolved_prompt_for_plan(fields)
    missing = _missing_live_characters(fields, character_refs)
    return FanJobPlanOut(
        grok_progress=_grok_progress_out(fields) or GrokProgressOut(applicable=False),
        resolved_prompt=prompt,
        prompt_source=source,
        prompt_max_length=max_len,
        character_refs=character_refs or None,
        missing_live_characters=missing or None,
    )


def _to_out(item: dict) -> FanJobOut:
    return FanJobOut(
        fan_job_id=item["fan_job_id"],
        template_id=item["template_id"],
        style_id=item["style_id"],
        status=FanJobStatus(item["status"]),
        created_at=item["created_at"],
        preview_url=item.get("preview_url"),
        share_id=item.get("share_id"),
        share_url=item.get("share_url"),
        output_type=item.get("output_type"),
        outputs=item.get("outputs", []),
        message=item.get("message"),
        preset_id=item.get("preset_id"),
        workflow=item.get("workflow"),
        guided_preset_id=item.get("guided_preset_id"),
        guided_scope=item.get("guided_scope"),
        output_mode=item.get("output_mode"),
        audio_mode=item.get("audio_mode"),
        start_tc=item.get("start_tc"),
        end_tc=item.get("end_tc"),
        duration_sec=item.get("duration_sec"),
        aspect=item.get("aspect"),
        gen_adapter=item.get("gen_adapter"),
        external_job_id=item.get("external_job_id"),
        external_timeout_sec=item.get("external_timeout_sec"),
        external_deadline_at=item.get("external_deadline_at"),
        grok_progress=_grok_progress_out(item),
    )


def _maybe_process(item: dict) -> dict:
    if item["status"] not in {
        FanJobStatus.QUEUED.value,
        FanJobStatus.RUNNING.value,
    }:
        return item

    from app.fan.mezzanine_extract import needs_mezzanine_extract, process_mezzanine_extract_job
    from app.gen.router import dispatch_external_job, needs_external_gen

    if needs_mezzanine_extract(item):
        item["status"] = FanJobStatus.RUNNING.value
        item["message"] = "Extracting scene clip from mezzanine…"
        _save(item)
        try:
            item = process_mezzanine_extract_job(item)
            output_key = item["outputs"][0]
            item["preview_url"] = presigned_preview_url(output_key)
            item["status"] = FanJobStatus.COMPLETE.value
        except Exception as exc:
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
        _save(item)
        return item

    if needs_external_gen(item):
        item["status"] = FanJobStatus.RUNNING.value
        item["message"] = "Preparing source media and submitting to gen adapter…"
        _save(item)
        try:
            item = dispatch_external_job(item)
            if item["status"] not in {
                FanJobStatus.COMPLETE.value,
                FanJobStatus.FAILED.value,
                FanJobStatus.QUEUED_EXTERNAL.value,
            }:
                item["status"] = FanJobStatus.QUEUED_EXTERNAL.value
        except Exception as exc:
            item["status"] = FanJobStatus.FAILED.value
            item["message"] = str(exc)
        _save(item)
        return item

    item["status"] = FanJobStatus.RUNNING.value
    _save(item)

    try:
        item = process_fan_job(item)
        output_key = item["outputs"][0]
        item["preview_url"] = presigned_preview_url(output_key)
        item["status"] = FanJobStatus.COMPLETE.value
    except Exception as exc:
        item["status"] = FanJobStatus.FAILED.value
        item["message"] = str(exc)

    _save(item)
    return item


def enqueue_fan_job(
    body: FanJobIn,
    *,
    client_ip: str | None = None,
    cookie_header: str | None = None,
    decoder_header: str | None = None,
) -> FanJobOut:
    from app.fan.character_refs import resolve_character_refs_for_job
    from app.fan.visitor import require_visitor_id

    check_rate_limit(client_ip or "")
    visitor_id = require_visitor_id(cookie_header)
    fields = _fields_for_job(
        body,
        cookie_header=cookie_header,
        decoder_header=decoder_header,
    )
    extend_meta = fields.pop("_extend_meta", None)
    character_refs = resolve_character_refs_for_job(fields)

    fan_job_id = str(uuid.uuid4())
    share_id = uuid.uuid4().hex[:12]
    item = {
        "fan_job_id": fan_job_id,
        "share_id": share_id,
        "share_url": _short_url(share_id),
        "status": FanJobStatus.QUEUED.value,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "client_ip": client_ip or "",
        "visitor_id": visitor_id,
        **fields,
        "outputs": [],
        "utm_source": body.utm_source,
        "utm_medium": body.utm_medium,
        "utm_campaign": body.utm_campaign,
    }
    if extend_meta:
        item.update(extend_meta)
    if character_refs:
        item["character_refs"] = [
            {
                "character_id": ref["character_id"],
                "display_name": ref["display_name"],
                "views": [
                    {k: v for k, v in view.items() if k != "url"}
                    for view in ref.get("views", [])
                ],
            }
            for ref in character_refs
        ]
    _save(item)
    _schedule_fan_job_processing(fan_job_id)
    # Return immediately — studio polls GET /fan/jobs/{id}.
    # Heavy prep (mezzanine extract + adapter submit) runs in async Lambda invoke.
    return _to_out(item)


def prepare_fan_job_download(
    fan_job_id: str,
) -> tuple[Callable[[], Iterator[bytes]], str, str]:
    job_id = (fan_job_id or "").strip()
    if not _JOB_ID_RE.fullmatch(job_id):
        raise ValueError("Invalid fan job id")
    item = _load_item(job_id)
    if not item or item.get("status") != FanJobStatus.COMPLETE.value:
        raise ValueError("Fan job not found or not complete")
    outputs = item.get("outputs") or []
    if not outputs or not isinstance(outputs[0], str):
        raise ValueError("Fan job has no output file")
    return stream_derived_download(
        outputs[0],
        job_id=job_id,
        output_type=item.get("output_type"),
    )


def get_fan_job(fan_job_id: str, *, process: bool = True) -> FanJobOut | None:
    item = _load_item(fan_job_id)
    if not item:
        return None
    if process:
        if item["status"] == FanJobStatus.QUEUED_EXTERNAL.value:
            from app.gen.live_dispatch import maybe_poll_external_job

            item = maybe_poll_external_job(item)
        elif not settings.use_dynamodb and item["status"] in {
            FanJobStatus.QUEUED.value,
            FanJobStatus.RUNNING.value,
        }:
            item = _maybe_process(item)
    return _to_out(item)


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


def _list_all_fan_jobs() -> list[dict]:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        items: list[dict] = []
        response = table.scan()
        items.extend(response.get("Items", []))
        while "LastEvaluatedKey" in response:
            response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))
        return [_deserialize(item) for item in items]
    return [_deserialize(item) for item in _memory_jobs.values()]


VISITOR_HISTORY_GSI = "visitor_id-created_at-index"


def _list_visitor_jobs_via_gsi(visitor_id: str) -> list[dict] | None:
    """Query visitor history by GSI; returns None when index is unavailable."""
    if not settings.use_dynamodb:
        return None
    table = _dynamodb_table()
    items: list[dict] = []
    kwargs = {
        "IndexName": VISITOR_HISTORY_GSI,
        "KeyConditionExpression": "visitor_id = :vid",
        "ExpressionAttributeValues": {":vid": visitor_id},
        "ScanIndexForward": False,
    }
    try:
        response = table.query(**kwargs)
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        if code in {"ValidationException", "ResourceNotFoundException"}:
            logger.info("visitor history GSI unavailable — falling back to scan")
            return None
        raise
    items.extend(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = table.query(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
        items.extend(response.get("Items", []))
    return [_deserialize(item) for item in items]


def list_visitor_job_history(
    visitor_id: str,
    *,
    limit: int = 20,
    cursor: str | None = None,
) -> FanJobHistoryOut:
    limit = max(1, min(limit, 50))
    items = _list_visitor_jobs_via_gsi(visitor_id)
    if items is None:
        items = [item for item in _list_all_fan_jobs() if item.get("visitor_id") == visitor_id]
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


def get_fan_job_record(share_id: str) -> dict | None:
    if settings.use_dynamodb:
        table = _dynamodb_table()
        response = table.scan(
            FilterExpression="share_id = :sid",
            ExpressionAttributeValues={":sid": share_id},
        )
        items = response.get("Items", [])
        if not items:
            response = table.get_item(Key={"fan_job_id": share_id})
            item = response.get("Item")
            return dict(item) if item else None
        return dict(items[0])

    for item in _memory_jobs.values():
        if item.get("share_id") == share_id or item.get("fan_job_id") == share_id:
            return dict(item)
    return None