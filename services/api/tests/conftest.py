import pytest
from pathlib import Path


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
    from app.gen import adapters as gen_adapters
    from app.place import hitl

    events._memory_events.clear()
    creative_jobs._memory_jobs.clear()
    fan_jobs._memory_jobs.clear()
    gen_adapters._MEMORY_KEYS.clear()
    gen_adapters._load_gen_settings.cache_clear()
    hitl._memory_bundles.clear()
    invalidate_fan_catalog_cache()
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
    if overlay.exists():
        overlay.unlink()