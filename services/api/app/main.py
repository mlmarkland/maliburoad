import os

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.creative.jobs import CreativeJobIn, CreativeJobOut, enqueue_job, get_job, list_jobs
from app.creative.upload import get_presigned_upload_url
from app.events import list_events, log_event
from app.place.adapters import adapter_status
from app.place.channels import PRIVATE_CHANNELS, SOCIAL_CHANNELS, all_channels
from app.ops.fan_gallery import (
    create_bundle_from_fan_job,
    get_ops_fan_job_preview,
    list_ops_fan_jobs,
)
from app.ops.agent_curation_actions import router as agent_curation_router
from app.ops.avn_voice import router as avn_voice_router
from app.ops.film_intel import router as film_intel_router
from app.ops.operator_auth import require_operator_token
from app.place.hitl import (
    BundleStatus,
    PlacementBundleIn,
    PlacementBundleOut,
    PlacementBundleUpdate,
    approve_and_push,
    create_bundle,
    get_bundle,
    list_bundles,
    reject_bundle,
    update_bundle,
)
from app.fan.catalog import list_scenes, list_templates
from app.fan.catalog_api import (
    asset_thumb_url,
    asset_timeline,
    batch_thumb_urls,
    browse_facets,
    browse_summary,
    list_assets,
    list_catalog,
    list_hero_seo_pages,
    list_presets,
)
from app.fan.fan_job_history import FanJobHistoryOut, list_visitor_job_history
from app.fan.jobs import (
    FanJobIn,
    FanJobOut,
    FanJobPlanOut,
    enqueue_fan_job,
    get_fan_job,
    plan_fan_job,
    prepare_fan_job_download,
)
from app.fan.share import prepare_fan_share_card, share_landing_html
from app.scorecard import compute_scorecard
from app.router import build_redirect

app = FastAPI(title="Malibu Road API", version="0.1.0")
app.include_router(film_intel_router)
app.include_router(agent_curation_router)
app.include_router(avn_voice_router)

def _cors_origins() -> list[str]:
    raw = settings.cors_origins.strip()
    if not raw or raw == "*":
        return ["*"]
    parts = []
    for chunk in raw.replace(";", ",").split(","):
        origin = chunk.strip()
        if origin:
            parts.append(origin)
    return parts


origins = _cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EventIn(BaseModel):
    event_type: str
    page: str | None = None
    referrer: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    utm_content: str | None = None
    platform: str | None = None
    segment: str | None = None
    comp: str | None = None
    site: str | None = None


class EventOut(BaseModel):
    event_id: str
    timestamp: str
    event_type: str


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "maliburoad-api",
        "canonical_url": settings.canonical_url,
    }


