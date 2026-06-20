import pytest
from pathlib import Path


def finish_fan_job(client, created, *, max_polls: int = 30):
    """POST returns queued; processing happens on GET poll."""
    from app.fan.jobs import FanJobStatus

    assert created.status_code == 200
    data = created.json()
    job_id = data["fan_job_id"]
    pending = {FanJobStatus.QUEUED.value, FanJobStatus.RUNNING.value}
    if data["status"] in pending:
        for _ in range(max_polls):
            fetched = client.get(f"/fan/jobs/{job_id}")
            assert fetched.status_code == 200
            data = fetched.json()
            if data["status"] not in pending:
                break
    return data


@pytest.fixture(autouse=True)
def force_gen_stub_mode(monkeypatch):
    monkeypatch.delenv("MALIBUROAD_GEN_MODE", raising=False)
    monkeypatch.delenv("GEN_MODE", raising=False)
    monkeypatch.setattr("app.gen.adapters.gen_mode", lambda: "stub")
    monkeypatch.setattr("app.gen.router.gen_mode", lambda: "stub")


@pytest.fixture(autouse=True)
def reset_memory_stores():
    from app import events
    from app.creative import jobs as creative_jobs
    from app.fan import jobs as fan_jobs
    from app.fan.catalog import invalidate_fan_catalog_cache
    from app.fan.mezzanine_pointer import invalidate_mezzanine_pointer_cache
    from app.gen import adapters as gen_adapters
    from app.place import hitl

    events._memory_events.clear()
    creative_jobs._memory_jobs.clear()
    fan_jobs._memory_jobs.clear()
    gen_adapters._MEMORY_KEYS.clear()
    gen_adapters._load_gen_settings.cache_clear()
    hitl._memory_bundles.clear()
    invalidate_fan_catalog_cache()
    invalidate_mezzanine_pointer_cache()
    overlay = Path("/tmp/fan-catalog.json")
    if overlay.exists():
        overlay.unlink()
    yield
    events._memory_events.clear()
    creative_jobs._memory_jobs.clear()
    fan_jobs._memory_jobs.clear()
    gen_adapters._MEMORY_KEYS.clear()
    gen_adapters._load_gen_settings.cache_clear()
    hitl._memory_bundles.clear()
    invalidate_fan_catalog_cache()
    invalidate_mezzanine_pointer_cache()
    if overlay.exists():
        overlay.unlink()