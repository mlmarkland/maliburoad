from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.place.adapters import adapter_status, place_bundle_channels
from app.place.hitl import Attribution, BundleAsset, BundleStatus, ChannelPayloads, EmailChannelPayload, PlacementBundleOut, XChannelPayload
from app.place.ses_adapter import SesEmailAdapter
from app.place.telegram_adapter import TelegramAdapter
from app.place.x_adapter import XAdapter


def _bundle() -> PlacementBundleOut:
    return PlacementBundleOut(
        bundle_id="test-bundle-id-1234",
        status=BundleStatus.PENDING_REVIEW,
        created_at="2026-06-14T12:00:00+00:00",
        updated_at="2026-06-14T12:00:00+00:00",
        social_channels=["x"],
        private_channels=["email", "telegram"],
        captions={"x": "Hello from Malibu Road"},
    )


client = TestClient(app)


def test_adapters_status_endpoint():
    response = client.get("/place/adapters/status")
    assert response.status_code == 200
    data = response.json()
    assert "placement_mode" in data
    assert "x" in data["channels"]


def test_adapter_status_stub_mode():
    with patch.object(settings, "placement_mode", "stub"):
        status = adapter_status()
    assert status["placement_mode"] == "stub"
    assert status["channels"]["x"]["mode"] == "dry-run"
    assert status["channels"]["instagram"]["mode"] == "stub"


def test_x_adapter_dry_run():
    adapter = XAdapter()
    result = adapter.place(_bundle(), "Tweet text")
    assert result.startswith("x:dry-run:")


@patch("app.place.x_adapter.httpx.post")
def test_x_adapter_live_oauth1(mock_post):
    mock_post.return_value = MagicMock(
        status_code=201,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"data": {"id": "999888"}}),
    )
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_api_key", "ck"
    ), patch.object(settings, "x_api_secret", "cs"), patch.object(
        settings, "x_access_token", "at"
    ), patch.object(settings, "x_access_token_secret", "ats"):
        result = XAdapter().place(_bundle(), "Live tweet")
    assert result == "x:posted:999888"
    sent_headers = mock_post.call_args.kwargs["headers"]
    assert "Authorization" in sent_headers
    assert sent_headers["Authorization"].startswith("OAuth ")


@patch("app.place.x_adapter.httpx.post")
def test_x_adapter_live_bearer_fallback(mock_post):
    mock_post.return_value = MagicMock(
        status_code=201,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"data": {"id": "111222"}}),
    )
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_bearer_token", "test-token"
    ):
        result = XAdapter().place(_bundle(), "Live tweet")
    assert result == "x:posted:111222"


@patch("app.place.ses_sender.send_placement_email")
def test_ses_adapter_live(mock_send):
    mock_send.return_value = {"MessageId": "ses-msg-1"}

    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "ses_from_email", "ops@montgomerymarkland.com"
    ), patch.object(settings, "ses_recipients", "fan@example.com"), patch.object(
        settings,
        "ses_cross_account_role_arn",
        "arn:aws:iam::100002491542:role/maliburoad-ses-sender",
    ):
        result = SesEmailAdapter().place(_bundle(), "Email body")
    assert result == "ses:sent:ses-msg-1"


@patch("app.place.telegram_adapter.httpx.post")
def test_telegram_adapter_live(mock_post):
    mock_post.return_value = MagicMock(
        status_code=200,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"result": {"message_id": 42}}),
    )
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "telegram_bot_token", "bot123"
    ), patch.object(settings, "telegram_chat_id", "-100123"):
        result = TelegramAdapter().place(_bundle(), "TG post")
    assert result == "telegram:sent:42"


def test_place_bundle_channels_mixed():
    bundle = _bundle()
    results = place_bundle_channels(bundle)
    assert results["x"].startswith("x:dry-run:")
    assert results["email"].startswith("ses:dry-run:")
    assert results["telegram"].startswith("telegram:dry-run:")


