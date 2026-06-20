"""Placement secret naming — green SM contract."""

GREEN_PLACEMENT_SECRETS = {
    "telegram": "maliburoad/placement/telegram",
    "x": "maliburoad/placement/x",
}

TELEGRAM_KEYS = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
X_KEYS = (
    "X_API_KEY",
    "X_API_SECRET",
    "X_ACCESS_TOKEN",
    "X_ACCESS_TOKEN_SECRET",
    "X_BEARER_TOKEN",
)


def test_green_secret_paths_documented():
    assert GREEN_PLACEMENT_SECRETS["telegram"].startswith("maliburoad/placement/")
    assert GREEN_PLACEMENT_SECRETS["x"].startswith("maliburoad/placement/")


def test_telegram_bundle_keys():
    assert len(TELEGRAM_KEYS) == 2


def test_no_god_fallback_in_sync_script():
    from pathlib import Path

    script = Path(__file__).resolve().parents[3] / "scripts" / "sync-placement-secrets.ps1"
    text = script.read_text(encoding="utf-8")
    assert "TG-Malibu-Road-Ops-Bot" not in text
    assert 'UseProfile "default"' not in text
    assert "maliburoad/placement/telegram" in text
    assert "maliburoad/placement/x" in text