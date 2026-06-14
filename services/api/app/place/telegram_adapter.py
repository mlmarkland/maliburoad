import httpx

from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import default_share_text, dry_run_result, resolve_caption


class TelegramAdapter:
    channel_id = "telegram"

    def is_configured(self) -> bool:
        return bool(settings.telegram_bot_token and settings.telegram_chat_id)

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        text = resolve_caption(caption, fallback=default_share_text("telegram"))
        if settings.placement_mode != "live" or not self.is_configured():
            return dry_run_result("telegram", bundle.bundle_id, text)

        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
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