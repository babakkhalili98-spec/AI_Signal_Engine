"""Canonical cadence and scope for independent project and market reports.

This module defines report periods and stable IDs. It does not schedule jobs or
send messages; deployment scheduler and delivery adapters remain separate.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

REPORT_CADENCES = {
    "weekly": {"days": 7, "label_fa": "گزارش هفتگی پیشرفت و برآیند کار"},
    "biweekly": {"days": 14, "label_fa": "گزارش مستقل دوهفته‌ای"},
    "monthly": {"months": 1, "label_fa": "گزارش مستقل ماهانه"},
    "quarterly": {"months": 3, "label_fa": "گزارش مستقل سه‌ماهه"},
    "semiannual": {"months": 6, "label_fa": "گزارش مستقل شش‌ماهه"},
    "annual": {"months": 12, "label_fa": "گزارش مستقل سالانه"},
}

PROJECT_REPORT_SECTIONS = (
    "completed_work",
    "new_capabilities",
    "tests_and_ci",
    "data_sources_and_coverage",
    "known_gaps_and_risks",
    "decisions_and_changed_parameters",
    "next_period_priorities",
    "signal_quality_and_selectivity",
    "closed_signal_outcomes_and_target_hits",
    "fixed_risk_and_compounded_capital_scenarios",
    "strengths_weaknesses_and_failure_modes",
    "parameter_and_source_effectiveness",
)
SIGNAL_PERFORMANCE_REPORT_SECTIONS = (
    "issued_signals", "high_quality_signals", "closed_winners_losers_breakeven",
    "win_rate", "net_r", "expectancy", "profit_factor", "drawdown",
    "fixed_initial_capital_scenario", "compounded_capital_scenario",
    "strengths", "weaknesses", "failure_modes",
)

WHALE_MONITOR_SOURCES = {
    "arkham": {"url": "https://arkm.com/", "role": "wallet_entity_labels_and_large_wallet_flows", "access": "public_web_review; automated_access_requires_validation"},
    "whale_alert": {"url": "https://whale-alert.io/", "role": "large_transaction_alerts", "access": "public_alerts; custom_api_access_may_be_paid"},
    "dune": {"url": "https://dune.com/browse/dashboards", "role": "public_onchain_dashboards", "access": "public_dashboards; query_and_refresh_limits_apply"},
    "geckoterminal": {"url": "https://api.geckoterminal.com/docs/index.html", "role": "public_dex_trade_and_pool_context", "access": "public_rate_limited_api"},
}

SMART_MONEY_AUTOMATION_REFERENCES = (
    "Blockmetric", "Xoomar", "HyperliquidWatch",
    "Liqwall", "Datawallet", "CoinGlass",
)

NEWS_MONITOR_SOURCES = {
    "forex_factory": {"url": "https://nfs.faireconomy.media/ff_calendar_thisweek.json", "role": "economic_calendar"},
    "federal_reserve": {"url": "https://www.federalreserve.gov/newsevents.htm", "role": "official_speeches_and_policy"},
    "ecb": {"url": "https://www.ecb.europa.eu/press/calendars/html/index.en.html", "role": "official_speeches_and_policy"},
    "bank_of_england": {"url": "https://www.bankofengland.co.uk/news", "role": "official_speeches_and_policy"},
}

MARKET_MICROSTRUCTURE_FIELDS = (
    "order_book",
    "open_interest",
    "funding_rate",
    "volume_profile",
    "on_chain_data",
    "market_activity",
    "scan_timestamp",
    "scan_frequency",
)


def _add_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 + months
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    return date(year, month, min(value.day, monthrange(year, month)[1]))


def report_period(cadence: str, as_of: date | None = None):
    """Return inclusive (start, end) dates for the current reporting period.

    Weekly/biweekly periods are Monday-anchored. Calendar periods use the
    calendar month, quarter, half-year or year containing as_of.
    """
    if cadence not in REPORT_CADENCES:
        raise ValueError(f"Unknown report cadence: {cadence}")
    as_of = as_of or date.today()
    if cadence in ("weekly", "biweekly"):
        span = REPORT_CADENCES[cadence]["days"]
        anchor = date(2024, 1, 1)  # Monday; stable 14-day alignment.
        elapsed = (as_of - anchor).days
        start = anchor + timedelta(days=(elapsed // span) * span)
        return start, start + timedelta(days=span - 1)
    if cadence == "monthly":
        start = date(as_of.year, as_of.month, 1)
        return start, _add_months(start, 1) - timedelta(days=1)
    if cadence == "quarterly":
        month = ((as_of.month - 1) // 3) * 3 + 1
        start = date(as_of.year, month, 1)
        return start, _add_months(start, 3) - timedelta(days=1)
    if cadence == "semiannual":
        month = 1 if as_of.month <= 6 else 7
        start = date(as_of.year, month, 1)
        return start, _add_months(start, 6) - timedelta(days=1)
    start = date(as_of.year, 1, 1)
    return start, date(as_of.year, 12, 31)


def report_id(cadence: str, as_of: date | None = None) -> str:
    start, end = report_period(cadence, as_of)
    return f"PROJECT-{cadence.upper()}-{start.isoformat()}-{end.isoformat()}"
