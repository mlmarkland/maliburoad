"""Unit tests for layperson Who-is-talking demo HTML/JSON builders (no live SM)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from demo_voice_who_is_talking import build_demo_html, build_demo_pointer  # noqa: E402


def test_html_contains_plain_english_sections():
    html = build_demo_html(
        {
            "scene_id": "scene-054",
            "seen_name": "Dorothy Crowder",
            "heard_name": "Raymond Forrester",
            "conclusion": "This voice is Raymond Forrester.",
            "mode": "speechbrain_ecapa",
            "dim": 192,
            "audio_rel": "clip-raymond-scene054.wav",
            "desk_url": "https://operator.marklandmakato.one/avn?tenant=malibu_road",
            "ok": True,
        }
    )
    assert "What you" in html or "looking at" in html.lower()
    assert "Raymond Forrester" in html
    assert "Dorothy Crowder" in html
    assert "audio controls" in html
    assert "operator.marklandmakato.one" in html
    assert "off-screen" in html.lower() or "present" in html.lower()


def test_pointer_json_shape():
    ptr = build_demo_pointer(
        {
            "ok": True,
            "mode": "speechbrain_ecapa",
            "dim": 192,
            "scene_id": "scene-054",
            "heard_name": "Raymond Forrester",
        }
    )
    assert ptr["scene_id"] == "scene-054"
    assert ptr["product"] == "makato"
    assert ptr["component"] == "avn"
