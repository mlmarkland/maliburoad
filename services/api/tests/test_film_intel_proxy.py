from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ops.operator_auth import OPERATOR_TOKEN_HEADER

client = TestClient(app)

TEST_OPERATOR_TOKEN = "test-operator-token-secret"


@pytest.fixture
def operator_token(monkeypatch):
    monkeypatch.setattr("app.config.settings.markland_operator_token", TEST_OPERATOR_TOKEN)
    monkeypatch.setattr("app.ops.operator_auth._OPERATOR_TOKEN_CACHE", None)


def operator_headers(token: str | None = TEST_OPERATOR_TOKEN) -> dict[str, str]:
    if token is None:
        return {}
    return {OPERATOR_TOKEN_HEADER: token}


def test_film_status_requires_token(operator_token):
    response = client.get("/ops/film/status")
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing operator token"


def test_film_status_proxies_harness(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    payload = {"manifest_status": "active", "tenant_id": "markland", "vertical_id": "film_malibu"}
    with patch("app.ops.film_intel._proxy_harness", return_value=payload) as mock_proxy:
        response = client.get("/ops/film/status", headers=operator_headers())
    assert response.status_code == 200
    assert response.json() == payload
    mock_proxy.assert_called_once_with(
        "GET",
        "/v1/fractalizer/markland/film_malibu/status",
        operator_token=TEST_OPERATOR_TOKEN,
    )


def test_film_retrieve_proxies_harness(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    payload = {
        "hits": [{"scene_id": "scene-042", "title": "Meditative dawn", "score": 0.8}],
        "hit_count": 1,
    }
    with patch("app.ops.film_intel._proxy_harness", return_value=payload) as mock_proxy:
        response = client.post(
            "/ops/film/retrieve",
            json={"query": "meditative", "limit": 3},
            headers=operator_headers(),
        )
    assert response.status_code == 200
    assert response.json()["hits"]
    mock_proxy.assert_called_once_with(
        "POST",
        "/v1/fractalizer/markland/film_malibu/retrieve",
        body={"query": "meditative", "limit": 3, "slot": "retrieve.visual"},
        operator_token=TEST_OPERATOR_TOKEN,
    )


def test_film_reject_proxies_harness(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    body = {
        "slot": "rank.hitl",
        "entity_id": "scene-042",
        "artifact_type": "hero_candidate",
        "reason": "wrong act",
        "agent_run_id": "index-20260625T031739Z",
    }
    payload = {"tenant_id": "markland", "vertical_id": "film_malibu", "entry": body}
    with patch("app.ops.film_intel._proxy_harness", return_value=payload) as mock_proxy:
        response = client.post("/ops/film/reject", json=body, headers=operator_headers())
    assert response.status_code == 200
    assert response.json()["entry"]["entity_id"] == "scene-042"
    mock_proxy.assert_called_once_with(
        "POST",
        "/v1/fractalizer/markland/film_malibu/reject",
        body=body,
        operator_token=TEST_OPERATOR_TOKEN,
    )


def test_film_cold_start_proxies_harness(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    payload = {"run_id": "coldstart-test", "status": "active", "indexed_count": 42}
    with patch("app.ops.film_intel._proxy_harness", return_value=payload) as mock_proxy:
        response = client.post(
            "/ops/film/cold-start",
            json={"media_uri": "s3://bucket/malibu.mp4", "title": "Malibu Road"},
            headers=operator_headers(),
        )
    assert response.status_code == 200
    assert response.json()["indexed_count"] == 42
    mock_proxy.assert_called_once()


def test_film_reject_structured_only(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    body = {
        "slot": "rank.hitl",
        "entity_id": "scene-042",
        "artifact_type": "hero_candidate",
        "reason": "",
        "structured": {"correction_type": "demote", "targets": {"pov": "scene"}},
    }
    with patch("app.ops.film_intel._proxy_harness", return_value={"entry": body}) as mock_proxy:
        response = client.post("/ops/film/reject", json=body, headers=operator_headers())
    assert response.status_code == 200
    mock_proxy.assert_called_once()


def test_film_retrieve_forwards_harness_error(operator_token, monkeypatch):
    monkeypatch.setattr(
        "app.config.settings.harness_fractalizer_url",
        "https://operator.marklandmakato.one",
    )
    from fastapi import HTTPException

    with patch(
        "app.ops.film_intel._proxy_harness",
        side_effect=HTTPException(status_code=400, detail="query is required"),
    ):
        response = client.post(
            "/ops/film/retrieve",
            json={"query": "meditative"},
            headers=operator_headers(),
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "query is required"