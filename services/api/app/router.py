from urllib.parse import urlencode, urlparse, urlunparse

from app.events import log_event
from app.platforms import resolve_platform


def append_utm(url: str, utm: dict[str, str]) -> str:
    parsed = urlparse(url)
    existing = dict(x.split("=", 1) for x in parsed.query.split("&") if "=" in x)
    merged = {**existing, **{k: v for k, v in utm.items() if v}}
    query = urlencode(merged)
    return urlunparse(parsed._replace(query=query))


def build_redirect(
    *,
    platform: str,
    country: str,
    utm_source: str,
    utm_medium: str,
    utm_campaign: str,
    utm_content: str,
) -> tuple[str, str]:
    entry = resolve_platform(country, platform)
    event_type = (
        "platform_click_amazon" if platform == "amazon" else "platform_click_tubi"
    )

    utm = {
        "utm_source": utm_source or "organic",
        "utm_medium": utm_medium or "organic",
        "utm_campaign": utm_campaign,
        "utm_content": utm_content,
    }

    destination = append_utm(entry["url"], utm)

    log_event(
        {
            "event_type": event_type,
            "platform": platform,
            "country": country.upper() if country else "US",
            **utm,
            "destination": destination,
        }
    )

    return destination, event_type