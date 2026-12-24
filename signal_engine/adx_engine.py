"""Wilder ADX and directional-movement engine."""
import math


class ADXEngine:
    def __init__(self, period=14, trend_threshold=20.0):
        self.period = int(period)
        self.trend_threshold = float(trend_threshold)
        if self.period < 2:
            raise ValueError("ADX period must be at least 2")

    def analyze(self, symbol, timeframe, data):
        rows = data.get("candles", []) if isinstance(data, dict) else data
        base = {"engine": "ADX", "symbol": symbol, "timeframe": timeframe,
                "direction": "NONE", "score": 0.0, "valid": False}
        try:
            if len(rows) < self.period * 2 + 1:
                return {**base, "reason": "Insufficient ADX history"}
            high = [float(x["high"]) for x in rows]
            low = [float(x["low"]) for x in rows]
            close = [float(x["close"]) for x in rows]
            if not all(math.isfinite(v) for v in high + low + close):
                return {**base, "reason": "Invalid OHLC values"}

            plus_dm, minus_dm, true_range = [], [], []
            for i in range(1, len(rows)):
                up = high[i] - high[i - 1]
                down = low[i - 1] - low[i]
                plus_dm.append(up if up > down and up > 0 else 0.0)
                minus_dm.append(down if down > up and down > 0 else 0.0)
                true_range.append(max(
                    high[i] - low[i],
                    abs(high[i] - close[i - 1]),
                    abs(low[i] - close[i - 1]),
                ))

            p_smooth = sum(plus_dm[:self.period])
            m_smooth = sum(minus_dm[:self.period])
            tr_smooth = sum(true_range[:self.period])
            dx_values, last_pdi, last_mdi = [], 0.0, 0.0

            for i in range(self.period - 1, len(true_range)):
                if i > self.period - 1:
                    p_smooth = p_smooth - p_smooth / self.period + plus_dm[i]
                    m_smooth = m_smooth - m_smooth / self.period + minus_dm[i]
                    tr_smooth = tr_smooth - tr_smooth / self.period + true_range[i]
                if tr_smooth <= 0:
                    continue
                pdi = 100.0 * p_smooth / tr_smooth
                mdi = 100.0 * m_smooth / tr_smooth
                dx = 100.0 * abs(pdi - mdi) / max(pdi + mdi, 1e-12)
                dx_values.append(dx)
                last_pdi, last_mdi = pdi, mdi

            if len(dx_values) < self.period:
                return {**base, "reason": "Insufficient smoothed directional movement"}
            adx = sum(dx_values[:self.period]) / self.period
            for value in dx_values[self.period:]:
                adx = ((adx * (self.period - 1)) + value) / self.period

            if adx < self.trend_threshold:
                return {**base, "reason": f"Weak trend (ADX {adx:.1f})",
                        "adx": adx, "plus_di": last_pdi, "minus_di": last_mdi}
            direction = "BUY" if last_pdi > last_mdi else "SELL" if last_mdi > last_pdi else "NONE"
            if direction == "NONE":
                return {**base, "reason": "DI lines are tied", "adx": adx}
            score = min(100.0, 60.0 + max(0.0, adx - self.trend_threshold) * 1.5)
            return {**base, "direction": direction, "score": score, "valid": True,
                    "reason": f"Wilder ADX {adx:.1f}, directional movement {direction}",
                    "adx": adx, "plus_di": last_pdi, "minus_di": last_mdi}
        except (KeyError, TypeError, ValueError, IndexError, OverflowError) as exc:
            return {**base, "reason": f"ADX unavailable: {exc}"}
