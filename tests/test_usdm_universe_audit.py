from datetime import date

from RnD import usdm_universe_audit as audit_module
from RnD.usdm_universe_audit import archive_url, audit, expected_archives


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


def test_current_utc_day_is_excluded():
    periods = expected_archives(2026, date(2026, 12, 31))
    assert ("daily", "2026-12-31") not in periods


def test_future_year_has_no_expected_archives():
    assert expected_archives(2026, date(2025, 1, 1)) == []


def test_audit_uses_official_archive_without_exchange_info(monkeypatch):
    calls = []

    def fake_head(url):
        calls.append(url)
        return url, 200, None

    monkeypatch.setattr(audit_module, "_head", fake_head)
    result = audit(["BTCUSDT"], [2024], date(2026, 12, 31))

    assert len(calls) == 12
    assert result["eligible_tasks"] == ["BTCUSDT:2024"]
    assert result["checks"][0]["archive_status"] == "COMPLETE"
    assert result["validation_scope"] == (
        "HISTORICAL_USDM_PERPETUAL_ARCHIVE_COVERAGE_NOT_CURRENT_LISTING_STATUS"
    )


def test_audit_excludes_symbol_year_with_missing_archive(monkeypatch):
    def fake_head(url):
        status = 404 if "2024-06" in url else 200
        return url, status, None

    monkeypatch.setattr(audit_module, "_head", fake_head)
    result = audit(["BTCUSDT"], [2024], date(2026, 12, 31))

    assert result["eligible_tasks"] == []
    assert result["checks"][0]["archive_status"] == "INCOMPLETE"
    assert len(result["checks"][0]["missing_archives"]) == 1


def test_audit_marks_archive_access_errors_ineligible(monkeypatch):
    def fake_head(url):
        return url, 451, None

    monkeypatch.setattr(audit_module, "_head", fake_head)
    result = audit(["BTCUSDT"], [2024], date(2026, 12, 31))

    assert result["eligible_tasks"] == []
    assert result["checks"][0]["archive_status"] == "ERROR"
    assert result["checks"][0]["error_archives"][0]["status_code"] == 451
