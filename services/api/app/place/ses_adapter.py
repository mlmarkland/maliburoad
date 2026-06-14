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
        return bool(settings.ses_from_email and settings.ses_recipients)

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        body = resolve_caption(caption, fallback=default_share_text("email"))
        body = f"{body}{email_footer()}"

        if settings.placement_mode != "live" or not self.is_configured():
            return dry_run_result("ses", bundle.bundle_id, body)

        import boto3

        client = boto3.client("ses", region_name=settings.aws_region)
        recipients = [r.strip() for r in settings.ses_recipients.split(",") if r.strip()]
        response = client.send_email(
            Source=settings.ses_from_email,
            Destination={"ToAddresses": recipients},
            Message={
                "Subject": {"Data": "Malibu Road — watch now", "Charset": "UTF-8"},
                "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
            },
            ReplyToAddresses=[settings.ses_reply_to or settings.ses_from_email],
        )
        return f"ses:sent:{response['MessageId']}"