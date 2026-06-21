from unittest.mock import patch

from app.gen.clients.grok_imagine import GROK_EXTEND_MAX_INPUT_SEC, chain_input_sec


def test_chain_input_sec_prefers_staged_input():
    chain = {"current_sec": 17, "staged_input_sec": 15}
    assert chain_input_sec(chain) == 15


@patch("app.fan.mezzanine_extract.resolve_ffmpeg", return_value="/usr/bin/ffmpeg")
@patch("app.fan.mezzanine_extract.trim_video_bytes", return_value=(b"trimmed", 15.0))
@patch("app.gen.live_dispatch._download_remote_video", return_value=b"raw-video")
@patch("app.gen.live_dispatch.upload_grok_video_file", return_value="file_trim")
@patch("app.gen.live_dispatch._stage_remote_video_to_s3", return_value="fan/job/remix-edit.mp4")
def test_stage_edit_trims_overshoot_for_next_hop(
    mock_s3,
    mock_upload,
    mock_download,
    mock_trim,
    mock_ff,
):
    from app.gen.live_dispatch import _stage_edit_for_extend

    chain: dict = {"current_sec": 17}
    item = {"fan_job_id": "fan-trim"}
    _stage_edit_for_extend(
        chain,
        item,
        "https://example.com/17s.mp4",
        reported_sec=17,
    )
    mock_trim.assert_called_once()
    assert mock_trim.call_args.kwargs["max_duration_sec"] == float(GROK_EXTEND_MAX_INPUT_SEC)
    assert chain["staged_input_sec"] == 15.0
    mock_upload.assert_called_once_with(video_bytes=b"trimmed")