"""Thin proxies to harness fractalizer routes for film_malibu (IFP-2c)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.config import settings
from app.ops.operator_auth import OPERATOR_TOKEN_HEADER, require_operator_token, resolve_operator_token

FILM_TENANT_ID = "markland"
FILM_VERTICAL_ID = "film_malibu"

router = APIRouter(prefix="/ops/film", tags=["ops-film-intel"])


class FilmRetrieveIn(BaseModel):
    query: str = Field(..., min_length=1)
    limit: int = Field(5, ge=1, le=20)
    slot: str = Field("retrieve.visual", pattern=r"^(retrieve\.visual|retrieve\.text)$")


class FilmRejectStructured(BaseModel):
    correction_type: str | None = None
    targets: dict[str, Any] = Field(default_factory=dict)
    affected_entity_ids: list[str] = Field(default_factory=list)


class FilmRejectIn(BaseModel):
    slot: str = Field(..., min_length=1)
    entity_id: str = Field(..., min_length=1)
    artifact_type: str = Field(..., min_length=1)
    reason: str = ""
    structured: FilmRejectStructured | None = None
    agent_run_id: str | None = None

    @model_validator(mode="after")
    def require_reason_or_structured(self) -> FilmRejectIn:
        if not (self.reason or "").strip() and self.structured is None:
            raise ValueError("at least one of reason or structured is required")
        return self


class FilmColdStartIn(BaseModel):
    media_uri: str = Field(..., min_length=1)
    title: str | None = None
    context_hints: str | None = None
    uploads: list[str] = Field(default_factory=list)


def _harness_base_url() -> str:
    base = (settings.harness_fractalizer_url or "https://operator.marklandmakato.one").strip().rstrip("/")
    if not base:
        raise HTTPException(status_code=503, detail="Harness fractalizer URL is not configured")
    return base


def _fractalizer_path(suffix: str) -> str:
    return f"/v1/fractalizer/{FILM_TENANT_ID}/{FILM_VERTICAL_ID}/{suffix}"


def _proxy_harness(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    operator_token: str,
) -> dict[str, Any]:
    url = f"{_harness_base_url()}{path}"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        OPERATOR_TOKEN_HEADER: operator_token,
        "X-Tenant-Id": FILM_TENANT_ID,
    }
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = resp.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
            message = parsed.get("detail") or parsed.get("error") or raw
            if isinstance(message, dict):
                message = json.dumps(message)
        except json.JSONDecodeError:
            message = raw or exc.reason
        raise HTTPException(status_code=exc.code, detail=message) from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail=f"Harness unreachable: {exc.reason}") from exc


@router.get("/status")
def film_status(_: None = Depends(require_operator_token)) -> dict[str, Any]:
    token = resolve_operator_token()
    return _proxy_harness("GET", _fractalizer_path("status"), operator_token=token)


@router.post("/retrieve")
def film_retrieve(
    body: FilmRetrieveIn,
    _: None = Depends(require_operator_token),
) -> dict[str, Any]:
    token = resolve_operator_token()
    return _proxy_harness(
        "POST",
        _fractalizer_path("retrieve"),
        body=body.model_dump(exclude_none=True),
        operator_token=token,
    )


@router.post("/reject")
def film_reject(
    body: FilmRejectIn,
    _: None = Depends(require_operator_token),
) -> dict[str, Any]:
    token = resolve_operator_token()
    payload = body.model_dump(exclude_none=True)
    return _proxy_harness(
        "POST",
        _fractalizer_path("reject"),
        body=payload,
        operator_token=token,
    )


@router.post("/cold-start")
def film_cold_start(
    body: FilmColdStartIn,
    _: None = Depends(require_operator_token),
) -> dict[str, Any]:
    token = resolve_operator_token()
    return _proxy_harness(
        "POST",
        _fractalizer_path("cold-start"),
        body=body.model_dump(exclude_none=True),
        operator_token=token,
    )


@router.get("/metrics")
def film_metrics(_: None = Depends(require_operator_token)) -> dict[str, Any]:
    token = resolve_operator_token()
    return _proxy_harness("GET", _fractalizer_path("metrics"), operator_token=token)


@router.get("/sympathy-map")
def film_sympathy_map(
    pov: str = "audience",
    _: None = Depends(require_operator_token),
) -> dict[str, Any]:
    token = resolve_operator_token()
    suffix = _fractalizer_path("sympathy-map")
    if pov:
        suffix = f"{suffix}?pov={pov}"
    return _proxy_harness("GET", suffix, operator_token=token)


@router.get("/provenance/{entity_id}")
def film_provenance(
    entity_id: str,
    _: None = Depends(require_operator_token),
) -> dict[str, Any]:
    token = resolve_operator_token()
    return _proxy_harness(
        "GET",
        _fractalizer_path(f"artifacts/{entity_id}/provenance"),
        operator_token=token,
    )