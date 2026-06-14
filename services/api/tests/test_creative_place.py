from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_creative_job_stub():
    response = client.post(
        "/creative/jobs",
        json={
            "transform_type": "image_variant",
            "source_asset_key": "onesheets/malibu-road.png",
            "segment_id": "cult-indie",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "queued"
    job_id = data["job_id"]
    assert client.get(f"/creative/jobs/{job_id}").status_code == 200


def test_place_channels_list():
    response = client.get("/place/channels")
    assert response.status_code == 200
    data = response.json()
    ids = [c["id"] for c in data["social"]]
    assert ids[0] == "x"
    assert "email" in [c["id"] for c in data["private"]]


def test_hitl_approve_and_push():
    create = client.post(
        "/place/bundles",
        json={"social_channels": ["x", "instagram"], "private_channels": ["email", "telegram"]},
    )
    bundle_id = create.json()["bundle_id"]
    approve = client.post(f"/place/bundles/{bundle_id}/approve")
    assert approve.status_code == 200
    assert approve.json()["status"] == "placed"
    assert "x" in approve.json()["placement_results"]