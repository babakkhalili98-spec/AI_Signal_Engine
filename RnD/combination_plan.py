"""Deterministic combination planning and causal confirmation for research only."""
from itertools import combinations
from math import comb

MAIN = ("trend", "structure", "support_resistance", "pivots", "ichimoku",
        "rsi", "ao", "pullback", "classic_patterns", "harmonics",
        "candlesticks", "smc", "fibonacci", "fib_retracement", "fib_fan")
HELPERS = ("ema", "adx", "elliott", "stochastic", "volume", "sma",
           "momentum", "cci", "macd")
# Full research catalogue; focused runs select a subset without shrinking it.
ALL_MAIN_SIZES = tuple(range(1, 9))
CURRENT_TEST_MAIN_SIZES = (4, 5, 6, 7, 8)
SIZES = ALL_MAIN_SIZES

def _sizes(values, limit, minimum):
    values = tuple(values)
    if not values or len(set(values)) != len(values) or any(type(v) is not int or v < minimum or v > limit for v in values):
        raise ValueError('invalid combination sizes')
    return values

def _validate(main, helpers, sizes, helper_sizes):
    if len(set(main)) != len(main) or len(set(helpers)) != len(helpers) or set(main) & set(helpers):
        raise ValueError('duplicate or overlapping families')
    return _sizes(sizes, len(main), 1), _sizes(helper_sizes, len(helpers), 0)


def current_test_combinations(main=MAIN, helpers=HELPERS, helper_sizes=(0, 1, 2, 3, 4, 5)):
    """Lazy combinations for the focused 4-8-main-family experiment."""
    return iter_combinations(main, helpers, helper_sizes, CURRENT_TEST_MAIN_SIZES)


def combination_count(main=MAIN, helpers=HELPERS, helper_sizes=(0, 1, 2, 3, 4, 5), sizes=SIZES):
    sizes, helper_sizes = _validate(main, helpers, sizes, helper_sizes)
    return sum(comb(len(main), k) for k in sizes) * sum(
        comb(len(helpers), k) for k in helper_sizes)

def iter_combinations(main=MAIN, helpers=HELPERS, helper_sizes=(0, 1, 2, 3, 4, 5), sizes=SIZES):
    """Each unordered family set once, deterministic order; lazy, not materialized."""
    sizes, helper_sizes = _validate(main, helpers, sizes, helper_sizes)
    for k in sizes:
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
