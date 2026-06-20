import base64
import json
import time
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.place.assets import download_placement_asset, placement_media_for_channel
from app.place.channel_text import channel_text
from app.place.hitl import PlacementBundleOut
from app.place.live_common import dry_run_result, placement_error
from app.place.x_oauth1 import (
    oauth1_auth_header,
    oauth1_auth_header_get,
    oauth1_auth_header_unsigned_body,
    oauth1_auth_header_urlencoded,
)

_UPLOAD_URL = "https://upload.twitter.com/1.1/media/upload.json"
_TWEET_URL = "https://api.twitter.com/2/tweets"
_CHUNK_SIZE = 4 * 1024 * 1024
_MAX_VIDEO_BYTES = 512 * 1024 * 1024
_MAX_VIDEO_PROCESS_WAIT_SEC = 120


def _stringify_params(params: dict[str, Any]) -> dict[str, str]:
    return {key: str(value) for key, value in params.items()}


def _x_upload_error(response: httpx.Response) -> str:
    try:
        payload = response.json()
        errors = payload.get("errors")
        if errors:
            return json.dumps(errors, separators=(",", ":"))
    except Exception:
        pass
    text = (response.text or "").strip()
    return text[:240] if text else f"HTTP {response.status_code}"


def _raise_x_upload(response: httpx.Response) -> None:
    if response.is_success or response.status_code == 204:
        return
    detail = _x_upload_error(response)
    raise RuntimeError(
        f"X media upload failed ({response.status_code}): {detail}"
    )


class XAdapter:
    channel_id = "x"

    def _oauth1_configured(self) -> bool:
        return bool(
            settings.x_api_key
            and settings.x_api_secret
            and settings.x_access_token
            and settings.x_access_token_secret
        )

    def is_configured(self) -> bool:
        return self._oauth1_configured() or bool(settings.x_bearer_token)

    def _oauth1_creds(self) -> dict[str, str]:
        return {
            "consumer_key": settings.x_api_key,
            "consumer_secret": settings.x_api_secret,
            "access_token": settings.x_access_token,
            "access_token_secret": settings.x_access_token_secret,
        }

    def _post_urlencoded_signed(self, params: dict[str, Any], *, timeout: float) -> httpx.Response:
        str_params = _stringify_params(params)
        body = urlencode(str_params)
        headers = oauth1_auth_header_urlencoded(
            method="POST",
            url=_UPLOAD_URL,
            form_params=str_params,
            **self._oauth1_creds(),
        )
        response = httpx.post(_UPLOAD_URL, headers=headers, content=body, timeout=timeout)
        _raise_x_upload(response)
        return response

    def _post_multipart_append(self, params: dict[str, Any], chunk: bytes) -> httpx.Response:
        form = _stringify_params(params)
        headers = oauth1_auth_header_unsigned_body(
            method="POST",
            url=_UPLOAD_URL,
            **self._oauth1_creds(),
        )
        files = {"media": ("blob", chunk, "application/octet-stream")}
        response = httpx.post(
            _UPLOAD_URL,
            headers=headers,
            data=form,
            files=files,
            timeout=120.0,
        )
        _raise_x_upload(response)
        return response

    def _get_media_status(self, media_id: str) -> dict[str, Any]:
        query = urlencode({"command": "STATUS", "media_id": media_id})
        url = f"{_UPLOAD_URL}?{query}"
        headers = oauth1_auth_header_get(url=url, **self._oauth1_creds())
        response = httpx.get(url, headers=headers, timeout=60.0)
        _raise_x_upload(response)
        return response.json()

    def _upload_media_simple(self, media_bytes: bytes, mime: str) -> str:
        if not self._oauth1_configured():
            raise ValueError("X OAuth 1.0 credentials required for media upload")
        params = {"media_data": base64.b64encode(media_bytes).decode("ascii")}
        if mime.startswith("image/"):
            params["media_category"] = "tweet_image"
        elif mime.startswith("video/"):
            params["media_category"] = "tweet_video"
        response = self._post_urlencoded_signed(params, timeout=60.0)
        return str(response.json()["media_id_string"])

    def _upload_media_chunked(self, media_bytes: bytes, mime: str) -> str:
        if not self._oauth1_configured():
            raise ValueError("X OAuth 1.0 credentials required for media upload")
        init_params = {
            "command": "INIT",
            "total_bytes": len(media_bytes),
            "media_type": mime,
            "media_category": "tweet_video",
        }
        init_response = self._post_urlencoded_signed(init_params, timeout=60.0)
        media_id = str(init_response.json()["media_id_string"])

        segment_index = 0
        for offset in range(0, len(media_bytes), _CHUNK_SIZE):
            chunk = media_bytes[offset : offset + _CHUNK_SIZE]
            append_params = {
                "command": "APPEND",
                "media_id": media_id,
                "segment_index": segment_index,
            }
            self._post_multipart_append(append_params, chunk)
            segment_index += 1

        finalize_params = {"command": "FINALIZE", "media_id": media_id}
        finalize_response = self._post_urlencoded_signed(finalize_params, timeout=60.0)
        processing_info = finalize_response.json().get("processing_info")
        waited = 0
        while processing_info and processing_info.get("state") in {"pending", "in_progress"}:
            wait_sec = int(processing_info.get("check_after_secs", 2))
            time.sleep(wait_sec)
            waited += wait_sec
            if waited >= _MAX_VIDEO_PROCESS_WAIT_SEC:
                raise RuntimeError("X video processing timed out before tweet could post")
            status_payload = self._get_media_status(media_id)
            processing_info = status_payload.get("processing_info")
            if processing_info and processing_info.get("state") == "failed":
                error = processing_info.get("error", {})
                message = error.get("message") or "X media processing failed"
                raise RuntimeError(message)
        return media_id

    def _upload_media(self, media_bytes: bytes, mime: str) -> str:
        if not media_bytes:
            raise ValueError("Media upload payload is empty")
        if mime.startswith("video/"):
            if len(media_bytes) > _MAX_VIDEO_BYTES:
                raise ValueError(
                    f"Video is {len(media_bytes) // (1024 * 1024)}MB — X limit is 512MB"
                )
            return self._upload_media_chunked(media_bytes, mime)
        return self._upload_media_simple(media_bytes, mime)

    def place(self, bundle: PlacementBundleOut, caption: str | None) -> str:
        text = (caption or channel_text(bundle, "x"))[:280]
        asset = placement_media_for_channel(bundle, self.channel_id)
        if settings.placement_mode != "live" or not self.is_configured():
            suffix = ":media" if asset else ""
            return dry_run_result("x", bundle.bundle_id, text) + suffix

        body: dict[str, object] = {"text": text}
        if asset and self._oauth1_configured():
            try:
                media_bytes, mime = download_placement_asset(asset)
                media_id = self._upload_media(media_bytes, mime)
                body["media"] = {"media_ids": [media_id]}
            except Exception as exc:
                return placement_error("x", exc)

        if self._oauth1_configured():
            headers = oauth1_auth_header(
                method="POST",
                url=_TWEET_URL,
                body=body,
                **self._oauth1_creds(),
            )
            response = httpx.post(_TWEET_URL, headers=headers, json=body, timeout=60.0)
        else:
            response = httpx.post(
                _TWEET_URL,
                headers={
                    "Authorization": f"Bearer {settings.x_bearer_token}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=60.0,
            )

        response.raise_for_status()
        tweet_id = str(response.json()["data"]["id"])
        return f"x:posted:{tweet_id}"