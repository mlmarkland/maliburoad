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


def test_fan_funnel_and_workflow_blocks():
    events = [
        {"event_type": "fan_studio_visit"},
        {"event_type": "fan_job_complete", "workflow": "quick", "scene_id": "scene-001"},
        {
            "event_type": "fan_job_complete",
            "workflow": "guided",
            "scene_id": "scene-002",
            "guided_preset_id": "noir_hook",
        },
        {"event_type": "fan_studio_watch_click", "workflow": "quick", "scene_id": "scene-001"},
        {"event_type": "fan_share_click", "workflow": "quick", "scene_id": "scene-001"},
        {"event_type": "fan_scene_lander_visit", "scene_id": "scene-001"},
        {
            "event_type": "fan_studio_visit",
            "utm_medium": "scene_lander",
            "scene_id": "scene-001",
        },
    ]
    result = compute_scorecard(events)
    assert result["fan_funnel"]["studio_visit"] == 2
    assert result["fan_funnel"]["job_complete"] == 2
    assert result["fan_funnel"]["watch_click"] == 1
    assert result["fan_funnel"]["complete_to_watch_rate"] == 0.5
    assert result["fan_funnel"]["complete_to_share_rate"] == 0.5
    assert result["fan_by_workflow"]["quick"]["complete"] == 1
    assert result["fan_by_workflow"]["guided"]["complete"] == 1
    assert result["fan_by_workflow"]["quick"]["share"] == 1
    assert result["hero_seo"]["lander_visits"] == 1
    assert result["hero_seo"]["lander_to_studio"] == 1
    assert result["by_scene"]["scene-001"]["complete"] == 1
    assert result["by_scene"]["scene-001"]["watch"] == 1
    assert result["by_preset"]["noir_hook"]["complete"] == 1
    assert result["top_scenes"][0]["scene_id"] in {"scene-001", "scene-002"}


def test_fan_event_forwards_workflow_field():
    response = client.post(
        "/fan/events",
        json={
            "event_type": "fan_job_complete",
            "fan_job_id": "job-evt-1",
            "workflow": "custom",
            "scene_id": "scene-002",
            "output_mode": "animated",
            "guided_preset_id": "noir_hook",
        },
    )
    assert response.status_code == 200
    score = client.get("/ops/scorecard").json()
    recent = score["recent_events"]
    match = next(e for e in recent if e.get("fan_job_id") == "job-evt-1")
    assert match["workflow"] == "custom"
    assert match["scene_id"] == "scene-002"
    assert match["output_mode"] == "animated"