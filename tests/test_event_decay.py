from datetime import datetime, timezone
from core.event_decay import event_recency


def test_recency_is_uncalibrated_and_halves():
    now = datetime(2026, 1, 1, 14, tzinfo=timezone.utc)
    result = event_recency("2026-01-01T12:00:00Z", now)
    assert result["remaining_percent"] == 50
    assert result["measured_market_impact"] is False
    assert result["score_adjustment"] == 0
    assert event_recency("2026-01-01T15:00:00Z", now) is None
    assert event_recency("2026-01-01T12:00:00Z", now, 0) is None
