import pytest


@pytest.fixture(autouse=True)
def reset_memory_stores():
    from app import events
    from app.creative import jobs as creative_jobs
    from app.place import hitl

    events._memory_events.clear()
    creative_jobs._memory_jobs.clear()
    hitl._memory_bundles.clear()
    yield
    events._memory_events.clear()
    creative_jobs._memory_jobs.clear()
    hitl._memory_bundles.clear()