def _media_bundle() -> PlacementBundleOut:
    asset = BundleAsset(
        asset_id="asset-99",
        kind="image",
        s3_bucket="maliburoad-fan-derived-test",
        s3_key="fan/job-1/out.png",
        mime="image/png",
        share_url="https://www.montgomerymarkland.com/s/share1",
    )
    return PlacementBundleOut(
        bundle_id="media-bundle-id",
        status=BundleStatus.PENDING_REVIEW,
        created_at="2026-06-20T12:00:00+00:00",
        updated_at="2026-06-20T12:00:00+00:00",
        social_channels=["x"],
        private_channels=["email", "telegram"],
        provenance="fan_curated",
        source_ref={"fan_job_id": "job-1"},
        assets=[asset],
        attribution=Attribution(display_enabled=True),
        channel_payloads=ChannelPayloads(
            x=XChannelPayload(text="Fan media post", media_asset_id="asset-99"),
            email=EmailChannelPayload(
                subject="Fan creation",
                body_text="Plain email",
                body_html="<p>Rich email</p>",
                format="enriched",
            ),
        ),
        captions={"x": "legacy should not win"},
    )


@patch("app.place.x_adapter.XAdapter._upload_media", return_value="media-123")
@patch("app.place.x_adapter.download_placement_asset", return_value=(b"png-bytes", "image/png"))
@patch("app.place.x_adapter.httpx.post")
def test_x_adapter_live_with_media(mock_post, mock_download, mock_upload):
    mock_post.return_value = MagicMock(
        status_code=201,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"data": {"id": "tweet-media-1"}}),
    )
    bundle = _media_bundle()
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_api_key", "ck"
    ), patch.object(settings, "x_api_secret", "cs"), patch.object(
        settings, "x_access_token", "at"
    ), patch.object(settings, "x_access_token_secret", "ats"):
        result = XAdapter().place(bundle, None)
    assert result == "x:posted:tweet-media-1"
    mock_upload.assert_called_once()
    sent_body = mock_post.call_args.kwargs["json"]
    assert sent_body["media"]["media_ids"] == ["media-123"]
    assert sent_body["text"] == "Fan media post"


@patch("app.place.telegram_adapter.download_placement_asset", return_value=(b"png-bytes", "image/png"))
@patch("app.place.telegram_adapter.httpx.post")
def test_telegram_adapter_live_send_photo(mock_post, mock_download):
    mock_post.return_value = MagicMock(
        status_code=200,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"result": {"message_id": 77}}),
    )
    bundle = _media_bundle()
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "telegram_bot_token", "bot123"
    ), patch.object(settings, "telegram_chat_id", "-100123"):
        result = TelegramAdapter().place(bundle, None)
    assert result == "telegram:sent:77"
    assert mock_post.call_args.args[0].endswith("/sendPhoto")
    assert "files" in mock_post.call_args.kwargs


def _video_bundle() -> PlacementBundleOut:
    asset = BundleAsset(
        asset_id="asset-vid",
        kind="video",
        s3_bucket="maliburoad-fan-derived-test",
        s3_key="fan/job-v/clip.mp4",
        mime="video/mp4",
        poster_url="https://example.com/poster.png",
        share_url="https://www.montgomerymarkland.com/s/vid1",
    )
    return PlacementBundleOut(
        bundle_id="video-bundle-id",
        status=BundleStatus.PENDING_REVIEW,
        created_at="2026-06-20T12:00:00+00:00",
        updated_at="2026-06-20T12:00:00+00:00",
        social_channels=["x"],
        private_channels=["email"],
        provenance="fan_curated",
        source_ref={"fan_job_id": "job-v"},
        assets=[asset],
        channel_payloads=ChannelPayloads(
            x=XChannelPayload(text="Fan video", media_asset_id="asset-vid"),
            email=EmailChannelPayload(
                subject="Fan video",
                body_text="Plain",
                body_html="<p>old html</p>",
                format="enriched",
            ),
        ),
    )


@patch("app.place.channel_text.presigned_asset_url", return_value="https://example.com/video.mp4")
def test_enriched_email_html_includes_video_player(mock_presign):
    from app.place.channel_text import build_enriched_email_html

    html_out = build_enriched_email_html(_video_bundle())
    assert "<video" in html_out
    assert "video.mp4" in html_out
    assert "Direct video link" in html_out


