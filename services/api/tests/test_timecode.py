import pytest

from app.fan.timecode import (
    MAX_FAN_SLICE_SEC,
    clamp_fan_slice,
    format_tc,
    parse_tc,
    slice_duration_sec,
    validate_fan_slice,
)
from app.gen.clients.grok_imagine import GROK_EDIT_MAX_SEC


def test_parse_and_format_tc():
    assert parse_tc("00:01:02") == 62.0
    assert parse_tc("00:00:06.500") == 6.5
    assert format_tc(62) == "00:01:02"
    assert format_tc(6.5) == "00:00:06.500"


def test_slice_duration_sec():
    assert slice_duration_sec("00:00:00", "00:00:06") == 6.0


def test_validate_fan_slice_caps_at_max():
    with pytest.raises(ValueError, match="60s"):
        validate_fan_slice("00:00:00", "00:01:30", max_slice_sec=MAX_FAN_SLICE_SEC)


def test_clamp_fan_slice_shortens_long_ranges():
    result = clamp_fan_slice(
        "00:00:00",
        "00:00:20",
        max_duration_sec=GROK_EDIT_MAX_SEC,
    )
    assert result["duration_sec"] <= GROK_EDIT_MAX_SEC + 0.05
    assert result["start_tc"] == "00:00:00"


def test_validate_fan_slice_within_film():
    result = validate_fan_slice("00:00:06", "00:00:11", film_duration_sec=5914.242)
    assert result["start_tc"] == "00:00:06"
    assert result["end_tc"] == "00:00:11"
    assert result["duration_sec"] == 5.0