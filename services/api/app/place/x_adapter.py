import httpx

from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import default_share_text, dry_run_result, resolve_caption


class XAdapter:
    channel_id = "x"

    def is_configured(self) -> bool:
        return bool(settings.x_bearer_token)

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        text = resolve_caption(caption, fallback=default_share_text("x"))[:280]
        if settings.placement_mode != "live" or not self.is_configured():
            return dry_run_result("x", bundle.bundle_id, text)

        response = httpx.post(
            "https://api.twitter.com/2/tweets",
            headers={
                "Authorization": f"Bearer {settings.x_bearer_token}",
                "Content-Type": "application/json",
            },
            json={"text": text},
            timeout=20.0,
        )
        response.raise_for_status()
        tweet_id = str(response.json()["data"]["id"])
        return f"x:posted:{tweet_id}"