@patch("app.place.x_adapter.XAdapter._upload_media_chunked", return_value="vid-media-9")
@patch("app.place.x_adapter.download_placement_asset", return_value=(b"mp4-bytes", "video/mp4"))
@patch("app.place.x_adapter.httpx.post")
def test_x_adapter_live_video_uses_chunked_upload(mock_post, mock_download, mock_chunked):
    mock_post.return_value = MagicMock(
        status_code=201,
        raise_for_status=MagicMock(),
        json=MagicMock(return_value={"data": {"id": "tweet-vid-1"}}),
    )
    bundle = _video_bundle()
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_api_key", "ck"
    ), patch.object(settings, "x_api_secret", "cs"), patch.object(
        settings, "x_access_token", "at"
    ), patch.object(settings, "x_access_token_secret", "ats"):
        result = XAdapter().place(bundle, None)
    assert result == "x:posted:tweet-vid-1"
    mock_chunked.assert_called_once()
    mock_post.call_args.kwargs["json"]["media"]["media_ids"] == ["vid-media-9"]


@patch("app.place.x_adapter.httpx.get")
@patch("app.place.x_adapter.XAdapter._post_multipart_append")
@patch("app.place.x_adapter.XAdapter._post_urlencoded_signed")
def test_x_adapter_chunked_upload_uses_multipart_append(mock_post_signed, mock_append, mock_get):
    init_response = MagicMock(
        status_code=202,
        json=MagicMock(return_value={"media_id_string": "vid-1"}),
    )
    finalize_response = MagicMock(
        status_code=201,
        json=MagicMock(return_value={}),
    )
    mock_post_signed.side_effect = [init_response, finalize_response]
    mock_append.return_value = MagicMock(status_code=204)

    with patch.object(settings, "x_api_key", "ck"), patch.object(
        settings, "x_api_secret", "cs"
    ), patch.object(settings, "x_access_token", "at"), patch.object(
        settings, "x_access_token_secret", "ats"
    ):
        media_id = XAdapter()._upload_media_chunked(b"0123456789", "video/mp4")
    assert media_id == "vid-1"
    mock_append.assert_called_once()
    append_params = mock_append.call_args.args[0]
    assert append_params["command"] == "APPEND"
    assert append_params["segment_index"] == 0
    mock_get.assert_not_called()


@patch("app.place.x_adapter.XAdapter._upload_media_chunked", side_effect=RuntimeError("upload failed"))
@patch("app.place.x_adapter.download_placement_asset", return_value=(b"mp4-bytes", "video/mp4"))
def test_x_adapter_video_upload_failure_returns_error(mock_download, mock_chunked):
    bundle = _video_bundle()
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "x_api_key", "ck"
    ), patch.object(settings, "x_api_secret", "cs"), patch.object(
        settings, "x_access_token", "at"
    ), patch.object(settings, "x_access_token_secret", "ats"):
        result = XAdapter().place(bundle, None)
    assert result.startswith("x:error:")
    assert "upload failed" in result


@patch("app.place.ses_sender.send_placement_email")
def test_ses_adapter_live_multipart(mock_send):
    mock_send.return_value = {"MessageId": "ses-msg-2"}
    bundle = _media_bundle()
    with patch.object(settings, "placement_mode", "live"), patch.object(
        settings, "ses_from_email", "ops@montgomerymarkland.com"
    ), patch.object(settings, "ses_recipients", "fan@example.com"), patch.object(
        settings,
        "ses_cross_account_role_arn",
        "arn:aws:iam::100002491542:role/maliburoad-ses-sender",
    ), patch(
        "app.place.channel_text.presigned_asset_url",
        return_value="https://example.com/image.png",
    ):
        result = SesEmailAdapter().place(bundle, None)
    assert result == "ses:sent:ses-msg-2"
    kwargs = mock_send.call_args.kwargs
    assert kwargs["body_text"].startswith("Plain email")
    assert "<img" in kwargs["body_html"]
    assert "Rich email" not in kwargs["body_html"]
    assert kwargs["subject"] == "Fan creation"


def test_place_bundle_channels_uses_channel_payloads_text():
    bundle = _media_bundle()
    results = place_bundle_channels(bundle)
    assert "Fan_media_post" in results["x"] or "Fan" in results["x"]
    assert results["x"].endswith(":media")
    assert results["telegram"].endswith(":media")
    assert results["email"].endswith(":multipart")