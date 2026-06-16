import io
import re
from pathlib import PurePosixPath
from typing import Any, Callable, Iterator

import httpx

from app.config import settings
from app.fan.catalog import catalog_source_for_job, get_scene, get_template, resolve_source

PROFANITY = re.compile(
    r"\b(shit|fuck|damn|bitch|asshole|cunt)\b",
    re.IGNORECASE,
)

BLOCKED_FACE_SYNTH = re.compile(r"face\s*swap|deepfake|synthetic\s+person", re.IGNORECASE)


def _s3_client():
    import boto3

    return boto3.client("s3", region_name=settings.aws_region)


def validate_user_text(text: str | None) -> str:
    if not text:
        return ""
    cleaned = text.strip()
    if BLOCKED_FACE_SYNTH.search(cleaned):
        raise ValueError("Requested transform is not allowed for fan studio")
    if PROFANITY.search(cleaned):
        raise ValueError("Text contains blocked language")
    return cleaned


def _load_source_bytes(source: dict[str, Any]) -> bytes:
    source_key = source.get("source_key", "")
    if source_key and settings.creative_source_bucket:
        from botocore.exceptions import ClientError

        client = _s3_client()
        try:
            response = client.get_object(
                Bucket=settings.creative_source_bucket,
                Key=source_key,
            )
            return response["Body"].read()
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "NoSuchKey":
                raise

    preview_url = source.get("preview_url")
    if not preview_url:
        raise ValueError("No source asset available for this template")

    response = httpx.get(preview_url, timeout=20.0, follow_redirects=True)
    response.raise_for_status()
    return response.content


def _apply_style_filter(image, style_id: str):
    from PIL import ImageEnhance, ImageOps

    if style_id == "psychedelic":
        image = ImageEnhance.Color(image).enhance(1.8)
        image = ImageEnhance.Contrast(image).enhance(1.15)
    elif style_id in {"neo_noir", "noir"}:
        image = ImageOps.grayscale(image)
        image = ImageEnhance.Contrast(image).enhance(1.35)
    elif style_id == "neon":
        image = ImageEnhance.Color(image).enhance(1.5)
        image = ImageEnhance.Brightness(image).enhance(1.05)
    return image


def _fit_aspect(image, aspect: str):
    from PIL import Image

    ratios = {
        "1:1": (1, 1),
        "4:5": (4, 5),
        "9:16": (9, 16),
        "16:9": (16, 9),
        "2.39:1": (239, 100),
    }
    target = ratios.get(aspect, (1, 1))
    width, height = image.size
    target_ratio = target[0] / target[1]
    current_ratio = width / height

    if current_ratio > target_ratio:
        new_width = int(height * target_ratio)
        left = (width - new_width) // 2
        image = image.crop((left, 0, left + new_width, height))
    else:
        new_height = int(width / target_ratio)
        top = (height - new_height) // 2
        image = image.crop((0, top, width, top + new_height))

    sizes = {"1:1": 1080, "4:5": 1080, "9:16": 1080, "16:9": 1920, "2.39:1": 1920}
    edge = sizes.get(aspect, 1080)
    if aspect == "9:16":
        image = image.resize((edge, int(edge * 16 / 9)))
    elif aspect == "4:5":
        image = image.resize((edge, int(edge * 5 / 4)))
    elif aspect == "16:9":
        image = image.resize((edge, int(edge * 9 / 16)))
    elif aspect == "2.39:1":
        image = image.resize((edge, int(edge * 100 / 239)))
    else:
        image = image.resize((edge, edge))
    return image


