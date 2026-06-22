import secrets

from fastapi import Header, HTTPException

from app.config import settings

OPERATOR_TOKEN_HEADER = "X-Markland-Operator-Token"


def require_operator_token(
    x_markland_operator_token: str | None = Header(None, alias=OPERATOR_TOKEN_HEADER),
) -> None:
    expected = (settings.markland_operator_token or "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="Operator token is not configured")
    provided = (x_markland_operator_token or "").strip()
    if not provided:
        raise HTTPException(status_code=401, detail="Missing operator token")
    if not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid operator token")