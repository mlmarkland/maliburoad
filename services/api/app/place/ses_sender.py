"""SES send — supports cross-account role in god account (verified domain)."""

from __future__ import annotations

from typing import Any

from app.config import settings


def ses_client():
    import boto3

    role_arn = (settings.ses_cross_account_role_arn or "").strip()
    region = settings.ses_region or settings.aws_region
    if not role_arn:
        return boto3.client("ses", region_name=region)

    sts = boto3.client("sts", region_name=region)
    assumed = sts.assume_role(
        RoleArn=role_arn,
        RoleSessionName="maliburoad-placement-ses",
        DurationSeconds=900,
    )
    creds = assumed["Credentials"]
    session = boto3.Session(
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
        region_name=region,
    )
    return session.client("ses")


def send_placement_email(
    *,
    source: str,
    recipients: list[str],
    subject: str,
    body_text: str,
    body_html: str | None = None,
    reply_to: str,
) -> dict[str, Any]:
    client = ses_client()
    body: dict[str, dict[str, str]] = {
        "Text": {"Data": body_text, "Charset": "UTF-8"},
    }
    if body_html:
        body["Html"] = {"Data": body_html, "Charset": "UTF-8"}
    return client.send_email(
        Source=source,
        Destination={"ToAddresses": recipients},
        Message={
            "Subject": {"Data": subject, "Charset": "UTF-8"},
            "Body": body,
        },
        ReplyToAddresses=[reply_to],
    )