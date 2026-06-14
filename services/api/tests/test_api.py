from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_watch_redirect_tubi():
    response = client.get(
        "/r/watch",
        params={"platform": "tubi", "utm_source": "cult-indie"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "tubitv.com" in response.headers["location"]


def test_create_event():
    response = client.post(
        "/events",
        json={"event_type": "hub_visit", "page": "/", "utm_source": "organic"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["event_type"] == "hub_visit"
    assert "event_id" in data