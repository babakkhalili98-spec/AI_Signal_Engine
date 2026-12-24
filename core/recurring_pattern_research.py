"""Evidence-led catalogue of recurring market-pattern hypotheses.

These are research candidates, not signal rules. Each must be re-tested per
instrument, timeframe, market regime and data source before any production use.
"""
from __future__ import annotations

RECURRING_PATTERN_HYPOTHESES = {
    "intraday_time_series_momentum": {
        "markets": ("forex", "stocks", "indices", "commodities", "crypto"),
        "test": "prior-session or early-session directional return versus later-session return",
        "conditioning": ("volatility", "liquidity", "volume", "scheduled_news"),
        "evidence_strength": "multi_market_academic_evidence",
        "caution": "effect varies by market, session and liquidity regime",
    },
    "session_open_close_continuation": {
        "markets": ("stocks", "indices", "forex", "commodities"),
        "test": "opening-period return predicts closing-period return",
        "conditioning": ("volatility", "volume", "macro_news"),
        "evidence_strength": "market_specific_academic_evidence",
        "caution": "published ETF result must not be generalized to every instrument",
    },
    "volume_conditioned_momentum_reversal": {
        "markets": ("stocks", "indices", "commodities", "crypto", "forex"),
        "test": "momentum versus reversal after unusually high or low relative turnover",
        "conditioning": ("relative_volume", "return_dispersion", "liquidity"),
        "evidence_strength": "academic_evidence_with_asset_class_variation",
        "caution": "spot FX volume is broker/feed-specific, not consolidated market volume",
    },
    "volatility_clustering_and_jump_risk": {
        "markets": ("crypto", "forex", "stocks", "indices", "commodities"),
        "test": "conditional volatility, jump frequency and post-jump continuation/reversal",
        "conditioning": ("session", "weekday", "news", "liquidity"),
        "evidence_strength": "repeated_empirical_evidence",
        "caution": "volatility predictability is not directional predictability",
    },
    "calendar_and_weekday_seasonality": {
        "markets": ("crypto", "forex", "stocks", "indices", "commodities"),
        "test": "weekday, month, quarter, holiday and weekend effects in returns, volatility and volume",
        "conditioning": ("sample_period", "exchange_calendar", "timezone"),
        "evidence_strength": "mixed_and_regime_dependent",
        "caution": "crypto return effects often fail robustness tests; volume seasonality is more persistent",
    },
    "forex_candlestick_reversal_patterns": {
        "markets": ("forex",),
        "test": "piercing-line and dark-cloud-cover patterns with spread-aware entry and exit",
        "conditioning": ("pair", "timeframe", "spread", "session", "trend_regime"),
        "evidence_strength": "published_multi_pair_historical_study",
        "caution": "costs materially reduce results; avoid data-snooping and multiple-testing bias",
    },
    "cross_asset_lead_lag_and_confirmation": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals"),
        "test": "lagged returns, volatility and breadth across economically related instruments",
        "conditioning": ("rolling_correlation", "regime", "event_window", "timestamp_alignment"),
        "evidence_strength": "candidate_for_project_specific_testing",
        "caution": "correlation is unstable and does not establish causality",
    },
}

RESEARCH_TIMEFRAMES = ("30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
RAW_ONLY_TIMEFRAMES = ("15m",)


def hypotheses_for_market(market: str) -> dict:
    """Return research hypotheses relevant to a normalized market category."""
    market = str(market).strip().lower()
    return {
        key: value for key, value in RECURRING_PATTERN_HYPOTHESES.items()
        if market in value["markets"]
    }


def research_requirements() -> tuple[str, ...]:
    """Minimum controls required before accepting a recurring-pattern claim."""
    return (
        "timestamped point-in-time OHLCV and source provenance",
        "per-instrument and per-timeframe sample counts",
        "in-sample, walk-forward and untouched out-of-sample results",
        "spread, commission, slippage and relevant funding costs",
        "multiple-testing and data-snooping correction",
        "regime, session, weekday and event-window breakdowns",
        "benchmark against a simple no-pattern baseline",
        "confidence intervals and minimum sample-size disclosure",
    )
