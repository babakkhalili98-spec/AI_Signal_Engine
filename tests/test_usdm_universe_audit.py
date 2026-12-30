from datetime import date

from RnD.usdm_universe_audit import archive_url, expected_archives


def test_archive_url_uses_usdm_monthly_and_symbol():
    assert archive_url("ETHUSDT", "monthly", "2024-01").endswith(
        "/monthly/klines/ETHUSDT/15m/ETHUSDT-15m-2024-01.zip"
    )


def test_complete_historical_year_uses_monthly_archives():
    periods = expected_archives(2024, date(2026, 12, 31))
    assert len(periods) == 12
    assert periods[0] == ("monthly", "2024-01")
    assert periods[-1] == ("monthly", "2024-12")


def test_current_year_checks_completed_months_and_daily_partial_month():
    periods = expected_archives(2026, date(2026, 12, 31))
    assert periods[:11] == [("monthly", f"2026-{month:02d}") for month in range(1, 12)]
    assert periods[11:] == [("daily", f"2026-12-{day:02d}") for day in range(1, 31)]


def test_future_year_has_no_expected_archives():
    assert expected_archives(2026, date(2025, 1, 1)) == []
