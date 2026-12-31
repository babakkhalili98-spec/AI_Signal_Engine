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

    for fast, slow in ((5, 20), (8, 21), (9, 21), (10, 30), (12, 26), (20, 50), (34, 89), (50, 100)):
        f = close.ewm(span=fast, adjust=False, min_periods=slow).mean()
        s = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        events[f"ema_cross_{fast}_{slow}"] = {
            "BUY": (f > s) & (f.shift(1) <= s.shift(1)),
            "SELL": (f < s) & (f.shift(1) >= s.shift(1)),
        }

    for fast, slow in ((5, 20), (8, 21), (9, 21), (10, 30), (12, 26), (20, 50), (34, 89), (50, 100)):
        f = close.rolling(fast, min_periods=fast).mean()
        s = close.rolling(slow, min_periods=slow).mean()
        events[f"sma_cross_{fast}_{slow}"] = {
            "BUY": (f > s) & (f.shift(1) <= s.shift(1)),
            "SELL": (f < s) & (f.shift(1) >= s.shift(1)),
        }

    for period in (5, 7, 9, 14, 18, 21, 28, 30):
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = 100 - 100/(1+rs)
        rsi = rsi.mask((loss == 0) & (gain > 0), 100.0)
        rsi = rsi.mask((loss == 0) & (gain == 0), 50.0)
        for threshold in (20, 25, 30, 35):
            events[f"rsi_{period}_oversold_{threshold}"] = {"BUY": rsi < threshold, "SELL": pd.Series(False, index=frame.index)}
        for threshold in (65, 70, 75, 80):
            events[f"rsi_{period}_overbought_{threshold}"] = {"BUY": pd.Series(False, index=frame.index), "SELL": rsi > threshold}
        events[f"rsi_{period}_bull_momentum_50"] = {"BUY": (rsi > 50) & (rsi.shift(1) <= 50), "SELL": pd.Series(False, index=frame.index)}
        events[f"rsi_{period}_bear_momentum_50"] = {"BUY": pd.Series(False, index=frame.index), "SELL": (rsi < 50) & (rsi.shift(1) >= 50)}

    for fast, slow, signal in ((5, 13, 4), (8, 21, 5), (12, 26, 9), (19, 39, 9), (24, 52, 9)):
        line = close.ewm(span=fast, adjust=False, min_periods=slow).mean() - close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
        events[f"macd_{fast}_{slow}_{signal}"] = {
            "BUY": (line > sig) & (line.shift(1) <= sig.shift(1)),
            "SELL": (line < sig) & (line.shift(1) >= sig.shift(1)),
        }

    for period in (3, 5, 8, 10, 14, 20, 30, 50):
        roc = close.pct_change(period) * 100
        events[f"momentum_roc_{period}"] = {"BUY": roc > 0, "SELL": roc < 0}

    typical = (high + low + close) / 3
    for period in (10, 14, 20, 30, 40):
        mean = typical.rolling(period, min_periods=period).mean()
        mad = typical.rolling(period, min_periods=period).apply(lambda x: float(np.mean(np.abs(x - np.mean(x)))), raw=True)
        cci = (typical - mean) / (0.015 * mad.replace(0, np.nan))
        events[f"cci_{period}"] = {"BUY": cci < -100, "SELL": cci > 100}

    tr = pd.concat([high-low, (high-close.shift()).abs(), (low-close.shift()).abs()], axis=1).max(axis=1)
    up, down = high.diff(), -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    for period in (7, 10, 14, 20, 28):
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

    for period in (10, 14, 20, 30, 40):
        mid = close.rolling(period, min_periods=period).mean()
        std = close.rolling(period, min_periods=period).std(ddof=0).replace(0, np.nan)
        z = (close-mid)/std
        for threshold in (1.5, 2.0, 2.5):
            events[f"bollinger_{period}_{threshold}"] = {"BUY": z < -threshold, "SELL": z > threshold}

    # Remaining main families: every rolling reference is shifted or uses
    # completed candles only; no future candle is used to create an event.
    prev_high = high.shift(1).rolling(20, min_periods=20).max()
    prev_low = low.shift(1).rolling(20, min_periods=20).min()
    ema20 = close.ewm(span=20, adjust=False, min_periods=20).mean()
    ema50 = close.ewm(span=50, adjust=False, min_periods=50).mean()
    atr14 = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    events["trend_ema50_slope"] = {
        "BUY": (close > ema50) & (ema50 > ema50.shift(5)),
        "SELL": (close < ema50) & (ema50 < ema50.shift(5)),
    }
    events["structure_break_20"] = {
        "BUY": close > prev_high, "SELL": close < prev_low,
    }
    near_support = (close - prev_low).abs() <= atr14 * 0.35
    near_resistance = (prev_high - close).abs() <= atr14 * 0.35
    events["support_resistance_rejection"] = {
        "BUY": near_support & (close > frame["open"]),
        "SELL": near_resistance & (close < frame["open"]),
    }
    pivot = (high.shift(1) + low.shift(1) + close.shift(1)) / 3
    events["pivots_classic_pivot_cross"] = {
        "BUY": (close > pivot) & (close.shift(1) <= pivot.shift(1)),
        "SELL": (close < pivot) & (close.shift(1) >= pivot.shift(1)),
    }
    for tenkan_n, kijun_n, span_b_n in ((7, 22, 44), (9, 26, 52), (10, 30, 60), (12, 30, 60), (20, 60, 120)):
        tenkan = (high.rolling(tenkan_n, min_periods=tenkan_n).max() + low.rolling(tenkan_n, min_periods=tenkan_n).min()) / 2
        kijun = (high.rolling(kijun_n, min_periods=kijun_n).max() + low.rolling(kijun_n, min_periods=kijun_n).min()) / 2
        span_b = (high.rolling(span_b_n, min_periods=span_b_n).max() + low.rolling(span_b_n, min_periods=span_b_n).min()) / 2
        span_a = (tenkan + kijun) / 2
        cloud_a, cloud_b = span_a.shift(kijun_n), span_b.shift(kijun_n)
        cloud_top = pd.concat([cloud_a, cloud_b], axis=1).max(axis=1)
        cloud_bottom = pd.concat([cloud_a, cloud_b], axis=1).min(axis=1)
        events[f"ichimoku_{tenkan_n}_{kijun_n}_{span_b_n}"] = {
            "BUY": (tenkan > kijun) & (close > cloud_top),
            "SELL": (tenkan < kijun) & (close < cloud_bottom),
        }
    median = (high + low) / 2
    for ao_fast, ao_slow in ((3, 10), (5, 34), (5, 35), (8, 21), (10, 30)):
        ao = median.rolling(ao_fast, min_periods=ao_fast).mean() - median.rolling(ao_slow, min_periods=ao_slow).mean()
        events[f"ao_{ao_fast}_{ao_slow}"] = {
            "BUY": (ao > 0) & (ao.shift(1) <= 0),
            "SELL": (ao < 0) & (ao.shift(1) >= 0),
        }
    events["pullback_ema20_reclaim"] = {
        "BUY": (close > ema20) & (low.shift(1) <= ema20.shift(1)) & (close > close.shift(1)) & (ema20 > ema50),
        "SELL": (close < ema20) & (high.shift(1) >= ema20.shift(1)) & (close < close.shift(1)) & (ema20 < ema50),
    }
    # Liquidity sweep: breach the previously confirmed rolling extreme and close back inside.
    events["smc_liquidity_sweep"] = {
        "BUY": (low < prev_low) & (close > prev_low),
        "SELL": (high > prev_high) & (close < prev_high),
    }
    swing_high = high.shift(1).rolling(100, min_periods=30).max()
    swing_low = low.shift(1).rolling(100, min_periods=30).min()
    span = (swing_high - swing_low).replace(0, np.nan)
    fib_618_up = swing_high - span * 0.618
    fib_618_down = swing_low + span * 0.618
    events["fibonacci_swing_618_reclaim"] = {
        "BUY": (close > fib_618_up) & (close.shift(1) <= fib_618_up.shift(1)),
        "SELL": (close < fib_618_down) & (close.shift(1) >= fib_618_down.shift(1)),
    }
    fib_levels = {
        "382": (swing_high - span * 0.382, swing_low + span * 0.382),
        "500": (swing_high - span * 0.500, swing_low + span * 0.500),
        "618": (fib_618_up, fib_618_down),
    }
    for level, (buy_level, sell_level) in fib_levels.items():
        events[f"fib_retracement_{level}"] = {
            "BUY": (close > buy_level) & (close.shift(1) <= buy_level.shift(1)),
            "SELL": (close < sell_level) & (close.shift(1) >= sell_level.shift(1)),
        }
    # Fibonacci-fan trend proxy: causal rolling regression slope bands; not a manually anchored fan drawing.
    x = np.arange(20, dtype=float)
    x_centered = x - x.mean()
    def rolling_slope(values):
        y = np.asarray(values, dtype=float)
        return float(np.dot(x_centered, y - y.mean()) / np.dot(x_centered, x_centered))
    slope = close.rolling(20, min_periods=20).apply(rolling_slope, raw=True)
    fan_mid = close.shift(1)
    fan_one = fan_mid + slope * (20 / 3)
    fan_two = fan_mid + slope * (40 / 3)
    events["fib_fan_slope_alignment"] = {
        "BUY": (slope > 0) & (close > fan_one),
        "SELL": (slope < 0) & (close < fan_one),
    }

    events.update(pattern_event_sets(frame))
    return events
