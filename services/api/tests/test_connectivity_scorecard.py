from unittest.mock import patch

from app.scorecard import compute_scorecard


def test_placement_ses_live_boosts_mission_priority():
    events = [
        {"event_type": "placement_ses_live", "segment": "hitl", "utm_medium": "ses"},
        {"event_type": "platform_click_tubi", "segment": "email"},
    ]
    result = compute_scorecard(events)
    assert result["placement"]["placement_ses_live"] == 1
    assert result["mission_priority_score"] == 3.0


def test_scorecard_endpoint_includes_placement(client=None):
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    with patch("app.main.list_events", return_value=[{"event_type": "placement_ses_live"}]):
        r = client.get("/ops/scorecard")
    assert r.status_code == 200
    assert "placement" in r.json()
    assert "mission_priority_score" in r.json()