def _draw_watermark(image, *, caption: str | None = None):
    from PIL import ImageDraw, ImageFont

    if image.mode != "RGB":
        image = image.convert("RGB")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    bar_height = max(48, height // 12)
    draw.rectangle(
        (0, height - bar_height, width, height),
        fill=(10, 6, 18),
    )
    brand = "montgomerymarkland.com"
    try:
        font = ImageFont.truetype("arial.ttf", max(18, bar_height // 3))
        caption_font = ImageFont.truetype("arial.ttf", max(16, bar_height // 4))
    except OSError:
        font = ImageFont.load_default()
        caption_font = font

    draw.text((16, height - bar_height + 8), brand, fill=(0, 255, 213), font=font)
    if caption:
        wrapped = caption if len(caption) <= 60 else caption[:57] + "..."
        draw.text((16, 16), wrapped, fill=(232, 224, 240), font=caption_font)
    return image


def render_image_output(
    *,
    template_id: str,
    style_id: str,
    aspect: str,
    source: dict[str, Any],
    user_text: str = "",
) -> bytes:
    from PIL import Image

    raw = _load_source_bytes(source)
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image = _apply_style_filter(image, style_id)
    image = _fit_aspect(image, aspect)

    caption = user_text
    if not caption and template_id == "quote_card":
        caption = source.get("default_quote", "")

    image = _draw_watermark(image, caption=caption if template_id != "poster_style" else None)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _put_derived_object(key: str, body: bytes, content_type: str) -> None:
    if not settings.fan_derived_bucket:
        raise ValueError("Fan derived bucket is not configured")
    client = _s3_client()
    client.put_object(
        Bucket=settings.fan_derived_bucket,
        Key=key,
        Body=body,
        ContentType=content_type,
        CacheControl="public,max-age=300",
    )


def presigned_preview_url(key: str, *, expires_in: int = 3600) -> str:
    client = _s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.fan_derived_bucket, "Key": key},
        ExpiresIn=expires_in,
    )


def _guess_content_type(key: str, output_type: str | None) -> str:
    ext = PurePosixPath(key).suffix.lower()
    if ext in {".mp4", ".m4v"}:
        return "video/mp4"
    if ext in {".webm"}:
        return "video/webm"
    if ext in {".png"}:
        return "image/png"
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext in {".webp"}:
        return "image/webp"
    if output_type == "video":
        return "video/mp4"
    return "image/png"


def stream_derived_download(
    key: str, *, job_id: str, output_type: str | None = None
) -> tuple[Callable[[], Iterator[bytes]], str, str]:
    if not settings.fan_derived_bucket:
        raise ValueError("Fan derived bucket is not configured")
    if ".." in key or key.startswith("/"):
        raise ValueError("Invalid output key")
    client = _s3_client()
    response = client.get_object(Bucket=settings.fan_derived_bucket, Key=key)
    body = response["Body"]
    content_type = response.get("ContentType") or _guess_content_type(key, output_type)
    ext = PurePosixPath(key).suffix
    if not ext:
        ext = ".mp4" if output_type == "video" else ".png"
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", job_id) or "fan"
    filename = f"malibu-road-{safe_id}{ext}"

    def iter_chunks(chunk_size: int = 256 * 1024) -> Iterator[bytes]:
        while True:
            chunk = body.read(chunk_size)
            if not chunk:
                break
            yield chunk

    return iter_chunks, content_type, filename


def process_fan_job(item: dict[str, Any]) -> dict[str, Any]:
    template_id = item["template_id"]
    template = get_template(template_id)
    if not template:
        raise ValueError(f"Unknown template: {template_id}")

    style_id = item.get("style_id", "")
    aspect = item.get("aspect", "1:1")
    user_text = validate_user_text(item.get("user_text"))
    job_id = item["fan_job_id"]
    output_type = template.get("outputType", "image")

    if template_id == "scene_clip":
        from app.fan.mezzanine_extract import needs_mezzanine_extract, process_mezzanine_extract_job

        if needs_mezzanine_extract(item):
            return process_mezzanine_extract_job(item)

        scene = get_scene(item.get("scene_id", ""))
        if not scene:
            raise ValueError("scene_id is required for scene_clip")
        preview_source = catalog_source_for_job(item)
        if not preview_source.get("source_key") and not preview_source.get("preview_url"):
            preview_source = {
                "preview_url": scene.get("preview_url"),
                "source_key": scene.get("thumb_key", ""),
            }
        preview_bytes = _load_source_bytes(preview_source)
        output_key = f"fan/{job_id}/scene-{scene['id']}.png"
        from PIL import Image

        image = Image.open(io.BytesIO(preview_bytes)).convert("RGB")
        image = _fit_aspect(image, aspect or "9:16")
        image = _draw_watermark(image, caption=scene.get("title"))
        body = io.BytesIO()
        image.save(body, format="PNG", optimize=True)
        _put_derived_object(output_key, body.getvalue(), "image/png")
        item["outputs"] = [output_key]
        item["output_type"] = "image"
        slice_note = ""
        if item.get("start_tc") and item.get("end_tc"):
            dur = item.get("duration_sec")
            dur_label = f" ({dur}s)" if dur else ""
            slice_note = f" Slice {item['start_tc']}→{item['end_tc']}{dur_label}."
        item["message"] = f"Scene still ready.{slice_note}"
        return item

    if output_type == "video":
        source = resolve_source(template_id, item.get("source_id"))
        if not source:
            raise ValueError("source_id is required for video templates")
        preview_bytes = _load_source_bytes(source)
        output_key = f"fan/{job_id}/trailer-preview.png"
        from PIL import Image

        image = Image.open(io.BytesIO(preview_bytes)).convert("RGB")
        image = _fit_aspect(image, aspect or "9:16")
        image = _draw_watermark(image, caption="Malibu Road — Watch free on Tubi")
        body = io.BytesIO()
        image.save(body, format="PNG", optimize=True)
        _put_derived_object(output_key, body.getvalue(), "image/png")
        item["outputs"] = [output_key]
        item["output_type"] = "image"
        item["message"] = "Video recut stub — watermarked preview image ready to share."
        return item

    source = catalog_source_for_job(item)
    if not source:
        source = resolve_source(template_id, item.get("source_id"))
    if not source:
        raise ValueError("source_id is required")

    png_bytes = render_image_output(
        template_id=template_id,
        style_id=style_id,
        aspect=aspect,
        source=source,
        user_text=user_text,
    )
    output_key = f"fan/{job_id}/{template_id}-{style_id}.png"
    _put_derived_object(output_key, png_bytes, "image/png")
    item["outputs"] = [output_key]
    item["output_type"] = "image"
    item["message"] = "Fan output ready — watermarked and shareable."
    return item