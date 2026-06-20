"""OAuth 1.0a request signing for X API v2 user-context writes."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlencode

from oauthlib.oauth1 import Client as OAuth1Client


def _oauth1_client(
    *,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_token_secret: str,
) -> OAuth1Client:
    return OAuth1Client(
        client_key=consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=access_token,
        resource_owner_secret=access_token_secret,
    )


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
    client = _oauth1_client(
        consumer_key=consumer_key,
        consumer_secret=consumer_secret,
        access_token=access_token,
        access_token_secret=access_token_secret,
    )
    _, headers, _ = client.sign(
        url,
        http_method=method.upper(),
        body=payload,
        headers={"Content-Type": "application/json"},
    )
    return headers


def oauth1_auth_header_urlencoded(
    *,
    method: str,
    url: str,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_token_secret: str,
    form_params: dict[str, Any] | None = None,
) -> dict[str, str]:
    payload = urlencode(form_params or {})
    client = _oauth1_client(
        consumer_key=consumer_key,
        consumer_secret=consumer_secret,
        access_token=access_token,
        access_token_secret=access_token_secret,
    )
    _, headers, _ = client.sign(
        url,
        http_method=method.upper(),
        body=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    return headers


def oauth1_auth_header_unsigned_body(
    *,
    method: str,
    url: str,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_token_secret: str,
) -> dict[str, str]:
    client = _oauth1_client(
        consumer_key=consumer_key,
        consumer_secret=consumer_secret,
        access_token=access_token,
        access_token_secret=access_token_secret,
    )
    _, headers, _ = client.sign(url, http_method=method.upper())
    return headers


def oauth1_auth_header_get(
    *,
    url: str,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_token_secret: str,
) -> dict[str, str]:
    client = _oauth1_client(
        consumer_key=consumer_key,
        consumer_secret=consumer_secret,
        access_token=access_token,
        access_token_secret=access_token_secret,
    )
    _, headers, _ = client.sign(url, http_method="GET")
    return headers