"""Confirmed strong candlestick-pattern detection on closed OHLC candles."""
from __future__ import annotations

import logging
import math
import pandas as pd


class CandlestickEngine:
    def __init__(self):
        self.logger = logging.getLogger("CandlestickEngine")

    def analyze(self, symbol, timeframe, candles):
        if candles is None or len(candles) < 5:
            return None
        df = pd.DataFrame(candles)
        if not {"open", "high", "low", "close"}.issubset(df.columns):
            return None
        rows = df.tail(5)
        values = rows[["open", "high", "low", "close"]].astype(float).to_numpy()
        if not all(math.isfinite(float(x)) for x in values.ravel()):
            return None
        if any(min(o, h, l, c) <= 0 or h < max(o, c) or l > min(o, c) or h < l
               for o, h, l, c in values):
            return None

        o, h, l, c = values.T
        op, hi, lo, cl = o[-1], h[-1], l[-1], c[-1]
        body = abs(cl-op)
        rng = max(hi-lo, 1e-12)
        upper, lower = hi-max(op, cl), min(op, cl)-lo
        prior = c[:-1]
        uptrend = len(prior) >= 3 and prior[-1] > prior[0]
        downtrend = len(prior) >= 3 and prior[-1] < prior[0]
        patterns = []

        # Multi-candle reversal patterns have priority over single-candle shapes.
        if c[-3] < o[-3] and abs(c[-2]-o[-2]) <= (h[-2]-l[-2])*0.35 and c[-1] > o[-1] and c[-1] >= (o[-3]+c[-3])/2 and downtrend:
            patterns.append(("MORNING_STAR", "BUY", 92))
        if c[-3] > o[-3] and abs(c[-2]-o[-2]) <= (h[-2]-l[-2])*0.35 and c[-1] < o[-1] and c[-1] <= (o[-3]+c[-3])/2 and uptrend:
            patterns.append(("EVENING_STAR", "SELL", 92))
        if c[-2] < o[-2] and c[-1] > o[-1] and op <= c[-2] and cl >= o[-2] and downtrend:
            patterns.append(("BULLISH_ENGULFING", "BUY", 90))
        if c[-2] > o[-2] and c[-1] < o[-1] and op >= c[-2] and cl <= o[-2] and uptrend:
            patterns.append(("BEARISH_ENGULFING", "SELL", 90))
        if c[-2] < o[-2] and c[-1] > o[-1] and op < c[-2] and cl > (o[-2]+c[-2])/2 and cl < o[-2] and downtrend:
            patterns.append(("PIERCING_LINE", "BUY", 86))
        if c[-2] > o[-2] and c[-1] < o[-1] and op > c[-2] and cl < (o[-2]+c[-2])/2 and cl > o[-2] and uptrend:
            patterns.append(("DARK_CLOUD_COVER", "SELL", 86))

        if all(c[i] > o[i] for i in (-3, -2, -1)) and c[-3] < c[-2] < c[-1] and o[-2] >= o[-3] and o[-2] <= c[-3] and o[-1] >= o[-2] and o[-1] <= c[-2] and uptrend:
            patterns.append(("THREE_WHITE_SOLDIERS", "BUY", 88))
        if all(c[i] < o[i] for i in (-3, -2, -1)) and c[-3] > c[-2] > c[-1] and o[-2] <= o[-3] and o[-2] >= c[-3] and o[-1] <= o[-2] and o[-1] >= c[-2] and downtrend:
            patterns.append(("THREE_BLACK_CROWS", "SELL", 88))

        if downtrend and lower >= max(body, rng*0.08)*2 and upper <= rng*0.15 and cl >= lo+rng*0.6:
            patterns.append(("HAMMER", "BUY", 85))
        if uptrend and upper >= max(body, rng*0.08)*2 and lower <= rng*0.15 and cl <= lo+rng*0.4:
            patterns.append(("SHOOTING_STAR", "SELL", 85))

        if not patterns:
            return {"engine": "CANDLE", "score": 0, "confidence": 0, "direction": "NEUTRAL",
                    "pattern": None, "patterns": [], "reason": "No confirmed strong candlestick pattern"}

        directions = {item[1] for item in patterns}
        if len(directions) != 1:
            return {"engine": "CANDLE", "score": 0, "confidence": 0, "direction": "NEUTRAL",
                    "pattern": None, "patterns": [p[0] for p in patterns],
                    "reason": "Conflicting candlestick patterns"}
        selected = max(patterns, key=lambda item: item[2])
        return {"engine": "CANDLE", "score": float(selected[2]), "confidence": float(selected[2]),
                "direction": selected[1], "pattern": selected[0],
                "patterns": [p[0] for p in patterns], "reason": selected[0]}
