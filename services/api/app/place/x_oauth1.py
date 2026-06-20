"""OAuth 1.0a request signing for X API v2 user-context writes."""

from __future__ import annotations

import json
from typing import Any

from oauthlib.oauth1 import Client as OAuth1Client


def oauth1_auth_header(
    *,
    method: str,
    url: str,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_token_secret: str,
    body: dict[str, Any] | None = None,
) -> dict[str, str]:
    payload = json.dumps(body) if body is not None else ""
    client = OAuth1Client(
        client_key=consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=access_token,
        resource_owner_secret=access_token_secret,
    )
    _, headers, _ = client.sign(
        url,
        http_method=method.upper(),
        body=payload,
        headers={"Content-Type": "application/json"},
    )
    return headers