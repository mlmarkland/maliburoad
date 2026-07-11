"""Generative adapter secret naming — green SM contract."""

GREEN_GEN_SECRETS = {
    # agent_curation alias first (Grok 4.5 plane), then legacy imagine names
    "grok_imagine": (
        "maliburoad/gen/agent_curation",
        "maliburoad-imagine",
        "maliburoad/gen/grok_imagine_api_key",
    ),
    "luma": ("maliburoad/gen/luma_api_key",),
    "kling": ("maliburoad/gen/kling_api_key", "maliburoad-kling"),
}


def test_grok_secret_ids():
    from app.gen.adapters import _secret_ids

    assert _secret_ids("grok_imagine") == GREEN_GEN_SECRETS["grok_imagine"]


def test_replicate_script_targets_grok():
    from pathlib import Path

    script = Path(__file__).resolve().parents[3] / "scripts" / "replicate-gen-secrets-to-green.ps1"
    text = script.read_text(encoding="utf-8")
    assert "maliburoad-imagine" in text
    assert "grok-rinx" not in text


def test_sync_gen_script_targets_green():
    from pathlib import Path

    script = Path(__file__).resolve().parents[3] / "scripts" / "sync-gen-secrets.ps1"
    text = script.read_text(encoding="utf-8")
    assert "OrganizationAccountAccessRole" in text
    assert "maliburoad-imagine" in text