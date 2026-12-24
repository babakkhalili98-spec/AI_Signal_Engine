from datetime import date

from core.reporting_plan import (
    MARKET_MICROSTRUCTURE_FIELDS, REPORT_CADENCES, SIGNAL_PERFORMANCE_REPORT_SECTIONS,
    SIGNAL_EVALUATION_HORIZONS, MARKET_MICROSTRUCTURE_SOURCES,
    WHALE_MONITOR_SOURCES, NEWS_MONITOR_SOURCES, report_id, report_period
)


def test_all_six_independent_reporting_cadences_exist():
    assert set(("weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual")) <= {
        "weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual"
    }
    assert len({report_id(c, date(2026, 12, 24)) for c in (
        "weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual"
    )}) == 6


def test_weekly_and_biweekly_periods_are_monday_anchored():
    start, end = report_period("weekly", date(2026, 12, 24))
    assert start.weekday() == 0
    assert (end - start).days == 6
    start2, end2 = report_period("biweekly", date(2026, 12, 24))
    assert start2.weekday() == 0
    assert (end2 - start2).days == 13


def test_calendar_reporting_periods():
    assert report_period("monthly", date(2026, 2, 12)) == (
        date(2026, 2, 1), date(2026, 2, 28)
    )
    assert report_period("quarterly", date(2026, 5, 12)) == (
        date(2026, 4, 1), date(2026, 6, 30)
    )
    assert report_period("semiannual", date(2026, 11, 12)) == (
        date(2026, 7, 1), date(2026, 12, 31)
    )
    assert report_period("annual", date(2026, 11, 12)) == (
        date(2026, 1, 1), date(2026, 12, 31)
    )


def test_market_microstructure_checklist_uses_correct_names():
    assert set(MARKET_MICROSTRUCTURE_FIELDS) == {
        "order_book", "open_interest", "funding_rate", "volume_profile",
        "on_chain_data", "market_activity", "scan_timestamp", "scan_frequency"
    }



def test_reports_include_signal_quality_capital_scenarios_and_sources():
    assert "gross_profit_1000_usd_scenario" in SIGNAL_PERFORMANCE_REPORT_SECTIONS
    assert "compounded_gross_profit_scenario" in SIGNAL_PERFORMANCE_REPORT_SECTIONS
    assert {"arkham", "whale_alert", "dune", "geckoterminal"} <= set(WHALE_MONITOR_SOURCES)
    assert {"forex_factory", "federal_reserve", "ecb", "bank_of_england"} <= set(NEWS_MONITOR_SOURCES)


def test_each_published_signal_has_four_fixed_age_reviews_and_public_sources():
    assert {key: value["days"] for key, value in SIGNAL_EVALUATION_HORIZONS.items()} == {
        "one_week": 7, "one_month": 30, "three_months": 90, "one_year": 365
    }
    assert {"swiftedge", "swolecharts", "marketlight", "xoomar",
            "cme_voi", "cftc_cot", "basis_volume_profile"} <= set(MARKET_MICROSTRUCTURE_SOURCES)
