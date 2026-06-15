from html import escape

from app.config import settings
from app.fan.jobs import FanJobStatus, get_fan_job_record
from app.fan.worker import presigned_preview_url


def _watch_cta() -> str:
    return f"{settings.canonical_url.rstrip('/')}/watch.html?utm_source=fan_share&utm_medium=social"


def share_landing_html(share_id: str) -> str:
    page_url = f"{settings.canonical_url.rstrip('/')}/s/{share_id}"
    item = get_fan_job_record(share_id)
    if not item or item.get("status") != FanJobStatus.COMPLETE.value:
        title = "Malibu Road — Fan Studio"
        description = "Create and share psychedelic neo-noir fan art."
        image = "https://img.youtube.com/vi/Q8elsnf8J04/maxresdefault.jpg"
        preview_block = "<p>Share not found or still processing.</p>"
    else:
        title = "Malibu Road — Fan Creation"
        description = item.get("message") or "Shared from the Malibu Road Fan Studio."
        outputs = item.get("outputs", [])
        image = (
            presigned_preview_url(outputs[0], expires_in=86400)
            if outputs
            else "https://img.youtube.com/vi/Q8elsnf8J04/maxresdefault.jpg"
        )
        preview_block = (
            f'<img src="{escape(image)}" alt="Malibu Road fan creation" '
            'style="max-width:100%;border-radius:8px;" />'
        )

    watch = escape(_watch_cta())
    canonical = escape(settings.canonical_url.rstrip("/"))
    page = escape(page_url)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{page}">
  <meta property="og:image" content="{escape(image)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{escape(image)}">
  <style>
    body {{
      margin: 0; min-height: 100vh; font-family: system-ui, sans-serif;
      background: #0a0612; color: #e8e0f0; padding: 2rem;
    }}
    a {{ color: #00ffd5; }}
    .wrap {{ max-width: 640px; margin: 0 auto; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Malibu Road</h1>
    <p>{escape(description)}</p>
    {preview_block}
    <p><a href="{watch}">Watch free on Tubi</a> · <a href="{canonical}/studio.html">Create your own</a></p>
  </div>
</body>
</html>"""