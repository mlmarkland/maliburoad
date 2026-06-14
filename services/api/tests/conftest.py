import pytest


@pytest.fixture(autouse=True)
def reset_memory_events():
    from app import events

    events._memory_events.clear()
    yield
    events._memory_events.clear()