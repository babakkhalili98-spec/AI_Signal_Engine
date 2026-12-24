from core.recurring_pattern_research import (
    RAW_ONLY_TIMEFRAMES, RESEARCH_TIMEFRAMES, hypotheses_for_market,
    research_requirements,
)


def test_research_hypotheses_cover_each_requested_market_family():
    for market in ("crypto", "forex", "stocks", "indices", "commodities", "precious_metals"):
        assert hypotheses_for_market(market)


def test_research_timeframes_exclude_fifteen_minute_signals():
    assert "15m" in RAW_ONLY_TIMEFRAMES
    assert "15m" not in RESEARCH_TIMEFRAMES
    assert "30m" in RESEARCH_TIMEFRAMES


def test_pattern_claim_requires_out_of_sample_and_cost_controls():
    requirements = research_requirements()
    assert any("out-of-sample" in item for item in requirements)
    assert any("commission" in item for item in requirements)
    assert any("multiple-testing" in item for item in requirements)
