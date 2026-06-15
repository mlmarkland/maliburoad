import pytest

from app.fan.browse import (
    assign_scene_browse,
    browse_summary_counts,
    build_placeholder_acts,
)


def test_build_placeholder_acts_thirds():
    acts, mode = build_placeholder_acts(duration_sec=5914.0, acts_mode="placeholder_thirds")
    assert mode == "placeholder_thirds"
    assert len(acts) == 3
    assert acts[0]["era_label"] == "1960"
    assert acts[1]["era_label"] == "1972"
    assert acts[2]["era_label"] == "Present Day"
    assert acts[0]["start_sec"] == 0.0
    assert acts[2]["end_sec"] == pytest.approx(5914.0, abs=1.0)


def test_assign_scene_browse_act2_noir():
    acts, _ = build_placeholder_acts(duration_sec=5914.0, acts_mode="placeholder_thirds")
    act2_start = acts[1]["start_sec"]
    act2_span = acts[1]["end_sec"] - act2_start
    mid = act2_start + act2_span * 0.5
    scene = {"id": "s1", "start_tc": _sec_to_tc(mid)}
    browse = assign_scene_browse(scene, acts=acts)
    assert browse["act"] == 2
    assert browse["segment"] == 2
    assert browse["act_segment"] == "A2.2"
    assert browse["segment_label"] == "Noir"
    assert browse["era_label"] == "1972"


def test_browse_summary_counts():
    acts, _ = build_placeholder_acts(duration_sec=5914.0, acts_mode="placeholder_thirds")
    scenes = [
        {"start_tc": "00:05:00.000"},
        {"start_tc": "00:55:00.000"},
        {"start_tc": "01:30:00.000"},
    ]
    counts = browse_summary_counts(scenes, acts=acts)
    assert sum(counts.values()) == 3
    assert all(isinstance(v, int) for v in counts.values())


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"