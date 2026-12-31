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
    for trend_period in (20, 34, 50, 100, 200):
        trend_ema = close.ewm(span=trend_period, adjust=False, min_periods=trend_period).mean()
        slope_bars = max(3, trend_period//10)
        events[f"trend_ema_{trend_period}"] = {
            "BUY": (close > trend_ema) & (trend_ema > trend_ema.shift(slope_bars)),
            "SELL": (close < trend_ema) & (trend_ema < trend_ema.shift(slope_bars)),
        }
    for structure_n in (10, 20, 30, 50, 100):
        prior_high = high.shift(1).rolling(structure_n, min_periods=structure_n).max()
        prior_low = low.shift(1).rolling(structure_n, min_periods=structure_n).min()
        events[f"structure_break_{structure_n}"] = {
            "BUY": close > prior_high, "SELL": close < prior_low,
        }
        for tolerance in (0.2, 0.35, 0.5, 0.75):
            near_support = (close - prior_low).abs() <= atr14 * tolerance
            near_resistance = (prior_high - close).abs() <= atr14 * tolerance
            events[f"support_resistance_rejection_{structure_n}_{int(tolerance*100)}"] = {
                "BUY": near_support & (close > frame["open"]),
                "SELL": near_resistance & (close < frame["open"]),
            }
    for pivot_n in (1, 5, 10, 20):
        ph = high.shift(1).rolling(pivot_n, min_periods=pivot_n).max()
        pl = low.shift(1).rolling(pivot_n, min_periods=pivot_n).min()
        pivot = (ph + pl + close.shift(1)) / 3
        events[f"pivots_rolling_{pivot_n}"] = {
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
    for pull_fast, pull_slow in ((9, 21), (20, 50), (21, 55), (34, 89), (50, 100)):
        pf = close.ewm(span=pull_fast, adjust=False, min_periods=pull_fast).mean()
        ps = close.ewm(span=pull_slow, adjust=False, min_periods=pull_slow).mean()
        events[f"pullback_ema_{pull_fast}_{pull_slow}"] = {
            "BUY": (close > pf) & (low.shift(1) <= pf.shift(1)) & (close > close.shift(1)) & (pf > ps),
            "SELL": (close < pf) & (high.shift(1) >= pf.shift(1)) & (close < close.shift(1)) & (pf < ps),
        }
    # Liquidity sweep: breach the previously confirmed rolling extreme and close back inside.
    for sweep_n in (10, 20, 30, 50, 100):
        prior_high = high.shift(1).rolling(sweep_n, min_periods=sweep_n).max()
        prior_low = low.shift(1).rolling(sweep_n, min_periods=sweep_n).min()
        events[f"smc_liquidity_sweep_{sweep_n}"] = {
            "BUY": (low < prior_low) & (close > prior_low),
            "SELL": (high > prior_high) & (close < prior_high),
        }
    for swing_n in (30, 50, 100, 150, 200):
        swing_high = high.shift(1).rolling(swing_n, min_periods=max(20, swing_n//3)).max()
        swing_low = low.shift(1).rolling(swing_n, min_periods=max(20, swing_n//3)).min()
        span = (swing_high - swing_low).replace(0, np.nan)
        retracement_levels = (0.236, 0.382, 0.5, 0.618, 0.786, 0.888, 1.0)
        extension_levels = (1.272, 1.44, 1.618)
        for level in (*retracement_levels, *extension_levels):
            tag = str(int(level*1000))
            buy_level, sell_level = swing_high-span*level, swing_low+span*level
            events[f"fibonacci_swing_{swing_n}_{tag}"] = {
                "BUY": (close > buy_level) & (close.shift(1) <= buy_level.shift(1)),
                "SELL": (close < sell_level) & (close.shift(1) >= sell_level.shift(1)),
            }
            if level <= 1.0:
                events[f"fib_retracement_{swing_n}_{tag}"] = {
                    "BUY": (close > buy_level) & (close.shift(1) <= buy_level.shift(1)),
                    "SELL": (close < sell_level) & (close.shift(1) >= sell_level.shift(1)),
                }
    # Fibonacci-fan trend proxy: causal rolling regression slope bands; not a manually anchored fan drawing.
    for fan_n in (10, 20, 30, 50):
        x = np.arange(fan_n, dtype=float)
        x_centered = x - x.mean()
        def rolling_slope(values):
            y = np.asarray(values, dtype=float)
            return float(np.dot(x_centered, y-y.mean()) / np.dot(x_centered,x_centered))
        slope = close.rolling(fan_n, min_periods=fan_n).apply(rolling_slope, raw=True)
        fan_mid = close.shift(1)
        fan_one = fan_mid + slope * (fan_n/3)
        events[f"fib_fan_slope_{fan_n}"] = {
            "BUY": (slope > 0) & (close > fan_one),
            "SELL": (slope < 0) & (close < fan_one),
        }

    for pattern_window in (90, 120, 180, 240):
        pattern_events = pattern_event_sets(frame, window=pattern_window)
        for name, sides in pattern_events.items():
            events[f"{name}_window_{pattern_window}"] = sides
    return events
