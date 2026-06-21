from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from app.fan.rate_limit import _recent_job_timestamps_for_ip


@patch("app.fan.rate_limit.settings")
def test_recent_job_timestamps_paginates_dynamodb_scan(mock_settings):
    mock_settings.use_dynamodb = True
    mock_settings.aws_region = "us-east-1"
    mock_settings.fan_jobs_table = "maliburoad-fan-jobs"

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    table = MagicMock()
    table.scan.side_effect = [
        {
            "Items": [{"created_at": now}],
            "LastEvaluatedKey": {"fan_job_id": "job-1"},
        },
        {"Items": [{"created_at": now}]},
    ]

    with patch("app.fan.rate_limit._dynamodb_table", return_value=table):
        timestamps = _recent_job_timestamps_for_ip("203.0.113.1", window_hours=1)

    assert len(timestamps) == 2
    assert table.scan.call_count == 2
    assert "ExclusiveStartKey" in table.scan.call_args_list[1].kwargs