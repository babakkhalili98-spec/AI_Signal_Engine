"""Evidence-led catalogue of recurring market-pattern hypotheses.

Candidates are evaluated per instrument, timeframe, direction and regime.
Nothing in this catalogue is an active signal rule until validated.
"""
from __future__ import annotations

RESEARCH_TIMEFRAMES = ("30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
RAW_ONLY_TIMEFRAMES = ("15m",)

PATTERN_FAMILIES = {
    "trend_and_momentum": (
        "time_series_momentum", "session_momentum", "opening_range_breakout",
        "trend_pullback_continuation", "momentum_acceleration", "momentum_exhaustion",
        "multi_timeframe_trend_alignment",
    ),
    "reversal_and_mean_reversion": (
        "mean_reversion", "overextension_reversal", "failed_breakout",
        "false_breakdown", "support_resistance_rejection", "range_boundary_reversal",
        "piercing_line", "dark_cloud_cover", "engulfing", "pin_bar",
    ),
    "range_and_breakout": (
        "range_compression", "volatility_squeeze", "volatility_expansion",
        "breakout_retest", "breakout_failure", "gap_fill", "opening_range",
    ),
    "candlestick_and_price_structure": (
        "inside_bar", "outside_bar", "higher_high_higher_low",
        "lower_high_lower_low", "double_top", "double_bottom",
        "head_and_shoulders", "triangle", "flag_and_pennant",
    ),
    "volume_and_order_flow": (
        "relative_volume_spike", "volume_price_divergence", "volume_climax",
        "order_book_imbalance", "liquidity_sweep", "absorption",
        "open_interest_price_divergence", "funding_extreme",
    ),
    "calendar_and_session": (
        "hour_of_day_seasonality", "weekday_seasonality", "month_end_effect",
        "weekend_activity", "session_open_close", "session_overlap",
        "pre_news_and_post_news_drift",
    ),
    "cross_asset": (
        "rolling_positive_correlation", "rolling_negative_correlation",
        "correlation_breakdown", "dynamic_lead_lag", "leader_follower_reversal",
        "cross_market_divergence", "cross_market_confirmation",
        "relative_strength_rotation", "breadth_confirmation",
        "volatility_spillover", "jump_spillover", "tail_dependence",
        "macro_event_shock_transmission", "risk_on_risk_off_rotation",
        "safe_haven_regime_shift", "cross_venue_liquidity_spillover", "news_catalyst_chain_transmission",
        "correlation_regime_transition", "volatility_leadership",
        "shared_calendar_false_correlation",
    ),
    "risk_and_market_regime": (
        "volatility_clustering", "jump_continuation_or_reversal",
        "trend_vs_range_regime", "liquidity_regime_change",
    ),
}

RECURRING_PATTERN_HYPOTHESES = {
    "intraday_time_series_momentum": {
        "markets": ("forex", "stocks", "indices", "commodities", "crypto"),
        "test": "prior-session or early-session return versus later-session return",
        "conditioning": ("volatility", "liquidity", "volume", "scheduled_news"),
        "caution": "market, session and regime dependent; not a universal edge",
    },
    "session_open_close_continuation": {
        "markets": ("stocks", "indices", "forex", "commodities"),
        "test": "opening-period return predicts later or closing-period return",
        "conditioning": ("exchange_session", "volatility", "relative_volume", "macro_news"),
        "caution": "published ETF evidence must not be generalized to all symbols",
    },
    "volume_conditioned_momentum_reversal": {
        "markets": ("stocks", "indices", "commodities", "crypto", "forex"),
        "test": "momentum versus reversal after abnormal relative turnover",
        "conditioning": ("relative_volume", "return_dispersion", "liquidity"),
        "caution": "spot FX volume is feed-specific, not consolidated market volume",
    },
    "volatility_clustering_and_jump_risk": {
        "markets": ("crypto", "forex", "stocks", "indices", "commodities", "precious_metals"),
        "test": "conditional volatility and post-jump continuation or reversal",
        "conditioning": ("session", "weekday", "news", "liquidity"),
        "caution": "volatility predictability is not directional predictability",
    },
    "calendar_and_weekday_seasonality": {
        "markets": ("crypto", "forex", "stocks", "indices", "commodities"),
        "test": "weekday, month, quarter, holiday and weekend effects",
        "conditioning": ("sample_period", "exchange_calendar", "timezone"),
        "caution": "seasonality is unstable and vulnerable to data snooping",
    },
    "forex_candlestick_reversals": {
        "markets": ("forex",),
        "test": "piercing-line, dark-cloud-cover, engulfing and pin-bar outcomes",
        "conditioning": ("pair", "timeframe", "spread", "session", "trend_regime", "direction"),
        "caution": "costs materially reduce results; test BUY and SELL separately",
    },
    "cross_asset_lead_lag": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "rolling lead-lag, positive/negative/zero correlation, divergence and confirmation across related markets",
        "conditioning": ("rolling_correlation", "correlation_sign", "regime", "event_window", "timestamp_alignment", "session", "liquidity"),
        "caution": "leader/follower ordering can reverse; correlation is not causality",
    },
    "cross_market_shock_transmission": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "event-conditioned return, realized-volatility, jump and tail-risk spillovers across asset classes",
        "conditioning": ("event_type", "surprise_vs_consensus", "response_lag", "volatility_regime", "risk_quantile", "trading_calendar"),
        "caution": "transmission is asymmetric, regime-dependent and sensitive to synchronized timestamps",
    },
    "news_catalyst_chain": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "trace a timestamped causal hypothesis from catalyst to rates/yields, currency, risk appetite and downstream assets; compare direct and mediated responses",
        "conditioning": ("event_type", "actual_vs_consensus", "policy_path_surprise", "real_yields", "nominal_yields", "usd_basket", "risk_regime", "response_lag", "calendar_overlap"),
        "caution": "do not infer causality from a familiar narrative; isolate the surprise component and test alternative channels",
    },
    "correlation_regime_transition": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "detect when rolling conditional correlation changes magnitude, sign or stability and whether the transition persists",
        "conditioning": ("rolling_window", "volatility_regime", "liquidity_regime", "policy_regime", "event_window", "timeframe", "session"),
        "caution": "distinguish a genuine regime change from noisy estimates, overlapping windows and structural breaks",
    },
    "cross_market_divergence": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "measure failure of historically related assets to confirm a new extreme, breakout, trend leg or reversal",
        "conditioning": ("historical_relationship_state", "relative_strength", "volatility_normalization", "correlation_regime", "event_window", "lead_lag"),
        "caution": "divergence is a research alert, not an automatic reversal signal; relationships can decouple rationally",
    },
    "volatility_leadership": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "test whether realized volatility, jump intensity, range expansion, spread widening or order-book stress in one market precedes price discovery or volatility in another",
        "conditioning": ("volatility_measure", "sampling_frequency", "lag", "session", "liquidity", "event_window", "asset_class"),
        "caution": "volatility leadership is distinct from return leadership; timestamp quality and market hours are decisive",
    },
    "shared_calendar_confounding": {
        "markets": ("forex", "crypto", "stocks", "indices", "commodities", "precious_metals", "bonds"),
        "test": "test whether apparent cross-market correlation or lead-lag survives controls for shared scheduled events, overlapping announcements and market-session effects",
        "conditioning": ("event_calendar", "event_surprise", "announcement_timestamp", "market_session", "holiday", "daylight_saving", "control_assets"),
        "caution": "simultaneous response to a common cause is not evidence that one asset caused the other",
    },
}

