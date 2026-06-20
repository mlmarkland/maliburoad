"""Resolve per-channel text from channel_payloads with captions fallback."""

from __future__ import annotations

import html

from app.config import settings
from app.place.assets import placement_media_for_channel, presigned_asset_url, resolve_primary_asset
from app.place.hitl import PlacementBundleOut
from app.place.live_common import default_share_text, resolve_caption

EMAIL_MEDIA_TTL_SEC = 604800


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


def _email_share_url(bundle: PlacementBundleOut, asset) -> str | None:
    if asset and asset.share_url:
        return asset.share_url
    return settings.canonical_url.rstrip("/")


def build_enriched_email_html(bundle: PlacementBundleOut) -> str:
    text = channel_text(bundle, "email")
    asset = placement_media_for_channel(bundle, "email") or resolve_primary_asset(bundle)
    share_url = _email_share_url(bundle, asset)
    parts = [f"<p>{html.escape(text).replace(chr(10), '<br/>')}</p>"]

    if asset:
        try:
            if asset.kind == "video":
                video_url = presigned_asset_url(asset, expires_in=EMAIL_MEDIA_TTL_SEC)
                poster_url = None
                if asset.poster_url:
                    poster_url = asset.poster_url
                elif asset.preview_url and asset.preview_url != video_url:
                    poster_url = asset.preview_url
                poster_attr = (
                    f' poster="{html.escape(poster_url, quote=True)}"' if poster_url else ""
                )
                parts.append(
                    '<div style="max-width:560px;margin:16px 0;">'
                    f'<video controls preload="metadata"{poster_attr} '
                    'style="width:100%;max-width:560px;border-radius:8px;background:#000;">'
                    f'<source src="{html.escape(video_url, quote=True)}" type="{html.escape(asset.mime or "video/mp4", quote=True)}"/>'
                    f'<a href="{html.escape(video_url, quote=True)}">Play fan video</a>'
                    "</video>"
                    '<p style="font-size:13px;color:#666;margin-top:8px;">'
                    f'<a href="{html.escape(video_url, quote=True)}">Direct video link</a>'
                    + (
                        f' · <a href="{html.escape(share_url, quote=True)}">Share page</a>'
                        if share_url
                        else ""
                    )
                    + "</p></div>"
                )
            elif asset.kind == "image":
                image_url = presigned_asset_url(asset, expires_in=EMAIL_MEDIA_TTL_SEC)
                parts.append(
                    f'<p><img src="{html.escape(image_url, quote=True)}" alt="Malibu Road fan creation" '
                    'style="max-width:100%;height:auto;border-radius:8px;"/></p>'
                )
        except Exception:
            if asset.preview_url and asset.kind == "image":
                parts.append(
                    f'<p><img src="{html.escape(asset.preview_url, quote=True)}" alt="Malibu Road" '
                    'style="max-width:100%;height:auto;"/></p>'
                )

    if share_url:
        parts.append(f'<p><a href="{html.escape(share_url, quote=True)}">Watch Malibu Road</a></p>')

    return "\n".join(parts)


def email_body_html(bundle: PlacementBundleOut, *, share_url: str | None = None, image_url: str | None = None) -> str:
    payloads = bundle.channel_payloads
    email_format = payloads.email.format if payloads and payloads.email else "enriched"
    asset = placement_media_for_channel(bundle, "email") or resolve_primary_asset(bundle)

    if email_format == "enriched" and asset:
        return build_enriched_email_html(bundle)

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