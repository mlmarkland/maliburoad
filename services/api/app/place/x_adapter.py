import httpx

from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import default_share_text, dry_run_result, resolve_caption
from app.place.x_oauth1 import oauth1_auth_header


class XAdapter:
    channel_id = "x"

    def _oauth1_configured(self) -> bool:
        return bool(
            settings.x_api_key
            and settings.x_api_secret
            and settings.x_access_token
            and settings.x_access_token_secret
        )

    def is_configured(self) -> bool:
        return self._oauth1_configured() or bool(settings.x_bearer_token)

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        text = resolve_caption(caption, fallback=default_share_text("x"))[:280]
        if settings.placement_mode != "live" or not self.is_configured():
            return dry_run_result("x", bundle.bundle_id, text)

        url = "https://api.twitter.com/2/tweets"
        body = {"text": text}

        if self._oauth1_configured():
            headers = oauth1_auth_header(
                method="POST",
                url=url,
                consumer_key=settings.x_api_key,
                consumer_secret=settings.x_api_secret,
                access_token=settings.x_access_token,
                access_token_secret=settings.x_access_token_secret,
                body=body,
            )
            response = httpx.post(url, headers=headers, json=body, timeout=20.0)
        else:
            response = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.x_bearer_token}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=20.0,
            )

        response.raise_for_status()
        tweet_id = str(response.json()["data"]["id"])
        return f"x:posted:{tweet_id}"