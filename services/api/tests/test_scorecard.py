from fastapi.testclient import TestClient

from app.main import app
from app.scorecard import compute_scorecard

client = TestClient(app)


def test_compute_scorecard_weights():
    events = [
        {"event_type": "platform_click_tubi", "utm_source": "cult-indie"},
        {"event_type": "platform_click_tubi", "utm_source": "cult-indie"},
        {"event_type": "platform_click_amazon", "utm_source": "neo-noir"},
        {"event_type": "hub_visit", "utm_source": "organic"},
        {"event_type": "review_click_letterboxd", "utm_source": "cult-indie"},
    ]
    result = compute_scorecard(events)
    assert result["platform_clicks"]["tubi"] == 2
    assert result["platform_clicks"]["amazon"] == 1
    assert result["conversion_score"] == 1.6  # 2*0.6 + 1*0.4
    assert result["by_segment"]["cult-indie"]["tubi"] == 2
    assert result["reviews"]["review_click_letterboxd"] == 1


def test_ops_scorecard_endpoint():
    client.post("/events", json={"event_type": "platform_click_tubi", "utm_source": "psychedelic"})
    response = client.get("/ops/scorecard")
    assert response.status_code == 200
    data = response.json()
    assert "conversion_score" in data
    assert data["weights"]["tubi"] == 0.6
    assert "recent_events" in data


def test_ops_scorecard_custom_weights():
    client.post("/events", json={"event_type": "platform_click_amazon", "utm_source": "free-stream"})
    response = client.get("/ops/scorecard", params={"tubi_weight": 0.5, "amazon_weight": 0.5})
    assert response.status_code == 200
    assert response.json()["weights"]["tubi"] == 0.5