"""Single source of truth for research tool families and event routing.

Historical result files remain immutable in their original locations. New runs
use the unified R&D archive root documented in RESEARCH_CATALOG.md.
"""
MAIN_FAMILIES = (
    "trend", "structure", "support_resistance", "pivots", "ichimoku",
    "rsi", "ao", "pullback", "classic_patterns", "harmonics",
    "candlesticks", "smc", "fibonacci", "fib_retracement", "fib_fan",
)
HELPER_FAMILIES = (
    "ema", "adx", "elliott", "stochastic", "volume", "sma",
    "momentum", "cci", "macd",
)
CURRENT_MAIN_SIZES = (4, 5, 6, 7, 8)
HELPER_SIZES = (0, 1, 2, 3, 4, 5)

EVENT_PREFIX_TO_FAMILY = {
    "trend_": "trend", "structure_": "structure",
    "support_resistance_": "support_resistance", "pivots_": "pivots",
    "ichimoku_": "ichimoku", "ao_": "ao", "pullback_": "pullback",
    "smc_": "smc", "fibonacci_": "fibonacci",
    "fib_retracement_": "fib_retracement", "fib_fan_": "fib_fan",
    "classic_pattern_": "classic_patterns",
    "harmonic_pattern_": "harmonics",
    "candlestick_pattern_": "candlesticks",
    "ema_cross_": "ema", "sma_cross_": "sma", "rsi_": "rsi",
    "macd_": "macd", "momentum_": "momentum", "cci_": "cci",
    "adx_dmi_": "adx", "bollinger_": "support_resistance",
    "stochastic_": "stochastic", "elliott_": "elliott", "volume_": "volume",
    "ema_": "ema", "sma_": "sma", "momentum_": "momentum",
    "cci_": "cci", "macd_": "macd",
}

def family_for_event(event_name):
    for prefix, family in EVENT_PREFIX_TO_FAMILY.items():
        if event_name.startswith(prefix):
            return family
    return event_name.split("_", 1)[0]
