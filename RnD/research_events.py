"""Causal OHLCV event matrix for combination research.

Every event at row t is computed only from candles ending at t. Pattern engines
receive a bounded prefix ending at t; no future candles are passed to detectors.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from RnD.pattern_event_adapter import pattern_event_sets

TIMEFRAMES = ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
HORIZONS = [1, 3, 6, 12]
MIN_EVENTS = 30


def _event_sets(frame: pd.DataFrame) -> dict[str, dict[str, pd.Series]]:
    close, high, low, volume = frame["close"], frame["high"], frame["low"], frame["volume"]
    events: dict[str, dict[str, pd.Series]] = {}

    for fast, slow in ((5, 20), (10, 30), (20, 50), (50, 100)):
        f = close.ewm(span=fast, adjust=False, min_periods=slow).mean()
        s = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        events[f"ema_cross_{fast}_{slow}"] = {
            "BUY": (f > s) & (f.shift(1) <= s.shift(1)),
            "SELL": (f < s) & (f.shift(1) >= s.shift(1)),
        }

    for fast, slow in ((5, 20), (10, 30), (20, 50), (50, 100)):
        f = close.rolling(fast, min_periods=fast).mean()
        s = close.rolling(slow, min_periods=slow).mean()
        events[f"sma_cross_{fast}_{slow}"] = {
            "BUY": (f > s) & (f.shift(1) <= s.shift(1)),
            "SELL": (f < s) & (f.shift(1) >= s.shift(1)),
        }

    for period in (7, 9, 14, 18, 21, 28):
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = 100 - 100/(1+rs)
        rsi = rsi.mask((loss == 0) & (gain > 0), 100.0)
        rsi = rsi.mask((loss == 0) & (gain == 0), 50.0)
        events[f"rsi_{period}_oversold_30"] = {"BUY": rsi < 30, "SELL": pd.Series(False, index=frame.index)}
        events[f"rsi_{period}_overbought_70"] = {"BUY": pd.Series(False, index=frame.index), "SELL": rsi > 70}
        events[f"rsi_{period}_bull_momentum_50"] = {"BUY": (rsi > 50) & (rsi.shift(1) <= 50), "SELL": pd.Series(False, index=frame.index)}
        events[f"rsi_{period}_bear_momentum_50"] = {"BUY": pd.Series(False, index=frame.index), "SELL": (rsi < 50) & (rsi.shift(1) >= 50)}

    for fast, slow, signal in ((8, 21, 5), (12, 26, 9), (19, 39, 9)):
        line = close.ewm(span=fast, adjust=False, min_periods=slow).mean() - close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
        events[f"macd_{fast}_{slow}_{signal}"] = {
            "BUY": (line > sig) & (line.shift(1) <= sig.shift(1)),
            "SELL": (line < sig) & (line.shift(1) >= sig.shift(1)),
        }

    for period in (5, 10, 20, 30):
        roc = close.pct_change(period) * 100
        events[f"momentum_roc_{period}"] = {"BUY": roc > 0, "SELL": roc < 0}

    typical = (high + low + close) / 3
    for period in (14, 20, 30):
        mean = typical.rolling(period, min_periods=period).mean()
        mad = typical.rolling(period, min_periods=period).apply(lambda x: float(np.mean(np.abs(x - np.mean(x)))), raw=True)
        cci = (typical - mean) / (0.015 * mad.replace(0, np.nan))
        events[f"cci_{period}"] = {"BUY": cci < -100, "SELL": cci > 100}

    tr = pd.concat([high-low, (high-close.shift()).abs(), (low-close.shift()).abs()], axis=1).max(axis=1)
    up, down = high.diff(), -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    for period in (7, 14, 20):
        atr = tr.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        plus = 100*plus_dm.ewm(alpha=1/period, adjust=False, min_periods=period).mean()/atr
        minus = 100*minus_dm.ewm(alpha=1/period, adjust=False, min_periods=period).mean()/atr
        dx = 100*(plus-minus).abs()/(plus+minus).replace(0, np.nan)
        adx = dx.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        for level in (15, 20, 25):
            strong = adx >= level
            events[f"adx_dmi_{period}_{level}"] = {
                "BUY": strong & (plus > minus), "SELL": strong & (minus > plus)
            }

    for period in (10, 20, 30):
        mid = close.rolling(period, min_periods=period).mean()
        std = close.rolling(period, min_periods=period).std(ddof=0).replace(0, np.nan)
        z = (close-mid)/std
        for threshold in (1.5, 2.0, 2.5):
            events[f"bollinger_{period}_{threshold}"] = {"BUY": z < -threshold, "SELL": z > threshold}

    events.update(pattern_event_sets(frame))
    return events
