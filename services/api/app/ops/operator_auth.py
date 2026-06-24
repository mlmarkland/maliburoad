import secrets

import boto3
from botocore.exceptions import ClientError
from fastapi import Header, HTTPException

from app.config import settings

OPERATOR_TOKEN_HEADER = "X-Markland-Operator-Token"
_OPERATOR_TOKEN_CACHE: str | None = None


def _fetch_operator_token_from_secrets_manager(secret_name: str) -> str:
    client = boto3.client("secretsmanager", region_name=settings.aws_region)
    try:
        response = client.get_secret_value(SecretId=secret_name)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"ResourceNotFoundException", "AccessDeniedException"}:
            return ""
        raise
    return (response.get("SecretString") or "").strip()


def resolve_operator_token() -> str:
    """MARKLAND_OPERATOR_TOKEN env wins; else harness canonical secret (R1.2)."""
    global _OPERATOR_TOKEN_CACHE
    direct = (settings.markland_operator_token or "").strip()
    if direct:
        return direct
    if _OPERATOR_TOKEN_CACHE is not None:
        return _OPERATOR_TOKEN_CACHE
    secret_name = (settings.operator_token_secret_name or "").strip()
    if not secret_name:
        _OPERATOR_TOKEN_CACHE = ""
        return ""
    token = _fetch_operator_token_from_secrets_manager(secret_name)
    _OPERATOR_TOKEN_CACHE = token
    return token


def require_operator_token(
    x_markland_operator_token: str | None = Header(None, alias=OPERATOR_TOKEN_HEADER),
) -> None:
    expected = resolve_operator_token()
    if not expected:
        raise HTTPException(status_code=503, detail="Operator token is not configured")
    provided = (x_markland_operator_token or "").strip()
    if not provided:
        raise HTTPException(status_code=401, detail="Missing operator token")
    if not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid operator token")