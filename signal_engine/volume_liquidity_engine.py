"""Relative-volume and candle-pressure evidence, separate from swing BOS."""
import math


class VolumeLiquidityEngine:
    def __init__(self, volume_period=20, minimum_relative_volume=1.5):
        self.volume_period = int(volume_period)
        self.minimum_relative_volume = float(minimum_relative_volume)

    def analyze(self, symbol, timeframe, data):
        rows = data.get("candles", []) if isinstance(data, dict) else data
        base = {"engine": "VOLUME_LIQUIDITY", "symbol": symbol, "timeframe": timeframe,
                "direction": "NONE", "score": 0.0, "valid": False}
        try:
            if rows is None or len(rows) < self.volume_period + 2:
                return {**base, "reason": "Insufficient volume history"}
            volumes = [float(x.get("volume", 0) or 0) for x in rows]
            last = rows[-1]
            open_price = float(last["open"])
            high = float(last["high"])
            low = float(last["low"])
            close = float(last["close"])
            if not all(math.isfinite(v) and v >= 0 for v in volumes):
                return {**base, "reason": "Invalid volume values"}
            if not all(math.isfinite(v) for v in (open_price, high, low, close)) or high <= low:
                return {**base, "reason": "Invalid OHLC values"}
            average = sum(volumes[-self.volume_period-1:-1]) / self.volume_period
            if average <= 0:
                return {**base, "reason": "Volume history unavailable or zero"}
            relative = volumes[-1] / average
            close_location = (close - low) / (high - low)
            if relative < self.minimum_relative_volume:
                return {**base, "reason": "No meaningful relative-volume expansion",
                        "relative_volume": round(relative, 3)}
            if close > open_price and close_location >= 0.70:
                direction = "BUY"
            elif close < open_price and close_location <= 0.30:
                direction = "SELL"
            else:
                return {**base, "reason": "Volume expansion lacks directional candle pressure",
                        "relative_volume": round(relative, 3),
                        "close_location": round(close_location, 3)}
            score = min(100.0, 65.0 + max(0.0, relative - self.minimum_relative_volume) * 25.0)
            return {**base, "direction": direction, "score": round(score, 2), "valid": True,
                    "reason": f"{direction} candle pressure with {relative:.2f}x relative volume",
                    "relative_volume": round(relative, 3),
                    "close_location": round(close_location, 3)}
        except (KeyError, TypeError, ValueError, IndexError, OverflowError) as exc:
            return {**base, "reason": f"Volume/liquidity unavailable: {exc}"}
