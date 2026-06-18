from app.config import settings
from app.place.hitl import PlacementBundleOut
from app.place.live_common import (
    default_share_text,
    dry_run_result,
    email_footer,
    resolve_caption,
)


class SesEmailAdapter:
    channel_id = "email"

    def is_configured(self) -> bool:
        return bool(
            settings.ses_from_email
            and settings.ses_recipients
            and settings.ses_cross_account_role_arn
        )

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        body = resolve_caption(caption, fallback=default_share_text("email"))
        body = f"{body}{email_footer()}"

        if settings.placement_mode != "live" or not self.is_configured():
            return dry_run_result("ses", bundle.bundle_id, body)

        from app.place.ses_sender import send_placement_email

        recipients = [r.strip() for r in settings.ses_recipients.split(",") if r.strip()]
        response = send_placement_email(
            source=settings.ses_from_email,
            recipients=recipients,
            subject="Malibu Road — watch now",
            body=body,
            reply_to=settings.ses_reply_to or settings.ses_from_email,
        )
        return f"ses:sent:{response['MessageId']}"