"""Deterministic combination planning and causal confirmation for research only."""
from itertools import combinations
from math import comb

MAIN = ("trend", "structure", "support_resistance", "pivots", "ichimoku",
        "rsi", "ao", "pullback", "classic_patterns", "harmonics",
        "candlesticks", "smc", "fibonacci", "fib_retracement", "fib_fan")
HELPERS = ("ema", "adx", "elliott", "stochastic", "volume", "sma",
           "momentum", "cci", "macd")
SIZES = (4, 5, 6, 7)

def combination_count(main=MAIN, helpers=HELPERS, helper_sizes=(2, 3)):
    return sum(comb(len(main), k) for k in SIZES) * sum(
        comb(len(helpers), k) for k in helper_sizes)

def iter_combinations(main=MAIN, helpers=HELPERS, helper_sizes=(2, 3)):
    """Each unordered family set once, deterministic order; lazy, not materialized."""
    if len(set(main)) != len(main) or len(set(helpers)) != len(helpers):
        raise ValueError("duplicate family")
    if set(main) & set(helpers):
        raise ValueError("main and helper families must be distinct")
    for k in SIZES:
        for primary in combinations(main, k):
            for h in helper_sizes:
                for secondary in combinations(helpers, h):
                    yield primary, secondary

def aligned_events(events, max_age):
    """Boolean event Series, same index. A confirmation remains valid for max_age
    completed bars after occurrence. No future values or backfilling are used.
    Call separately for each direction and contiguous data segment.
    """
    import pandas as pd
    if max_age < 0 or not events:
        raise ValueError("nonempty events and nonnegative max_age required")
    index = next(iter(events.values())).index
    if not index.is_unique or not index.is_monotonic_increasing:
        raise ValueError("index must be unique and chronological")
    aligned = []
    for series in events.values():
        if not series.index.equals(index):
            raise ValueError("event indices differ")
        active = series.fillna(False).astype(bool)
        aligned.append(active.rolling(max_age + 1, min_periods=1).max().astype(bool))
    return pd.concat(aligned, axis=1).all(axis=1)
