from unittest.mock import patch

from app.config import settings
from app.fan.mezzanine_extract import (
    needs_mezzanine_extract,
    process_mezzanine_extract_job,
    resolve_extract_source,
    resolve_ffmpeg,
)


def test_needs_mezzanine_extract_scene_short_video():
    item = {"output_mode": "short_video", "source_type": "scene"}
    assert needs_mezzanine_extract(item) is True


def test_needs_mezzanine_extract_static_false():
    item = {"output_mode": "static", "source_type": "scene"}
    assert needs_mezzanine_extract(item) is False


def test_needs_mezzanine_extract_long_remix_false():
    item = {"output_mode": "long_remix", "source_type": "scene"}
    assert needs_mezzanine_extract(item) is False


def test_resolve_extract_source_scene():
    item = {
        "source_type": "scene",
        "scene_id": "scene-002",
        "start_tc": "00:00:06",
        "end_tc": "00:00:11",
        "duration_sec": 5.0,
    }
    source = resolve_extract_source(item)
    assert source["source_key"] == "fan/film/source/MalibuRoad_MotionPicture.mp4"
    assert source["label"] == "scene-002"


@patch("app.fan.mezzanine_extract.run_ffmpeg_extract")
@patch("app.fan.mezzanine_extract._presigned_source_url", return_value="https://example.com/source.mp4")
@patch("app.fan.mezzanine_extract._put_derived_object")
@patch("app.fan.mezzanine_extract.resolve_ffmpeg", return_value="/usr/bin/ffmpeg")
@patch.object(settings, "fan_extract_mode", "ffmpeg")
def test_process_mezzanine_extract_ffmpeg(mock_ff, mock_put, mock_url, mock_run):
    def _write_mp4(**kwargs):
        assert kwargs["watermark_path"].exists()
        kwargs["output_path"].write_bytes(b"\x00\x00\x00\x20ftypmp42")

    mock_run.side_effect = _write_mp4

    item = {
        "fan_job_id": "job-123",
        "source_type": "scene",
        "scene_id": "scene-002",
        "start_tc": "00:00:06",
        "end_tc": "00:00:11",
        "duration_sec": 5.0,
        "aspect": "9:16",
        "audio_mode": "retain_if_supported",
    }
    result = process_mezzanine_extract_job(item)
    assert result["output_type"] == "video"
    assert result["outputs"][0].endswith(".mp4")
    assert "watermarked MP4" in result["message"]
    mock_run.assert_called_once()
    call_kwargs = mock_run.call_args.kwargs
    assert call_kwargs["retain_audio"] is True


@patch("app.fan.mezzanine_extract.subprocess.run")
@patch("app.fan.mezzanine_extract._presigned_source_url", return_value="https://example.com/source.mp4")
@patch("app.fan.mezzanine_extract.resolve_ffmpeg", return_value="/usr/bin/ffmpeg")
def test_run_ffmpeg_extract_maps_filtered_video_and_audio(mock_ff, mock_url, mock_run):
    from app.fan.mezzanine_extract import run_ffmpeg_extract

    mock_run.return_value.returncode = 0
    output_path = __import__("pathlib").Path("/tmp/out.mp4")
    wm_path = __import__("pathlib").Path("/tmp/wm.png")

    run_ffmpeg_extract(
        input_url="https://example.com/source.mp4",
        start_sec=1.0,
        duration_sec=5.0,
        aspect="9:16",
        retain_audio=True,
        output_path=output_path,
        ffmpeg_bin="/usr/bin/ffmpeg",
        watermark_path=wm_path,
    )

    cmd = mock_run.call_args.args[0]
    filter_graph = cmd[cmd.index("-filter_complex") + 1]
    assert filter_graph.endswith("[outv]")
    map_outv_idx = cmd.index("-map") + 1
    assert cmd[map_outv_idx] == "[outv]"
    audio_map_idx = cmd.index("0:a?")
    assert cmd[audio_map_idx - 1] == "-map"
    assert "-an" not in cmd


@patch("app.fan.mezzanine_extract._load_source_bytes")
@patch("app.fan.mezzanine_extract._put_derived_object")
@patch("app.fan.mezzanine_extract.resolve_ffmpeg", return_value=None)
@patch.object(settings, "fan_extract_mode", "stub")
def test_process_mezzanine_extract_stub(mock_ff, mock_put, mock_load):
    mock_load.return_value = _tiny_png()
    item = {
        "fan_job_id": "job-456",
        "source_type": "scene",
        "scene_id": "scene-002",
        "start_tc": "00:00:06",
        "end_tc": "00:00:11",
        "duration_sec": 5.0,
        "aspect": "9:16",
    }
    result = process_mezzanine_extract_job(item)
    assert result["output_type"] == "image"
    assert result["outputs"][0].endswith(".png")


def _tiny_png() -> bytes:
    from PIL import Image
    import io

    image = Image.new("RGB", (64, 64), color=(20, 10, 30))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()