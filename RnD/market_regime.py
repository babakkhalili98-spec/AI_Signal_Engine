"""Causal research regime labels. Thresholds are hypotheses, not live DNA."""
import pandas as pd

def market_regime(close, period=50, threshold=0.01):
    """Classify trailing return at candle close; warm-up remains UNKNOWN."""
    if period < 1 or threshold <= 0 or not close.index.is_unique or not close.index.is_monotonic_increasing:
        raise ValueError("invalid regime inputs")
    change = close.pct_change(periods=period, fill_method=None)
    labels = pd.Series("UNKNOWN", index=close.index, dtype="object")
    valid = change.notna() & (close > 0) & (close.shift(period) > 0)
    labels.loc[valid] = "RANGE"
    labels.loc[valid & (change > threshold)] = "BULL"
    labels.loc[valid & (change < -threshold)] = "BEAR"
    return labels

def split_by_regime(event, close, period=50, threshold=0.01):
    if not event.index.equals(close.index):
        raise ValueError("index mismatch")
    regime = market_regime(close, period, threshold)
    return {name: event.fillna(False).astype(bool) & regime.eq(name)
            for name in ("BULL", "BEAR", "RANGE")}