@app.get("/r/watch")
def watch_redirect(
    request: Request,
    platform: str = Query("tubi", pattern="^(tubi|amazon)$"),
    utm_source: str = Query("organic"),
    utm_medium: str = Query("organic"),
    utm_campaign: str = Query(""),
    utm_content: str = Query(""),
):
    country = request.headers.get("cf-ipcountry", "US")
    try:
        destination, _ = build_redirect(
            platform=platform,
            country=country,
            utm_source=utm_source,
            utm_medium=utm_medium,
            utm_campaign=utm_campaign,
            utm_content=utm_content,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return RedirectResponse(url=destination, status_code=302)


@app.post("/events", response_model=EventOut)
def create_event(body: EventIn):
    record = log_event(body.model_dump(exclude_none=True))
    return EventOut(
        event_id=record["event_id"],
        timestamp=record["timestamp"],
        event_type=record["event_type"],
    )


@app.get("/events/recent")
def recent_events(limit: int = Query(50, ge=1, le=200)):
    return {"events": list_events(limit=limit)}


# --- Ops / scorecard ---


class ScorecardWeights(BaseModel):
    tubi: float = Field(0.6, ge=0, le=1)
    amazon: float = Field(0.4, ge=0, le=1)


class OpsMetadataPatch(BaseModel):
    marketing_blurb: str | None = None
    decode_blurb: str | None = None
    director: str | None = None
    suggested_title: str | None = None
    characters: list[str] | None = None
    cast: list[str] | None = None
    mood_tags: list[str] | None = None
    locations: list[str] | None = None
    scene_type: str | None = None


class OpsFlagsPatch(BaseModel):
    pinned_as_preset_still: bool | None = None
    pinned_as_preset_onesheet: bool | None = None
    pinned_as_preset_scene: bool | None = None
    sort_order: int | None = None
    needs_review: bool | None = None
    hero_scene: bool | None = None
    hero_rank: int | None = None
    seo_slug: str | None = None
    seo_published: bool | None = None


class OpsAssetPatch(BaseModel):
    title: str | None = None
    is_spoiler: bool | None = None
    start_tc: str | None = None
    end_tc: str | None = None
    ops: OpsFlagsPatch | None = None
    metadata: OpsMetadataPatch | None = None


class OpsFilmActsPatch(BaseModel):
    act_ends: list[str] = Field(..., min_length=3, max_length=3)


class OpsHeroPatch(BaseModel):
    title: str | None = None
    mark_reviewed: bool | None = None
    ops: OpsFlagsPatch | None = None
    metadata: OpsMetadataPatch | None = None


class GenIntegrationIn(BaseModel):
    api_key: str = Field(..., min_length=4)
    secret_key: str | None = None


class GenSettingsIn(BaseModel):
    gen_mode: str = Field(..., pattern="^(stub|live)$")


@app.get("/ops/scorecard")
def ops_scorecard(
    limit: int = Query(500, ge=1, le=2000),
    tubi_weight: float | None = Query(None, ge=0, le=1),
    amazon_weight: float | None = Query(None, ge=0, le=1),
):
    events = list_events(limit=limit)
    weights = None
    if tubi_weight is not None or amazon_weight is not None:
        weights = {
            "tubi": tubi_weight if tubi_weight is not None else 0.6,
            "amazon": amazon_weight if amazon_weight is not None else 0.4,
        }
    scorecard = compute_scorecard(events, weights=weights)
    return {
        **scorecard,
        "recent_events": events[:25],
    }


# --- Ops / operator (authenticated adapter surface) ---


@app.get("/ops/operator/scorecard")
def ops_operator_scorecard(
    _: None = Depends(require_operator_token),
    limit: int = Query(500, ge=1, le=2000),
    tubi_weight: float | None = Query(None, ge=0, le=1),
    amazon_weight: float | None = Query(None, ge=0, le=1),
):
    return ops_scorecard(
        limit=limit,
        tubi_weight=tubi_weight,
        amazon_weight=amazon_weight,
    )


@app.get("/ops/operator/catalog/hero")
def ops_operator_catalog_hero(_: None = Depends(require_operator_token)):
    return ops_catalog_hero()


@app.get("/ops/operator/catalog/enrichment/summary")
def ops_operator_enrichment_summary(_: None = Depends(require_operator_token)):
    return ops_enrichment_summary()


@app.get("/ops/operator/catalog/characters")
def ops_operator_catalog_characters(_: None = Depends(require_operator_token)):
    return ops_catalog_characters()


@app.get("/ops/connectivity/harness-inbox")
def ops_harness_hitl_inbox():
    from app.connectivity import load_harness_hitl_inbox

    return load_harness_hitl_inbox()


@app.post("/ops/connectivity/pointer-event")
def ops_publish_pointer_event(
    vertical: str = Query("malibu"),
    pointer: str = Query(...),
    status: str = Query("updated"),
):
    raise HTTPException(
        status_code=410,
        detail=(
            "Deprecated: use markland-makato-harness/scripts/publish-pointer-event.ps1 "
            "for corporate PointerChanged publishes (D2b governance)."
        ),
    )


# --- Ops catalog + gen integrations (PR-11f) ---


@app.get("/ops/catalog")
def ops_catalog_summary():
    from app.ops.catalog import ops_catalog_summary as summary

    return summary()


@app.get("/ops/catalog/assets")
def ops_catalog_assets(
    type: str | None = Query(None, alias="type", pattern="^(still|onesheet|scene|trailer)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    q: str | None = Query(None, max_length=120),
    needs_review: bool | None = Query(None),
):
    from app.ops.catalog import list_ops_assets

    return list_ops_assets(
        asset_type=type,
        limit=limit,
        offset=offset,
        q=q,
        needs_review=needs_review,
    )


@app.get("/ops/catalog/assets/{asset_id}")
def ops_catalog_asset(asset_id: str):
    from app.ops.catalog import get_ops_asset

    try:
        return get_ops_asset(asset_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/ops/catalog/assets/{asset_id}")
def ops_patch_catalog_asset(asset_id: str, body: OpsAssetPatch):
    from app.ops.catalog import patch_ops_asset

    patch = body.model_dump(exclude_none=True)
    if body.ops:
        patch["ops"] = body.ops.model_dump(exclude_none=True)
    if body.metadata:
        patch["metadata"] = body.metadata.model_dump(exclude_none=True)
    try:
        return patch_ops_asset(asset_id, patch)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/catalog/film")
def ops_catalog_film():
    from app.ops.catalog import ops_film_structure

    return ops_film_structure()


@app.patch("/ops/catalog/film")
def ops_patch_catalog_film(body: OpsFilmActsPatch):
    from app.ops.catalog import patch_ops_film_acts

    try:
        return patch_ops_film_acts(act_ends=body.act_ends)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/catalog/hero")
def ops_catalog_hero():
    from app.ops.hero import bootstrap_hero_scenes, hero_summary

    summary = hero_summary()
    if summary["hero_count"] < 30:
        return bootstrap_hero_scenes()
    return summary


@app.post("/ops/catalog/hero/bootstrap")
def ops_catalog_hero_bootstrap(force: bool = Query(False)):
    from app.ops.hero import bootstrap_hero_scenes

    return bootstrap_hero_scenes(force=force)


@app.patch("/ops/catalog/hero/{asset_id}")
def ops_patch_catalog_hero(asset_id: str, body: OpsHeroPatch):
    from app.ops.hero import patch_hero_scene

    patch = body.model_dump(exclude_none=True)
    if body.ops:
        patch["ops"] = body.ops.model_dump(exclude_none=True)
    if body.metadata:
        patch["metadata"] = body.metadata.model_dump(exclude_none=True)
    try:
        return patch_hero_scene(asset_id, patch)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/catalog/characters/suggest")
def ops_catalog_characters_suggest(q: str = Query(""), limit: int = Query(8, ge=1, le=20)):
    from app.ops.character_suggest import suggest_character_names

    return suggest_character_names(q=q, limit=limit)


@app.post("/ops/catalog/scenes/{scene_id}/suggest-characters")
def ops_catalog_scene_suggest_characters(scene_id: str):
    from app.ops.character_suggest import suggest_scene_characters

    try:
        return suggest_scene_characters(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/ops/catalog/characters")
def ops_catalog_characters():
    from app.ops.characters import list_characters

    return list_characters()


@app.post("/ops/catalog/characters/bootstrap")
def ops_catalog_characters_bootstrap():
    from app.ops.characters import bootstrap_characters_from_enrichment

    return bootstrap_characters_from_enrichment()


@app.post("/ops/catalog/characters/import-bible")
def ops_catalog_characters_import_bible(replace: bool = Query(True)):
    from app.ops.characters import import_cast_bible

    try:
        return import_cast_bible(replace=replace)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/catalog/characters/{character_id}")
def ops_catalog_character(character_id: str):
    from app.ops.characters import get_character

    try:
        return get_character(character_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class OpsCharacterPatch(BaseModel):
    action: str = Field(..., min_length=1)
    slot_id: str | None = None
    lens_class: str | None = None
    source_key: str | None = None
    scene_id: str | None = None
    timecode: str | None = None
    source_scenes: list[str] | None = None
    source: str | None = None
    tier: str | None = None
    derived_from_slot_id: str | None = None


class OpsCharacterGenerateSyntheticsIn(BaseModel):
    tier: str = Field(default="B", min_length=1)


class OpsCharacterPresignIn(BaseModel):
    slot_id: str = Field(..., min_length=1)
    lens_class: str | None = None
    content_type: str = "image/jpeg"


@app.post("/ops/catalog/characters/{character_id}/presign-upload")
def ops_character_presign_upload(character_id: str, body: OpsCharacterPresignIn):
    from app.ops.characters import presign_character_upload

    try:
        return presign_character_upload(
            character_id,
            slot_id=body.slot_id,
            lens_class=body.lens_class,
            content_type=body.content_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/ops/catalog/characters/{character_id}")
def ops_patch_catalog_character(character_id: str, body: OpsCharacterPatch):
    from app.ops.characters import patch_character

    try:
        return patch_character(character_id, body.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/ops/catalog/characters/{character_id}/generate-synthetics")
def ops_character_generate_synthetics(character_id: str, body: OpsCharacterGenerateSyntheticsIn):
    from app.ops.characters import generate_synthetics

    try:
        return generate_synthetics(character_id, tier=body.tier)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class OpsViewportMarkHeroIn(BaseModel):
    timecode: str = Field(..., min_length=8)
    start_tc: str | None = None
    end_tc: str | None = None
    title: str | None = Field(None, max_length=120)


class OpsViewportCaptureFrameIn(BaseModel):
    timecode: str = Field(..., min_length=8)
    character_id: str = Field(..., min_length=1)
    slot_id: str = Field(..., min_length=1)
    lens_class: str | None = None


@app.get("/ops/catalog/viewport")
def ops_catalog_viewport():
    from app.ops.viewport import viewport_playback

    try:
        return viewport_playback()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/ops/catalog/viewport/mark-hero")
def ops_viewport_mark_hero(body: OpsViewportMarkHeroIn):
    from app.ops.viewport import mark_hero_at_playhead

    try:
        return mark_hero_at_playhead(
            timecode=body.timecode,
            start_tc=body.start_tc,
            end_tc=body.end_tc,
            title=body.title,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/ops/catalog/viewport/capture-frame")
def ops_viewport_capture_frame(body: OpsViewportCaptureFrameIn):
    from app.ops.viewport import capture_frame_at_timecode

    try:
        return capture_frame_at_timecode(
            timecode=body.timecode,
            character_id=body.character_id,
            slot_id=body.slot_id,
            lens_class=body.lens_class,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class OpsEnrichmentStubIn(BaseModel):
    act: int | None = Field(None, ge=1, le=3)
    segment: int | None = Field(None, ge=1, le=3)
    scene_ids: list[str] | None = None
    max_count: int = Field(50, ge=1, le=50)


@app.get("/ops/catalog/enrichment/summary")
def ops_enrichment_summary():
    from app.ops.enrichment import enrichment_summary

    return enrichment_summary()


@app.get("/ops/catalog/enrichment/queue")
def ops_enrichment_queue(
    act: int | None = Query(None, ge=1, le=3),
    segment: int | None = Query(None, ge=1, le=3),
    needs_review: bool | None = Query(None),
    hero_only: bool = Query(False),
    q: str | None = Query(None, max_length=120),
    limit: int = Query(40, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    from app.ops.enrichment import enrichment_queue

    return enrichment_queue(
        act=act,
        segment=segment,
        needs_review=needs_review,
        hero_only=hero_only,
        q=q,
        limit=limit,
        offset=offset,
    )


@app.post("/ops/catalog/enrichment/apply-stubs")
def ops_enrichment_apply_stubs(body: OpsEnrichmentStubIn):
    from app.ops.enrichment import apply_stub_enrichment

    try:
        return apply_stub_enrichment(
            act=body.act,
            segment=body.segment,
            scene_ids=body.scene_ids,
            max_count=body.max_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/integrations")
def ops_integrations():
    from app.gen.adapters import list_integrations

    return list_integrations()


@app.put("/ops/integrations/settings")
def ops_put_integration_settings(body: GenSettingsIn):
    from app.gen.adapters import save_gen_settings

    try:
        return save_gen_settings(gen_mode_value=body.gen_mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/ops/integrations/{adapter_id}")
def ops_put_integration(adapter_id: str, body: GenIntegrationIn):
    from app.gen.adapters import save_integration_key

    try:
        return save_integration_key(adapter_id, body.api_key, secret_key=body.secret_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/ops/integrations/{adapter_id}")
def ops_delete_integration(adapter_id: str):
    from app.gen.adapters import delete_integration_key

    try:
        return delete_integration_key(adapter_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- OPS fan gallery (staff-pick viewport) ---


@app.get("/ops/fan-jobs")
def ops_fan_jobs(
    days: int = Query(30, ge=1, le=90),
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = Query(None),
    status: str | None = Query(None),
    workflow: str | None = Query(None),
):
    try:
        return list_ops_fan_jobs(
            days=days,
            limit=limit,
            cursor=cursor,
            status=status,
            workflow=workflow,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/ops/fan-jobs/{fan_job_id}/preview")
def ops_fan_job_preview(fan_job_id: str):
    try:
        return get_ops_fan_job_preview(fan_job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/ops/fan-jobs/{fan_job_id}/thumb")
def ops_fan_job_thumb(fan_job_id: str):
    from fastapi.responses import Response

    from app.ops.fan_gallery import stream_ops_fan_job_thumb

    try:
        body, mime = stream_ops_fan_job_thumb(fan_job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=body,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=300"},
    )


# --- Creative plane (GenAI transform stubs) ---


class UploadUrlOut(BaseModel):
    upload_url: str
    key: str
    bucket: str
    expires_in: int


@app.get("/creative/upload-url", response_model=UploadUrlOut)
def creative_upload_url(
    key: str = Query(..., min_length=1, max_length=1024),
    content_type: str | None = Query(None),
):
    try:
        return get_presigned_upload_url(key=key, content_type=content_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/creative/jobs", response_model=CreativeJobOut)
def create_creative_job(body: CreativeJobIn):
    try:
        return enqueue_job(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/creative/jobs")
def creative_jobs(limit: int = Query(20, ge=1, le=100)):
    return {"jobs": list_jobs(limit=limit)}


@app.get("/creative/jobs/{job_id}", response_model=CreativeJobOut)
def creative_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


# --- Placement plane (HITL + channel stubs) ---


@app.get("/place/channels")
def place_channels():
    return {
        "social": SOCIAL_CHANNELS,
        "private": PRIVATE_CHANNELS,
        "all": all_channels(),
    }


@app.get("/place/adapters/status")
def place_adapters_status():
    return adapter_status()


@app.get("/place/bundles")
def placement_bundles(
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
):
    bundle_status = None
    if status:
        try:
            bundle_status = BundleStatus(status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}") from exc
    return {"bundles": list_bundles(limit=limit, status=bundle_status)}


@app.post("/place/bundles", response_model=PlacementBundleOut)
def create_placement_bundle(body: PlacementBundleIn):
    return create_bundle(body)


class FromFanJobIn(BaseModel):
    fan_job_id: str = Field(..., min_length=1)


@app.post("/place/bundles/from-fan-job", response_model=PlacementBundleOut)
def create_placement_bundle_from_fan_job(body: FromFanJobIn):
    try:
        return create_bundle_from_fan_job(body.fan_job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/place/bundles/{bundle_id}", response_model=PlacementBundleOut)
def placement_bundle(bundle_id: str):
    bundle = get_bundle(bundle_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Bundle not found")
    return bundle


@app.patch("/place/bundles/{bundle_id}", response_model=PlacementBundleOut)
def patch_placement_bundle(bundle_id: str, body: PlacementBundleUpdate):
    try:
        return update_bundle(bundle_id, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class RejectIn(BaseModel):
    reason: str = Field(..., min_length=1)


@app.post("/place/bundles/{bundle_id}/approve", response_model=PlacementBundleOut)
def approve_bundle(bundle_id: str):
    try:
        return approve_and_push(bundle_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/place/bundles/{bundle_id}/reject", response_model=PlacementBundleOut)
def reject_placement_bundle(bundle_id: str, body: RejectIn):
    try:
        return reject_bundle(bundle_id, body.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# --- Fan studio (consumer GenAI share lane) ---


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return ""


ALLOWED_FAN_EVENTS = frozenset(
    {
        "fan_share_click",
        "fan_download_click",
        "fan_studio_watch_click",
        "fan_job_complete",
        "fan_studio_visit",
        "fan_guided_create",
        "fan_extend_remix",
        "fan_full_film_remix_start",
        "fan_full_film_remix_complete",
        "fan_scene_lander_visit",
        "fan_prompt_preview_view",
    }
)


class FanEventIn(BaseModel):
    event_type: str = Field(..., min_length=1)
    fan_job_id: str | None = None
    source_job_id: str | None = None
    channel: str | None = None
    workflow: str | None = None
    guided_preset_id: str | None = None
    guided_scope: str | None = None
    output_mode: str | None = None
    scene_id: str | None = None
    template_id: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None


@app.get("/fan/templates")
def fan_templates():
    return list_templates()


@app.get("/fan/catalog")
def fan_catalog(lite: bool = Query(False)):
    return list_catalog(lite=lite)


@app.get("/fan/presets")
def fan_presets():
    return list_presets()


@app.get("/fan/guided-remix/presets")
def fan_guided_remix_presets(request: Request):
    from app.fan.catalog_api import decoder_unlocked
    from app.fan.guided_remix import list_guided_remix_presets

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    return list_guided_remix_presets(decoder_unlocked=unlocked)


class GuidedPromptIn(BaseModel):
    preset_id: str
    scope_id: str | None = None
    nonce: str | None = None
    user_text: str | None = None


class GuidedSceneIn(BaseModel):
    preset_id: str
    scope_id: str | None = None
    scene_id: str | None = None
    exclude_scene_ids: list[str] | None = None


@app.post("/fan/guided-remix/scene")
def fan_guided_remix_scene(body: GuidedSceneIn, request: Request):
    from app.fan.catalog_api import decoder_unlocked
    from app.fan.guided_remix import resolve_guided_scene_preview

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    try:
        return resolve_guided_scene_preview(
            body.preset_id,
            scope_id=body.scope_id,
            scene_id=body.scene_id,
            exclude_scene_ids=body.exclude_scene_ids,
            decoder_unlocked=unlocked,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/fan/guided-remix/prompt")
def fan_guided_remix_prompt(body: GuidedPromptIn, request: Request):
    from app.fan.catalog_api import decoder_unlocked
    from app.fan.guided_prompt import generate_guided_remix_prompt
    from app.fan.rate_limit import check_guided_prompt_rate_limit

    client_ip = _client_ip(request)
    try:
        check_guided_prompt_rate_limit(client_ip or "")
        unlocked = decoder_unlocked(
            cookie_header=request.headers.get("cookie"),
            decoder_header=request.headers.get("x-decoder"),
        )
        return generate_guided_remix_prompt(
            body.preset_id,
            scope_id=body.scope_id,
            nonce=body.nonce,
            user_text=body.user_text,
            decoder_unlocked=unlocked,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        detail = str(exc)
        status = 429 if "Rate limit" in detail else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@app.get("/fan/rate-limit")
def fan_rate_limit(request: Request):
    from app.fan.rate_limit import get_rate_limit_status

    client_ip = _client_ip(request)
    return get_rate_limit_status(client_ip or "")


@app.get("/fan/catalog/hero-pages")
def fan_catalog_hero_pages():
    return list_hero_seo_pages()


@app.get("/fan/browse/summary")
def fan_browse_summary(request: Request):
    from app.fan.catalog_api import decoder_unlocked

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    return browse_summary(decoder_unlocked=unlocked)


@app.get("/fan/browse/facets")
def fan_browse_facets(request: Request):
    from app.fan.catalog_api import decoder_unlocked

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    return browse_facets(decoder_unlocked=unlocked)


@app.get("/fan/assets")
def fan_assets(
    request: Request,
    type: str | None = Query(None, alias="type", pattern="^(still|onesheet|scene|trailer)$"),
    quick: bool = Query(False),
):
    from app.fan.catalog_api import decoder_unlocked

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    return list_assets(asset_type=type, decoder_unlocked=unlocked, quick=quick)


@app.get("/fan/assets/thumbs")
def fan_asset_thumbs_batch(ids: str = Query(..., min_length=1)):
    asset_ids = [part.strip() for part in ids.split(",") if part.strip()]
    if not asset_ids:
        raise HTTPException(status_code=400, detail="ids query parameter is required")
    if len(asset_ids) > 24:
        raise HTTPException(status_code=400, detail="Maximum 24 asset ids per request")
    return batch_thumb_urls(asset_ids)


@app.get("/fan/assets/loop-previews")
def fan_asset_loop_previews_batch(ids: str = Query(..., min_length=1)):
    from app.fan.catalog_api import batch_loop_preview_urls

    asset_ids = [part.strip() for part in ids.split(",") if part.strip()]
    if not asset_ids:
        raise HTTPException(status_code=400, detail="ids query parameter is required")
    if len(asset_ids) > 24:
        raise HTTPException(status_code=400, detail="Maximum 24 asset ids per request")
    return batch_loop_preview_urls(asset_ids)


@app.get("/fan/assets/{asset_id}/loop-preview")
def fan_asset_loop_preview(asset_id: str):
    from app.fan.catalog_api import asset_loop_preview_url

    try:
        return asset_loop_preview_url(asset_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/fan/assets/{asset_id}/thumb")
def fan_asset_thumb(asset_id: str):
    try:
        return asset_thumb_url(asset_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/fan/assets/{asset_id}/preview-clip")
def fan_asset_preview_clip(
    asset_id: str,
    request: Request,
    start_tc: str = Query(..., min_length=8),
    end_tc: str = Query(..., min_length=8),
):
    from app.fan.catalog_api import decoder_unlocked
    from app.fan.preview_clip import get_preview_clip

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    try:
        return get_preview_clip(
            asset_id,
            start_tc=start_tc,
            end_tc=end_tc,
            client_ip=_client_ip(request),
            decoder_unlocked=unlocked,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        detail = str(exc)
        status = 429 if "Rate limit" in detail else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@app.get("/fan/assets/{asset_id}/timeline")
def fan_asset_timeline(asset_id: str, request: Request):
    from app.fan.catalog_api import decoder_unlocked

    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    try:
        return asset_timeline(asset_id, decoder_unlocked=unlocked)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/fan/scenes")
def fan_scenes(spoiler_max: int = Query(2, ge=0, le=2)):
    return list_scenes(max_spoiler_tier=spoiler_max)


@app.get("/fan/gen/capabilities")
def fan_gen_capabilities():
    from app.gen.router import public_capabilities

    return public_capabilities()


@app.post("/gen/webhook/{adapter_id}")
async def gen_webhook(
    adapter_id: str,
    request: Request,
    fan_job_id: str | None = Query(None),
):
    from app.gen.webhooks import handle_webhook

    try:
        body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
    if fan_job_id and "fan_job_id" not in body:
        body["fan_job_id"] = fan_job_id
    try:
        return handle_webhook(adapter_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/fan/jobs/plan", response_model=FanJobPlanOut)
def fan_job_plan(body: FanJobIn, request: Request):
    try:
        return plan_fan_job(
            body,
            cookie_header=request.headers.get("cookie"),
            decoder_header=request.headers.get("x-decoder"),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/fan/jobs", response_model=FanJobOut)
def create_fan_job(body: FanJobIn, request: Request):
    try:
        return enqueue_fan_job(
            body,
            client_ip=_client_ip(request),
            cookie_header=request.headers.get("cookie"),
            decoder_header=request.headers.get("x-decoder"),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        detail = str(exc)
        status = 429 if "Rate limit" in detail else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@app.get("/fan/jobs/history", response_model=FanJobHistoryOut)
def fan_job_history(
    request: Request,
    limit: int = Query(20, ge=1, le=50),
    cursor: str | None = Query(None),
):
    from app.fan.visitor import require_visitor_id

    try:
        visitor_id = require_visitor_id(request.headers.get("cookie"))
        return list_visitor_job_history(visitor_id, limit=limit, cursor=cursor)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/fan/jobs/{fan_job_id}", response_model=FanJobOut)
def fan_job(fan_job_id: str):
    job = get_fan_job(fan_job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Fan job not found")
    return job


@app.get("/fan/jobs/{fan_job_id}/download")
def fan_job_download(fan_job_id: str):
    try:
        stream_factory, content_type, filename = prepare_fan_job_download(fan_job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return StreamingResponse(
        stream_factory(),
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
        },
    )


@app.get("/fan/share/{share_id}/card")
def fan_share_card(share_id: str):
    prepared = prepare_fan_share_card(share_id)
    if not prepared:
        raise HTTPException(status_code=404, detail="Share card not found")
    stream_factory, content_type = prepared
    return StreamingResponse(
        stream_factory(),
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=86400, stale-while-revalidate=3600",
            "Content-Disposition": "inline",
        },
    )


@app.get("/fan/share/{share_id}", response_class=HTMLResponse)
def fan_share_page(share_id: str):
    return HTMLResponse(content=share_landing_html(share_id))


@app.get("/s/{share_id}", response_class=HTMLResponse)
def fan_short_link(share_id: str):
    return HTMLResponse(content=share_landing_html(share_id))


@app.post("/fan/events", response_model=EventOut)
def fan_event(body: FanEventIn, request: Request):
    from app.fan.visitor import new_visitor_id, parse_visitor_id, visitor_cookie_header

    if body.event_type not in ALLOWED_FAN_EVENTS:
        raise HTTPException(status_code=400, detail=f"Unknown event_type: {body.event_type}")
    if body.event_type == "fan_share_click" and not body.fan_job_id:
        raise HTTPException(status_code=400, detail="fan_job_id is required for fan_share_click")

    payload = body.model_dump(exclude_none=True)
    payload["page"] = "/studio.html"
    if body.channel:
        payload["segment"] = body.channel
    if body.template_id:
        payload["site"] = body.template_id
    record = log_event(payload)

    response = JSONResponse(
        content={
            "event_id": record["event_id"],
            "timestamp": record["timestamp"],
            "event_type": record["event_type"],
        }
    )
    if body.event_type == "fan_studio_visit":
        visitor_id = parse_visitor_id(request.headers.get("cookie")) or new_visitor_id()
        response.headers["Set-Cookie"] = visitor_cookie_header(visitor_id)
    return response


_mangum_handler = None
try:
    from mangum import Mangum

    stage = os.environ.get("API_GATEWAY_STAGE", "prod")
    _mangum_handler = Mangum(app, lifespan="off", api_gateway_base_path=f"/{stage}")
except ImportError:
    pass


def handler(event, context):
    if isinstance(event, dict):
        action = event.get("maliburoad_action")
        if action == "process_fan_job":
            from app.fan.jobs import process_fan_job_by_id

            process_fan_job_by_id(str(event.get("fan_job_id", "")))
            return {"ok": True}
        if action in {"place_channel", "finalize_placement"}:
            from app.place.workflow import handle_place_workflow_action

            return handle_place_workflow_action(event)
        if action == "agent_curation_run":
            from app.agent_curation.run import run_curation

            dry = bool(event.get("dry_run"))
            report = run_curation(dry_run=dry, force_no_publish=bool(event.get("force_no_publish")))
            return {"ok": True, "report": report}
        if action == "identity_expand_chunk":
            from app.agent_curation.identity_chunk import process_identity_chunk

            return process_identity_chunk(event)

    if _mangum_handler is None:
        raise RuntimeError("Mangum handler is not available")
    return _mangum_handler(event, context)