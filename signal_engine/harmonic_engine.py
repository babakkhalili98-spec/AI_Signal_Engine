"""XABCD harmonic-pattern detector for Gartley, Bat, Butterfly, Crab,
Deep Crab, Cypher and Shark formations.

A pattern is only promoted to a directional result when D is a confirmed
swing point, price remains near the completion zone, and the latest candle
shows a basic reversal confirmation.
"""

import math


class HarmonicEngine:
    MIN_CANDLES = 60
    PIVOT_RADIUS = 2
    MAX_D_AGE = 8
    MAX_D_DISTANCE_ATR = 1.5
    PIVOT_PROMINENCE = 0.0025

    def __init__(self):
        self.patterns = {
            "GARTLEY": {
                "ab_xa": ("target", 0.618, 0.04),
                "bc_ab": ("range", 0.382, 0.886),
                "cd_bc": ("range", 1.272, 1.618),
                "ad_xa": ("target", 0.786, 0.04),
            },
            "BAT": {
                "ab_xa": ("range", 0.382, 0.50),
                "bc_ab": ("range", 0.382, 0.886),
                "cd_bc": ("range", 1.618, 2.618),
                "ad_xa": ("target", 0.886, 0.04),
            },
            "BUTTERFLY": {
                "ab_xa": ("target", 0.786, 0.04),
                "bc_ab": ("range", 0.382, 0.886),
                "cd_bc": ("range", 1.618, 2.618),
                "ad_xa": ("range", 1.27, 1.618),
            },
            "CRAB": {
                "ab_xa": ("range", 0.382, 0.618),
                "bc_ab": ("range", 0.382, 0.886),
                "cd_bc": ("range", 2.24, 3.618),
                "ad_xa": ("target", 1.618, 0.06),
            },
            "DEEP_CRAB": {
                "ab_xa": ("target", 0.886, 0.04),
                "bc_ab": ("range", 0.382, 0.886),
                "cd_bc": ("range", 2.0, 3.618),
                "ad_xa": ("target", 1.618, 0.06),
            },
            "CYPHER": {
                "ab_xa": ("range", 0.382, 0.618),
                "xc_xa": ("range", 1.13, 1.414),
                "cd_xc": ("target", 0.786, 0.05),
            },
            "SHARK": {
                "ab_xa": ("range", 0.382, 0.618),
                "bc_ab": ("range", 1.13, 1.618),
                "cd_bc": ("range", 1.618, 2.24),
                "ad_xa": ("range", 0.886, 1.13),
            },
        }

    @staticmethod
    def _rows(data):
        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            try:
                return data.to_dict("records")
            except Exception:
                return []
        if isinstance(data, dict):
            data = data.get("candles", [])
        return list(data) if isinstance(data, (list, tuple)) else []

    def _confirmed_pivots(self, highs, lows):
        points = []
        radius = self.PIVOT_RADIUS

        for index in range(radius, len(highs) - radius):
            high_window = highs[index - radius:index + radius + 1]
            low_window = lows[index - radius:index + radius + 1]

            high_prominence = highs[index] - min(high_window)
            low_prominence = max(low_window) - lows[index]

            is_high = (
                highs[index] >= max(high_window)
                and high_prominence / max(abs(highs[index]), 1e-12)
                >= self.PIVOT_PROMINENCE
            )
            is_low = (
                lows[index] <= min(low_window)
                and low_prominence / max(abs(lows[index]), 1e-12)
                >= self.PIVOT_PROMINENCE
            )

            if is_high and is_low:
                if high_prominence >= low_prominence:
                    points.append((index, "H", highs[index]))
                else:
                    points.append((index, "L", lows[index]))
            elif is_high:
                points.append((index, "H", highs[index]))
            elif is_low:
                points.append((index, "L", lows[index]))

        points.sort(key=lambda item: item[0])

        # Consecutive pivots of the same type are compressed to the more
        # extreme point, preserving the alternating X-A-B-C-D sequence.
        alternating = []
        for point in points:
            if not alternating or alternating[-1][1] != point[1]:
                alternating.append(point)
            elif point[1] == "H" and point[2] > alternating[-1][2]:
                alternating[-1] = point
            elif point[1] == "L" and point[2] < alternating[-1][2]:
                alternating[-1] = point

        return alternating

    @staticmethod
    def _ratio(numerator, denominator):
        if denominator <= 0:
            return None
        return abs(numerator) / abs(denominator)

    @staticmethod
    def _matches(value, rule):
        if value is None:
            return False
        kind = rule[0]
        if kind == "target":
            target, tolerance = rule[1], rule[2]
            return abs(value - target) <= tolerance
        return rule[1] <= value <= rule[2]

    def _measure(self, points):
        x, a, b, c, d = points
        xa = abs(a[2] - x[2])
        ab = abs(b[2] - a[2])
        bc = abs(c[2] - b[2])
        cd = abs(d[2] - c[2])
        ad = abs(d[2] - a[2])
        xc = abs(c[2] - x[2])

        if min(xa, ab, bc, cd, ad, xc) <= 0:
            return None

        return {
            "ab_xa": self._ratio(ab, xa),
            "bc_ab": self._ratio(bc, ab),
            "cd_bc": self._ratio(cd, bc),
            "ad_xa": self._ratio(ad, xa),
            "xc_xa": self._ratio(xc, xa),
            "cd_xc": self._ratio(cd, xc),
        }

    def _match_patterns(self, points):
        ratios = self._measure(points)
        if ratios is None:
            return [], None

        matched = []
        for name, rules in self.patterns.items():
            if all(self._matches(ratios.get(key), rule) for key, rule in rules.items()):
                matched.append(name)

        return matched, ratios

    def analyze(self, symbol, timeframe, data):
        rows = self._rows(data)
        candles = []

        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                item = {
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row.get("volume", 0.0)),
                }
            except (KeyError, TypeError, ValueError):
                continue

            if (
                not all(math.isfinite(value) for value in item.values())
                or min(item["open"], item["high"], item["low"], item["close"]) <= 0
                or item["high"] < item["low"]
            ):
                continue
            candles.append(item)

        if len(candles) < self.MIN_CANDLES:
            return {
                "engine": "HARMONIC",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": f"Need at least {self.MIN_CANDLES} valid candles",
                "patterns": [],
            }

        highs = [item["high"] for item in candles]
        lows = [item["low"] for item in candles]
        closes = [item["close"] for item in candles]
        pivots = self._confirmed_pivots(highs, lows)

        if len(pivots) < 5:
            return {
                "engine": "HARMONIC",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": "Not enough alternating confirmed swing points",
                "patterns": [],
            }

        atr_ranges = [
            candles[index]["high"] - candles[index]["low"]
            for index in range(max(0, len(candles) - 14), len(candles))
        ]
        atr = sum(atr_ranges) / len(atr_ranges) if atr_ranges else 0.0
        current = closes[-1]
        previous = closes[-2]
        last_candle = candles[-1]

        detections = []
        # Search the most recent alternating five-point windows. This avoids
        # missing a valid pattern because one additional swing appeared later.
        for start in range(max(0, len(pivots) - 10), len(pivots) - 4):
            points = pivots[start:start + 5]
            if points[0][1] != points[2][1] or points[2][1] != points[4][1]:
                continue
            if points[1][1] != points[3][1] or points[0][1] == points[1][1]:
                continue

            d_index, d_type, d_price = points[-1]
            d_age = len(candles) - 1 - d_index
            if d_age < 2 or d_age > self.MAX_D_AGE:
                continue

            pattern_names, ratios = self._match_patterns(points)
            if not pattern_names:
                continue

            bullish = d_type == "L"
            direction = "BUY" if bullish else "SELL"
            if atr <= 0 or abs(current - d_price) > atr * self.MAX_D_DISTANCE_ATR:
                continue

            reversal_confirmed = (
                last_candle["close"] > last_candle["open"]
                and current >= previous
                if bullish
                else last_candle["close"] < last_candle["open"]
                and current <= previous
            )
            if not reversal_confirmed:
                continue

            detections.append({
                "patterns": pattern_names,
                "direction": direction,
                "score": 100.0,
                "confidence": 90.0,
                "d_index": d_index,
                "d_price": d_price,
                "d_age": d_age,
                "ratios": ratios,
                "points": [
                    {"index": index, "type": kind, "price": price}
                    for index, kind, price in points
                ],
            })

        if not detections:
            return {
                "engine": "HARMONIC",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "confidence": 0.0,
                "valid": False,
                "reason": "No confirmed XABCD harmonic pattern near its completion zone",
                "patterns": [],
            }

        detections.sort(key=lambda item: (item["d_index"], item["confidence"]), reverse=True)
        selected = detections[0]
        if len({item["direction"] for item in detections}) > 1:
            return {
                "engine": "HARMONIC",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "confidence": 0.0,
                "valid": False,
                "reason": "Conflicting confirmed harmonic patterns",
                "patterns": detections,
            }

        pattern_text = ", ".join(selected["patterns"])
        return {
            "engine": "HARMONIC",
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": selected["direction"],
            "score": 100.0,
            "confidence": selected["confidence"],
            "valid": True,
            "reason": f"Confirmed {pattern_text} pattern at D completion",
            "pattern": selected["patterns"][0],
            "patterns": selected["patterns"],
            "completion_price": selected["d_price"],
            "completion_age": selected["d_age"],
            "ratios": selected["ratios"],
            "points": selected["points"],
        }
