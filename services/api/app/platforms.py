import json
from pathlib import Path

from app.config import settings

_PLATFORMS: dict | None = None


def _load_platforms() -> dict:
    global _PLATFORMS
    if _PLATFORMS is not None:
        return _PLATFORMS

    candidates = [
        Path(settings.platforms_path),
        Path(__file__).resolve().parents[3] / "hub" / "platforms.json",
        Path(__file__).resolve().parent / "platforms.json",
    ]
    for path in candidates:
        if path.is_file():
            _PLATFORMS = json.loads(path.read_text(encoding="utf-8"))
            return _PLATFORMS

    raise FileNotFoundError("platforms.json not found")


def resolve_platform(country: str, platform: str) -> dict:
    data = _load_platforms()
    countries = data.get("countries", {})
    country_key = country.upper() if country else data.get("default", "US")
    region = countries.get(country_key) or countries.get("DEFAULT", {})
    entry = region.get(platform)
    if not entry:
        raise KeyError(f"Platform {platform} not available for {country_key}")
    return entry