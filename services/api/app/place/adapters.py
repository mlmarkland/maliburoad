from typing import Protocol

from app.place.hitl import PlacementBundleOut


class PlacementAdapter(Protocol):
    channel_id: str

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str: ...


class StubAdapter:
    def __init__(self, channel_id: str, service: str):
        self.channel_id = channel_id
        self.service = service

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        preview = (caption or "")[:40].replace(" ", "_") or "default"
        return f"{self.service}:queued:{bundle.bundle_id[:8]}:{preview}"


ADAPTERS: dict[str, PlacementAdapter] = {
    "x": StubAdapter("x", "x-api-v2"),
    "instagram": StubAdapter("instagram", "meta-graph"),
    "youtube": StubAdapter("youtube", "youtube-data"),
    "email": StubAdapter("email", "ses"),
    "telegram": StubAdapter("telegram", "telegram-bot"),
    "sms": StubAdapter("sms", "pinpoint"),
    "whatsapp": StubAdapter("whatsapp", "whatsapp-cloud"),
}


def get_adapter(channel_id: str) -> PlacementAdapter | None:
    return ADAPTERS.get(channel_id)


def place_bundle_channels(bundle: PlacementBundleOut) -> dict[str, str]:
    results: dict[str, str] = {}
    for channel_id in bundle.social_channels + bundle.private_channels:
        adapter = get_adapter(channel_id)
        caption = bundle.captions.get(channel_id)
        if adapter:
            results[channel_id] = adapter.place(bundle, caption)
        else:
            results[channel_id] = f"manual:export:{channel_id}"
    return results