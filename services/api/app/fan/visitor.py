"""Visitor identity for fan studio — httpOnly cookie, server-assigned UUID."""

from __future__ import annotations

import re
import uuid

VISITOR_COOKIE = "maliburoad_visitor"
COOKIE_MAX_AGE = 31_536_000  # 1 year

_VISITOR_ID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def _parse_cookie_value(cookie_header: str | None, name: str) -> str | None:
    if not cookie_header:
        return None
    for part in cookie_header.split(";"):
        piece = part.strip()
        if not piece.startswith(f"{name}="):
            continue
        value = piece.split("=", 1)[1].strip()
        if _VISITOR_ID_RE.fullmatch(value):
            return value.lower()
    return None


def parse_visitor_id(cookie_header: str | None) -> str | None:
    return _parse_cookie_value(cookie_header, VISITOR_COOKIE)


def new_visitor_id() -> str:
    return str(uuid.uuid4())


def require_visitor_id(cookie_header: str | None) -> str:
    visitor_id = parse_visitor_id(cookie_header)
    if not visitor_id:
        raise PermissionError("Visitor cookie required — open Fan Studio first")
    return visitor_id


def visitor_cookie_header(visitor_id: str) -> str:
    return (
        f"{VISITOR_COOKIE}={visitor_id}; "
        f"Path=/; Max-Age={COOKIE_MAX_AGE}; HttpOnly; SameSite=Lax"
    )