RESEARCH_DIMENSIONS = (
    "symbol", "market", "timeframe", "direction", "hour_utc", "trading_session",
    "weekday", "month", "volatility_regime", "trend_regime", "relative_volume_bucket",
    "news_event_proximity", "spread_bucket", "data_source",
    "related_symbol", "related_market", "correlation_sign", "lead_lag",
    "event_type", "event_surprise", "response_window", "tail_quantile",
    "event_id", "event_source", "consensus_value", "actual_value",
    "surprise_standardized", "policy_shock_type", "nominal_yield_change",
    "real_yield_change", "usd_change", "volatility_measure",
    "realized_volatility", "jump_intensity", "spread_change",
    "correlation_regime_id", "regime_transition_timestamp",
    "common_event_control", "calendar_overlap_count", "market_open_state",
)


def hypotheses_for_market(market: str) -> dict:
    market = str(market).strip().lower()
    return {key: value for key, value in RECURRING_PATTERN_HYPOTHESES.items()
            if market in value["markets"]}


def research_requirements() -> tuple[str, ...]:
    return (
        "timestamped point-in-time OHLCV and source provenance",
        "per-symbol, timeframe and BUY/SELL sample counts",
        "hour, session, weekday, month and volatility/trend-regime breakdowns",
        "in-sample, walk-forward and untouched out-of-sample results",
        "spread, commission, slippage, funding and conversion costs",
        "multiple-testing and data-snooping correction",
        "benchmark against a simple no-pattern baseline",
        "confidence intervals and minimum sample-size disclosure",
        "dynamic rolling leader/follower analysis with lag and stability tests",
        "no promotion to DNA production rules before independent validation",
        "news-chain tests must isolate actual-versus-consensus surprise and competing transmission channels",
        "control shared calendar events before attributing cross-market lead-lag or causality",
        "measure volatility leadership separately from signed return leadership",
        "detect correlation regime changes with persistence and uncertainty thresholds",
        "treat divergence as a monitored condition, not an automatic contrarian trade",
        "record event IDs, publication timestamps, revisions, timezone and affected-market calendars",
    )
