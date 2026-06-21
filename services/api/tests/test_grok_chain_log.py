"""Unit tests for Grok chain/API structured logging."""

from app.gen.grok_chain_log import chain_snapshot, log_grok_api, log_grok_chain


def test_chain_snapshot_redacts_file_id_and_omits_prompt():
    chain = {
        "mode": "extender",
        "phase": "extend",
        "planned_calls": 3,
        "api_calls_used": 2,
        "extend_hops_used": 1,
        "current_sec": 15,
        "edit_sec": 8,
        "extend_add_sec": 45,
        "extend_added_sec": 7,
        "staged_edit_file_id": "file-abcdefghijklmnop",
        "prompt": "secret prompt text",
        "last_request_id": "req-abc123",
    }
    snap = chain_snapshot(chain, fan_job_id="fan-1")
    assert snap["staged_file_id"] == "file-abc…mnop"
    assert "prompt" not in snap
    assert snap["prompt_len"] == len("secret prompt text")
    assert snap["input_sec"] == 15


def test_log_grok_chain_emits_structured_line(caplog):
    chain = {"mode": "short", "phase": "edit", "planned_calls": 1, "current_sec": 0, "edit_sec": 0}
    with caplog.at_level("INFO"):
        log_grok_chain("chain_built", fan_job_id="fan-99", chain=chain, output_mode="animated")
    assert len(caplog.records) == 1
    message = caplog.records[0].message
    assert message.startswith("grok_chain.chain_built")
    assert "fan_job_id=fan-99" in message
    assert "mode=short" in message


def test_log_grok_api_truncates_request_id(caplog):
    with caplog.at_level("INFO"):
        log_grok_api(
            "submit_ok",
            route="videos/extensions",
            request_id="0123456789abcdef0123456789abcdef",
            duration=7,
            input="file_id",
        )
    message = caplog.records[0].message
    assert "grok_api.submit_ok" in message
    assert "request_id=0123456789ab…" in message
    assert "duration=7" in message