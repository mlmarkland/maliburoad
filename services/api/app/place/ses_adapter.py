from app.config import settings
from app.place.assets import placement_media_for_channel, presigned_asset_url
from app.place.channel_text import channel_text, email_body_html, email_subject
from app.place.hitl import PlacementBundleOut
from app.place.live_common import dry_run_result, email_footer


class SesEmailAdapter:
    channel_id = "email"

    def is_configured(self) -> bool:
        return bool(
            settings.ses_from_email
            and settings.ses_recipients
            and settings.ses_cross_account_role_arn
        )

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        body_text = caption or channel_text(bundle, "email")
        body_text = f"{body_text}{email_footer()}"
        asset = placement_media_for_channel(bundle, self.channel_id)
        share_url = asset.share_url if asset else None
        image_url = None
        if asset and asset.kind == "image":
            try:
                image_url = presigned_asset_url(asset, expires_in=86400)
            except Exception:
                image_url = asset.preview_url
        body_html = email_body_html(bundle, share_url=share_url, image_url=image_url)

        if settings.placement_mode != "live" or not self.is_configured():
            dry_suffix = ":video" if asset and asset.kind == "video" else (":multipart" if body_html else "")
            return dry_run_result("ses", bundle.bundle_id, body_text) + dry_suffix

        from app.place.ses_sender import send_placement_email

        recipients = [r.strip() for r in settings.ses_recipients.split(",") if r.strip()]
        response = send_placement_email(
            source=settings.ses_from_email,
            recipients=recipients,
            subject=email_subject(bundle),
            body_text=body_text,
            body_html=body_html,
            reply_to=settings.ses_reply_to or settings.ses_from_email,
        )
        return f"ses:sent:{response['MessageId']}"