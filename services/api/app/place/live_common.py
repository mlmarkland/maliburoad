from app.config import settings


def resolve_caption(caption: str | None, *, fallback: str) -> str:
    text = (caption or "").strip()
    return text if text else fallback


def default_share_text(channel_id: str) -> str:
    url = settings.canonical_url.rstrip("/")
    if channel_id == "x":
        return f"Malibu Road — psychedelic neo-noir. Watch free on Tubi. {url}"
    if channel_id == "telegram":
        return f"🎬 Malibu Road — watch free on Tubi\n{url}"
    return f"Malibu Road — watch free on Tubi\n{url}"


def email_footer() -> str:
    return (
        "\n\n—\nMalibu Road · Montgomery Markland\n"
        f"Watch: {settings.canonical_url}\n"
        "You received this because you opted in to Malibu Road updates."
    )


def dry_run_result(service: str, bundle_id: str, caption: str | None) -> str:
    preview = (caption or "default")[:40].replace(" ", "_")
    return f"{service}:dry-run:{bundle_id[:8]}:{preview}"


def placement_succeeded(result: str) -> bool:
    return any(
        result.startswith(prefix)
        for prefix in ("x:posted:", "ses:sent:", "telegram:sent:")
    )


def placement_error(service: str, exc: Exception) -> str:
    detail = str(exc).strip() or exc.__class__.__name__
    if len(detail) > 200:
        detail = detail[:200]
    return f"{service}:error:{detail}"