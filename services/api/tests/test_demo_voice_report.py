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
            "scene_title": "Psychedelic Reverie on Malibu Shores",
            "seen_name": "Dorothy Crowder",
            "heard_name": "Raymond Forrester",
            "conclusion": (
                "Makato AVN AI identified Raymond Forrester's presence using only audio, "
                "and Dorothy Crowder's presence using 360° real + virtualized character "
                "reference cards."
            ),
            "mode": "speechbrain_ecapa",
            "dim": 192,
            "video_rel": "scene-054-film.mp4",
            "audio_rel": "clip-raymond-scene054.wav",
            "has_video": True,
            "has_audio": True,
            "video_has_audio": True,
            "has_thumb": True,
            "thumb_rel": "scene-054.webp",
            "start_tc": "00:04:33",
            "end_tc": "00:04:48",
            "desk_url": "https://operator.marklandmakato.one/avn?tenant=malibu_road",
            "ok": True,
        }
    )
    assert "How AI agents can watch a movie" in html
    assert "Who Agents See" in html
    assert "Who Agents Hear" in html
    assert "How Does Makato AVN AI Work?" in html
    assert "Raymond Forrester" in html
    assert "Dorothy Crowder" in html
    assert "<video" in html
    assert "<audio" in html
    assert "clip-raymond-scene054.wav" in html
    assert "using only audio" in html
    assert "360" in html and "character reference" in html.lower()
    assert "00:04:33" in html
    assert "scene-054" in html
    assert "operator.marklandmakato.one" in html


def test_load_scene_window_uses_catalog_not_two_minutes():
    from demo_voice_who_is_talking import load_scene_window

    w = load_scene_window(ROOT)
    assert w["scene_id"] == "scene-054"
    # Must be scene-054 window (~273s), not early-film demo mistake (~120s)
    assert float(w["start_sec"]) >= 270
    assert float(w["start_sec"]) < 290
    assert float(w["duration_sec"]) >= 10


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
