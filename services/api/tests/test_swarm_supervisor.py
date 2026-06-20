"""Unit tests for swarm supervisor handler (no AWS)."""
import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

HANDLER_PATH = Path(__file__).resolve().parents[2] / "lambda" / "swarm_supervisor" / "handler.py"
spec = importlib.util.spec_from_file_location("swarm_handler", HANDLER_PATH)
swarm = importlib.util.module_from_spec(spec)
sys.modules["swarm_handler"] = swarm
spec.loader.exec_module(swarm)


def test_segment_brief_cult_indie():
    brief = swarm._segment_brief("cult-indie")
    assert brief["segment"] == "cult-indie"
    assert "B-movie" in brief["hook"]


def test_craft_hooks_returns_three():
    hooks = swarm._craft_hooks("cult-indie")
    assert len(hooks) == 3
    assert all("montgomerymarkland.com" in h["caption"] for h in hooks)
    assert all("utm_source=cult-indie" in h["caption"] for h in hooks)


@patch.dict(
    "os.environ",
    {
        "SWARM_MISSIONS_TABLE": "maliburoad-swarm-missions",
        "PLACEMENT_BUNDLES_TABLE": "maliburoad-placement-bundles",
        "EVENTS_TABLE": "maliburoad-events",
        "CREATIVE_SOURCE_BUCKET": "maliburoad-creatives-source-test",
    },
)
def test_handler_full_mission():
    mock_table = MagicMock()
    mock_s3 = MagicMock()

    def table_factory(name):
        t = MagicMock()
        t.put_item = mock_table.put_item
        return t

    with patch("boto3.resource") as mock_resource, patch("boto3.client") as mock_client:
        mock_resource.return_value.Table.side_effect = table_factory
        mock_client.return_value = mock_s3

        result = swarm.handler({"segment": "cult-indie"}, None)

    assert result["status"] == "pending_review"
    assert result["hooks_count"] == 3
    assert result["segment"] == "cult-indie"
    assert mock_table.put_item.call_count >= 2
    mock_s3.put_object.assert_called_once()