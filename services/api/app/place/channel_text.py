"""Resolve per-channel text from channel_payloads with captions fallback."""

from __future__ import annotations

import html

from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import default_share_text, resolve_caption


def channel_text(bundle: PlacementBundleOut, channel_id: str) -> str:
    payloads = bundle.channel_payloads
    if payloads:
        if channel_id == "x" and payloads.x and payloads.x.text.strip():
            return payloads.x.text.strip()
        if channel_id == "telegram" and payloads.telegram and payloads.telegram.text.strip():
            return payloads.telegram.text.strip()
        if channel_id == "email" and payloads.email and payloads.email.body_text.strip():
            return payloads.email.body_text.strip()
    return resolve_caption(bundle.captions.get(channel_id), fallback=default_share_text(channel_id))


def email_subject(bundle: PlacementBundleOut) -> str:
    payloads = bundle.channel_payloads
    if payloads and payloads.email and payloads.email.subject.strip():
        return payloads.email.subject.strip()
    return "Malibu Road — watch now"


def email_body_html(bundle: PlacementBundleOut, *, share_url: str | None = None, image_url: str | None = None) -> str:
    payloads = bundle.channel_payloads
    if payloads and payloads.email and payloads.email.body_html.strip():
        return payloads.email.body_html.strip()

    text = channel_text(bundle, "email")
    parts = [f"<p>{html.escape(text)}</p>"]
    if share_url:
        parts.append(f'<p><a href="{html.escape(share_url)}">Watch Malibu Road</a></p>')
    if image_url:
        parts.append(
            f'<p><img src="{html.escape(image_url)}" alt="Malibu Road" style="max-width:100%;height:auto;"/></p>'
        )
    return "\n".join(parts)