from datetime import datetime
from zoneinfo import ZoneInfo

from core.market_dominance_report import build_dominance_report, daily_report_id, report_due


def test_market_groups_are_separate_and_missing_data_is_not_invented():
    crypto = build_dominance_report("crypto", {"dominance": "BTC 54%"})
    stocks = build_dominance_report("stocks", {})
    assert "کریپتو" in crypto
    assert "سهام" in stocks
    assert "داده معتبر کافی" in stocks


def test_daily_report_time_uses_london_timezone_and_weekdays():
    tz = ZoneInfo("Europe/London")
    assert not report_due("forex", datetime(2026, 12, 21, 8, 59, tzinfo=tz))
    assert report_due("forex", datetime(2026, 12, 21, 9, 0, tzinfo=tz))
    assert not report_due("forex", datetime(2026, 12, 20, 10, 0, tzinfo=tz))
    assert report_due("crypto", datetime(2026, 12, 20, 9, 0, tzinfo=tz))



def test_daily_report_id_is_unique_per_market_and_stable_per_london_day():
    tz = ZoneInfo("Europe/London")
    now = datetime(2026, 12, 21, 9, 0, tzinfo=tz)
    assert daily_report_id("crypto", now) == "DOM-CRYPTO-2026-12-21"
    assert daily_report_id("stocks", now) != daily_report_id("crypto", now)
