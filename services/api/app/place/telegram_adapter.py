import httpx

from app.config import settings
from app.place.assets import asset_filename, download_placement_asset, placement_media_for_channel, presigned_asset_url
from app.place.channel_text import channel_text
from app.place.hitl import PlacementBundleOut
from app.place.live_common import dry_run_result


class TelegramAdapter:
    channel_id = "telegram"

    def is_configured(self) -> bool:
        return bool(settings.telegram_bot_token and settings.telegram_chat_id)

    def _api_base(self) -> str:
        return f"https://api.telegram.org/bot{settings.telegram_bot_token}"

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        text = caption or channel_text(bundle, "telegram")
        asset = placement_media_for_channel(bundle, self.channel_id)
        if settings.placement_mode != "live" or not self.is_configured():
            suffix = ":media" if asset else ""
            return dry_run_result("telegram", bundle.bundle_id, text) + suffix

        payloads = bundle.channel_payloads
        parse_mode = None
        if payloads and payloads.telegram:
            parse_mode = payloads.telegram.parse_mode

        if asset:
            method = "sendPhoto" if asset.kind == "image" else "sendVideo"
            url = f"{self._api_base()}/{method}"
            payload: dict[str, object] = {
                "chat_id": settings.telegram_chat_id,
                "caption": text,
                "disable_notification": False,
            }
            if parse_mode:
                payload["parse_mode"] = parse_mode
            try:
                media_bytes, mime = download_placement_asset(asset)
                files = {method.removeprefix("send").lower(): (asset_filename(asset), media_bytes, mime)}
                response = httpx.post(url, data=payload, files=files, timeout=60.0)
            except Exception:
                payload[method.removeprefix("send").lower()] = presigned_asset_url(asset, expires_in=3600)
                response = httpx.post(url, json=payload, timeout=60.0)
        else:
            url = f"{self._api_base()}/sendMessage"
            response = httpx.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": text,
                    "disable_web_page_preview": False,
                },
                timeout=20.0,
            )

        response.raise_for_status()
        message_id = str(response.json()["result"]["message_id"])
        return f"telegram:sent:{message_id}"