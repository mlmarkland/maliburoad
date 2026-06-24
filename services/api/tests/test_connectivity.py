from app.connectivity import load_harness_hitl_inbox


def test_load_harness_hitl_inbox_without_local_harness_path(monkeypatch):
    monkeypatch.setattr("app.config.settings.harness_inbox_s3_uri", "")
    result = load_harness_hitl_inbox()
    assert "items" in result
    assert "C:\\dev\\markland-makato-harness" not in str(result.get("note", ""))