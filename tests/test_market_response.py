from datetime import datetime, timezone
from core.economic_calendar import normalize_event
from core.macro_briefing import affected_markets, scenario_explanations


def test_normalize_event_preserves_missing_consensus():
    result = normalize_event({"title": "CPI", "country": "USD",
        "date": "2026-01-01T12:30:00Z", "impact": "High"})
    assert result["forecast"] is None
    assert result["impact"] == "high"


def test_us_event_maps_to_fx_crypto_indices_and_metals():
    result = affected_markets({"currency": "USD", "name": "CPI"})
    assert "EURUSD" in result["forex"]
    assert "BTC/ETH" in result["crypto"]
    assert "S&P 500 / Nasdaq 100 / Dow" in result["indices"]
    assert "Gold / Silver" in result["metals"]


def test_inflation_scenarios_are_conditional():
    scenarios = scenario_explanations({"name": "US CPI", "currency": "USD"})
    assert "بالاتر" in scenarios
    assert "پایین‌تر" in scenarios
    assert "مطابق اجماع" in scenarios
