"""Trend-continuation pullback detector using EMA and swing structure."""

import math


class PullbackEngine:
    MIN_CANDLES = 60
    MIN_IMPULSE_PERCENT = 1.5
    MIN_RETRACEMENT = 0.25
    MAX_RETRACEMENT = 0.70

    def __init__(self):
        pass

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

    @staticmethod
    def _ema(values, period):
        if not values:
            return []
        alpha = 2.0 / (period + 1.0)
        result = [float(values[0])]
        for value in values[1:]:
            result.append(alpha * float(value) + (1.0 - alpha) * result[-1])
        return result

    @staticmethod
    def _pivots(values, find_high=True, radius=2):
        result = []
        for index in range(radius, len(values) - radius):
            window = values[index - radius:index + radius + 1]
            value = values[index]
            if find_high and value >= max(window):
                result.append((index, value))
            elif not find_high and value <= min(window):
                result.append((index, value))
        return result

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
                "engine": "PULLBACK",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": f"Need at least {self.MIN_CANDLES} valid candles",
            }

        closes = [item["close"] for item in candles]
        highs = [item["high"] for item in candles]
        lows = [item["low"] for item in candles]
        volumes = [item["volume"] for item in candles]

        ema20 = self._ema(closes, 20)
        ema50 = self._ema(closes, 50)
        current = closes[-1]
        previous = closes[-2]

        recent_ranges = [
            candles[index]["high"] - candles[index]["low"]
            for index in range(max(1, len(candles) - 14), len(candles))
        ]
        atr = sum(recent_ranges) / len(recent_ranges) if recent_ranges else 0.0
        if atr <= 0 or current <= 0:
            return {
                "engine": "PULLBACK",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": "Invalid ATR or current price",
            }

        high_pivots = self._pivots(highs, True)[-8:]
        low_pivots = self._pivots(lows, False)[-8:]
        volume_average = (
            sum(volumes[-20:-1]) / len(volumes[-20:-1])
            if len(volumes) > 1
            else 0.0
        )
        volume_confirmed = volume_average <= 0 or volumes[-1] >= volume_average * 0.8

        direction = "NONE"
        impulse_low = impulse_high = retracement = None
        trend_confirmed = False

        # Bullish trend: EMA20 above EMA50 and EMA50 rising.
        if (
            ema20[-1] > ema50[-1]
            and ema50[-1] > ema50[-10]
            and current > ema50[-1]
        ):
            eligible_lows = [point for point in low_pivots if point[0] < len(candles) - 5]
            eligible_highs = [point for point in high_pivots if point[0] < len(candles) - 3]
            for low_point in reversed(eligible_lows):
                later_highs = [point for point in eligible_highs if point[0] > low_point[0]]
                if later_highs:
                    low_point, high_point = low_point, later_highs[-1]
                    impulse_low, impulse_high = low_point[1], high_point[1]
                    impulse_size = impulse_high - impulse_low
                    if impulse_size > 0 and impulse_size / impulse_low * 100 >= self.MIN_IMPULSE_PERCENT:
                        retracement = (impulse_high - current) / impulse_size
                        trend_confirmed = True
                        break

            if (
                trend_confirmed
                and self.MIN_RETRACEMENT - 1e-6 <= retracement <= self.MAX_RETRACEMENT + 1e-6
                and min(abs(current - ema20[-1]), abs(current - ema50[-1])) <= 0.8 * atr
                and candles[-1]["close"] > candles[-1]["open"]
                and candles[-1]["close"] >= (candles[-1]["high"] + candles[-1]["low"]) / 2
            ):
                direction = "BUY"

        # Bearish trend: EMA20 below EMA50 and EMA50 falling.
        if direction == "NONE" and (
            ema20[-1] < ema50[-1]
            and ema50[-1] < ema50[-10]
            and current < ema50[-1]
        ):
            eligible_highs = [point for point in high_pivots if point[0] < len(candles) - 5]
            eligible_lows = [point for point in low_pivots if point[0] < len(candles) - 3]
            for high_point in reversed(eligible_highs):
                later_lows = [point for point in eligible_lows if point[0] > high_point[0]]
                if later_lows:
                    high_point, low_point = high_point, later_lows[-1]
                    impulse_high, impulse_low = high_point[1], low_point[1]
                    impulse_size = impulse_high - impulse_low
                    if impulse_size > 0 and impulse_size / impulse_high * 100 >= self.MIN_IMPULSE_PERCENT:
                        retracement = (current - impulse_low) / impulse_size
                        trend_confirmed = True
                        break

            if (
                trend_confirmed
                and self.MIN_RETRACEMENT <= retracement <= self.MAX_RETRACEMENT
                and min(abs(current - ema20[-1]), abs(current - ema50[-1])) <= 0.8 * atr
                and candles[-1]["close"] < candles[-1]["open"]
                and candles[-1]["close"] <= (candles[-1]["high"] + candles[-1]["low"]) / 2
            ):
                direction = "SELL"

        if direction == "NONE":
            return {
                "engine": "PULLBACK",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": "No confirmed trend pullback in the 25%-70% retracement zone",
                "details": {
                    "ema20": round(ema20[-1], 8),
                    "ema50": round(ema50[-1], 8),
                    "atr": round(atr, 8),
                    "retracement": retracement,
                },
            }

        score = 75.0
        if 0.382 <= retracement <= 0.618:
            score += 8.0
        if min(abs(current - ema20[-1]), abs(current - ema50[-1])) <= 0.4 * atr:
            score += 5.0
        if volume_confirmed:
            score += 3.0
        score = min(95.0, score)

        return {
            "engine": "PULLBACK",
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": direction,
            "score": round(score, 2),
            "confidence": round(score, 2),
            "valid": score >= 72.0,
            "reason": (
                f"{direction} trend pullback confirmed at "
                f"{retracement * 100:.1f}% retracement"
            ),
            "details": {
                "ema20": round(ema20[-1], 8),
                "ema50": round(ema50[-1], 8),
                "atr": round(atr, 8),
                "impulse_low": impulse_low,
                "impulse_high": impulse_high,
                "retracement": round(retracement, 4),
                "volume_confirmed": volume_confirmed,
            },
        }
