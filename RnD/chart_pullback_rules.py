"""Research-only chart pullback rule; not approved for operational DNA."""
# Minimum number of fully completed candles strictly between breakout and retest.
# User-defined thresholds by timeframe; no maximum pullback duration.
MIN_PULLBACK_BARS = {
    "15m": 20,
    "30m": 10,
    "1h": 5,
    "2h": 5,
    "4h": 5,
    "6h": 3,
    "8h": 3,
    "12h": 3,
    "1d": 3,
}


def eligible_pullback(timeframe, breakout_index, retest_index):
    minimum = MIN_PULLBACK_BARS.get(timeframe)
    # Index difference includes breakout and retest positions; > minimum
    # means at least 'minimum' fully closed candles strictly between them.
    return minimum is not None and retest_index - breakout_index > minimum


def chart_events(d, timeframe, lookback):
    """Emit retests only after the timeframe-specific minimum completed bars."""
    import numpy as np

    if timeframe not in MIN_PULLBACK_BARS:
        raise ValueError(f"Unsupported research timeframe: {timeframe}")

    high = d.high.shift(1).rolling(lookback).max().to_numpy()
    low = d.low.shift(1).rolling(lookback).min().to_numpy()
    close = d.close.to_numpy()
    high_now = d.high.to_numpy()
    low_now = d.low.to_numpy()
    out = {
        key: np.zeros(len(d), dtype=bool)
        for key in ("BUY_break", "SELL_break", "BUY_retest", "SELL_retest")
    }

    for side in (1, -1):
        label = "BUY" if side == 1 else "SELL"
        level = None
        born = -1
        for i in range(lookback, len(d)):
            if level is not None:
                invalidated = (side == 1 and close[i] < level) or (
                    side == -1 and close[i] > level
                )
                retested = eligible_pullback(timeframe, born, i) and (
                    (side == 1 and low_now[i] <= level and close[i] > level)
                    or (side == -1 and high_now[i] >= level and close[i] < level)
                )
                if invalidated:
                    level = None
                elif retested:
                    out[label + "_retest"][i] = True
                    level = None

            boundary = high[i] if side == 1 else low[i]
            broke = (side == 1 and close[i] > boundary) or (
                side == -1 and close[i] < boundary
            )
            if level is None and broke:
                out[label + "_break"][i] = True
                level = boundary
                born = i

    return out
