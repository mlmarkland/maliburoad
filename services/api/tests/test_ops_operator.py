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


def operator_headers(token: str | None = TEST_OPERATOR_TOKEN) -> dict[str, str]:
    if token is None:
        return {}
    return {OPERATOR_TOKEN_HEADER: token}


def test_operator_scorecard_requires_token(operator_token):
    response = client.get("/ops/operator/scorecard")
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing operator token"


def test_operator_scorecard_rejects_invalid_token(operator_token):
    response = client.get("/ops/operator/scorecard", headers=operator_headers("wrong-token"))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid operator token"


def test_operator_scorecard_unconfigured_token(monkeypatch):
    monkeypatch.setattr("app.config.settings.markland_operator_token", "")
    response = client.get("/ops/operator/scorecard", headers=operator_headers(TEST_OPERATOR_TOKEN))
    assert response.status_code == 503
    assert response.json()["detail"] == "Operator token is not configured"


def test_operator_scorecard_matches_ops_scorecard(operator_token):
    client.post("/events", json={"event_type": "platform_click_tubi", "utm_source": "cult-indie"})

    public = client.get("/ops/scorecard")
    secured = client.get("/ops/operator/scorecard", headers=operator_headers())

    assert public.status_code == 200
    assert secured.status_code == 200
    assert secured.json() == public.json()


def test_operator_scorecard_forwards_limit(operator_token):
    response = client.get(
        "/ops/operator/scorecard",
        headers=operator_headers(),
        params={"limit": 10, "tubi_weight": 0.7, "amazon_weight": 0.3},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["weights"]["tubi"] == 0.7
    assert data["weights"]["amazon"] == 0.3
    assert len(data["recent_events"]) <= 10


@patch("app.ops.hero.publish_catalog")
def test_operator_catalog_hero_matches_public(mock_publish, operator_token):
    mock_publish.side_effect = lambda catalog: catalog

    public = client.get("/ops/catalog/hero")
    secured = client.get("/ops/operator/catalog/hero", headers=operator_headers())

    assert public.status_code == 200
    assert secured.status_code == 200
    assert secured.json() == public.json()


def test_operator_catalog_hero_requires_token(operator_token):
    response = client.get("/ops/operator/catalog/hero")
    assert response.status_code == 401


def test_operator_enrichment_summary_matches_public(operator_token):
    public = client.get("/ops/catalog/enrichment/summary")
    secured = client.get("/ops/operator/catalog/enrichment/summary", headers=operator_headers())

    assert public.status_code == 200
    assert secured.status_code == 200
    assert secured.json() == public.json()


def test_operator_enrichment_summary_requires_token(operator_token):
    response = client.get("/ops/operator/catalog/enrichment/summary")
    assert response.status_code == 401


def test_operator_catalog_characters_matches_public(operator_token):
    public = client.get("/ops/catalog/characters")
    secured = client.get("/ops/operator/catalog/characters", headers=operator_headers())

    assert public.status_code == 200
    assert secured.status_code == 200
    assert secured.json() == public.json()


def test_operator_catalog_characters_requires_token(operator_token):
    response = client.get("/ops/operator/catalog/characters")
    assert response.status_code == 401