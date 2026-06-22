"""Unit tests for swarm supervisor handler (no AWS)."""
import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

LAMBDA_ROOT = Path(__file__).resolve().parents[2] / "lambda"
LIB_DIR = LAMBDA_ROOT / "lib"
for path in (LIB_DIR, LAMBDA_ROOT / "swarm_supervisor"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

HANDLER_PATH = LAMBDA_ROOT / "swarm_supervisor" / "handler.py"
spec = importlib.util.spec_from_file_location("swarm_handler", HANDLER_PATH)
swarm = importlib.util.module_from_spec(spec)
sys.modules["swarm_handler"] = swarm
spec.loader.exec_module(swarm)


def test_segment_brief_cult_indie():
    brief = swarm._segment_brief("cult-indie")
    assert brief["segment"] == "cult-indie"
    assert "Lynch" in brief["hook"]


def test_craft_hooks_returns_three():
    hooks = swarm._craft_hooks("cult-indie")
    assert len(hooks) == 3
    assert all("montgomerymarkland.com" in h["caption"] for h in hooks)
    assert all("utm_source=cult-indie" in h["caption"] for h in hooks)


def _sample_catalog():
    return {
        "assets": {
            "scenes": [
                {
                    "id": "scene-neo-1",
                    "title": "Lobby Mirror",
                    "thumb_key": "fan/thumbs/scene-neo-1.webp",
                    "is_spoiler": False,
                    "ops": {"hero_scene": True, "hero_rank": 1, "needs_review": False},
                    "metadata": {"mood_tags": ["noir", "tense"]},
                },
                {
                    "id": "scene-psy-1",
                    "title": "LSD Eve",
                    "thumb_key": "fan/thumbs/scene-psy-1.webp",
                    "is_spoiler": False,
                    "ops": {"hero_scene": True, "hero_rank": 2, "needs_review": True},
                    "metadata": {"mood_tags": ["psychedelic", "climax"]},
                },
            ]
        }
    }


def test_pick_hero_prefers_mood_match_for_neo_noir():
    from catalog_hero_select import pick_swarm_hero

    hero = pick_swarm_hero(_sample_catalog(), "neo-noir")
    assert hero["id"] == "scene-neo-1"


def test_pick_hero_prefers_psychedelic_segment():
    from catalog_hero_select import pick_swarm_hero

    hero = pick_swarm_hero(_sample_catalog(), "psychedelic")
    assert hero["id"] == "scene-psy-1"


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
    mock_s3.get_object.return_value = {
        "Body": MagicMock(read=MagicMock(return_value=json.dumps(_sample_catalog()).encode("utf-8")))
    }
    mock_s3.generate_presigned_url.return_value = "https://example.com/hero-thumb.webp"

    def table_factory(name):
        t = MagicMock()
        t.put_item = mock_table.put_item
        return t

    with patch("boto3.resource") as mock_resource, patch("boto3.client") as mock_client:
        mock_resource.return_value.Table.side_effect = table_factory
        mock_client.return_value = mock_s3

        result = swarm.handler({"segment": "neo-noir"}, None)

    assert result["status"] == "pending_review"
    assert result["hooks_count"] == 3
    assert result["segment"] == "neo-noir"
    assert result["hero_scene_id"] == "scene-neo-1"
    assert mock_table.put_item.call_count >= 2
    bundle_item = mock_table.put_item.call_args_list[0].kwargs["Item"]
    assert bundle_item["provenance"] == "swarm"
    assert bundle_item["hero_scene_id"] == "scene-neo-1"
    assert bundle_item["assets"][0]["s3_key"] == "fan/thumbs/scene-neo-1.webp"
    mock_s3.put_object.assert_called_once()