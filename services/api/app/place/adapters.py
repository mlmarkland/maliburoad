from typing import Protocol

from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import dry_run_result
from app.place.ses_adapter import SesEmailAdapter
from app.place.telegram_adapter import TelegramAdapter
from app.place.x_adapter import XAdapter


class PlacementAdapter(Protocol):
    channel_id: str

    def is_configured(self) -> bool: ...

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str: ...


class StubAdapter:
    def __init__(self, channel_id: str, service: str):
        self.channel_id = channel_id
        self.service = service

    def is_configured(self) -> bool:
        return False

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        return dry_run_result(self.service, bundle.bundle_id, caption)


LIVE_ADAPTERS: dict[str, PlacementAdapter] = {
    "x": XAdapter(),
    "email": SesEmailAdapter(),
    "telegram": TelegramAdapter(),
}

STUB_ADAPTERS: dict[str, PlacementAdapter] = {
    "instagram": StubAdapter("instagram", "meta-graph"),
    "youtube": StubAdapter("youtube", "youtube-data"),
    "sms": StubAdapter("sms", "pinpoint"),
    "whatsapp": StubAdapter("whatsapp", "whatsapp-cloud"),
}


def get_adapter(channel_id: str) -> PlacementAdapter | None:
    if channel_id in LIVE_ADAPTERS:
        return LIVE_ADAPTERS[channel_id]
    return STUB_ADAPTERS.get(channel_id)


def adapter_status() -> dict:
    mode = settings.placement_mode
    channels: dict[str, dict] = {}
    for channel_id, adapter in {**LIVE_ADAPTERS, **STUB_ADAPTERS}.items():
        configured = adapter.is_configured()
        if channel_id in LIVE_ADAPTERS:
            state = "live" if mode == "live" and configured else "dry-run"
        else:
            state = "stub"
        channels[channel_id] = {
            "configured": configured,
            "mode": state,
            "live_capable": channel_id in LIVE_ADAPTERS,
        }
    return {
        "placement_mode": mode,
        "channels": channels,
    }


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