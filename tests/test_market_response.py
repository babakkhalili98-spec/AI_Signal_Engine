from datetime import datetime, timezone, timedelta
from core.market_response import response_retention
from core.economic_calendar import normalize_event


def test_response_retention_half_retracement():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = response_retention(100, 102, 101, start.isoformat(),
        (start + timedelta(minutes=2)).isoformat(),
        (start + timedelta(minutes=62)).isoformat(), 90)
    assert result["remaining_percent"] == 50
    assert result["measured_market_impact"] is False


def test_response_retention_reversal_and_invalid():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = response_retention(100, 102, 99, start.isoformat(),
        (start + timedelta(minutes=1)).isoformat(),
        (start + timedelta(minutes=91)).isoformat(), 90)
    assert result["remaining_percent"] == -50
    assert response_retention(100, 100, 101, start.isoformat(),
        start.isoformat(), start.isoformat(), 90) is None


def test_normalize_event_preserves_missing_consensus():
    result = normalize_event({"title": "CPI", "country": "USD",
        "date": "2026-01-01T12:30:00Z", "impact": "High"})
    assert result["forecast"] is None
    assert result["impact"] == "high"
