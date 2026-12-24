from datetime import datetime
from zoneinfo import ZoneInfo

from core.forex_daily_briefing import (
    build_forex_daily_brief,
    forex_brief_due,
    format_forex_daily_brief,
)


def test_daily_forex_brief_is_due_75_minutes_after_london_open():
    london = ZoneInfo("Europe/London")
    assert not forex_brief_due(datetime(2026, 12, 24, 9, 14, tzinfo=london))
    assert forex_brief_due(datetime(2026, 12, 24, 9, 15, tzinfo=london))
    assert not forex_brief_due(datetime(2026, 12, 26, 10, 0, tzinfo=london))


def test_brief_only_includes_valid_evidence_backed_candidates():
    candidates = [
        {"symbol": "EURUSD", "direction": "BUY", "score": 82,
         "reasons": ["ساختار صعودی", "مومنتوم همسو"], "data_valid": True,
         "execution_allowed": False, "opposing_reason": "مقاومت روزانه نزدیک است"},
        {"symbol": "GBPUSD", "direction": "SELL", "score": 91,
         "reasons": ["داده ناقص"], "data_valid": False, "execution_allowed": False},
        {"symbol": "USDJPY", "direction": "SELL", "score": 65,
         "reasons": ["ضعف مومنتوم"], "data_valid": True, "execution_allowed": False},
    ]
    report = build_forex_daily_brief(candidates, "2026-12-24T09:15:00+00:00")
    assert [item["symbol"] for item in report["buy"]] == ["EURUSD"]
    assert report["sell"] == []
    assert "عامل مخالف" in format_forex_daily_brief(report)


def test_missing_data_never_produces_a_directional_forecast():
    report = build_forex_daily_brief([], data_status="STALE")
    assert report["status"] == "DATA_UNAVAILABLE"
    assert report["buy"] == []
    assert report["sell"] == []
