"""Smart-money evidence: prior-range BOS and liquidity-sweep rejection.

The active candle is deliberately excluded from prior swing levels so a
breakout/sweep can actually be detected without look-ahead contamination.
"""
import math


class SmartMoneyEngine:
    LOOKBACK = 20

    def analyze(self, symbol, timeframe, candles):
        rows = candles.get("candles", []) if isinstance(candles, dict) else candles
        base = {
            "engine": "SMART_MONEY", "symbol": symbol, "timeframe": timeframe,
            "score": 0.0, "confidence": 0.0, "direction": "NONE", "valid": False,
        }
        try:
            if rows is None or len(rows) < self.LOOKBACK + 2:
                return {**base, "reason": "Insufficient smart-money history"}
            previous = rows[-self.LOOKBACK-1:-1]
            last = rows[-1]
            prior_high = max(float(row["high"]) for row in previous)
            prior_low = min(float(row["low"]) for row in previous)
            last_open = float(last["open"])
            last_high = float(last["high"])
            last_low = float(last["low"])
            last_close = float(last["close"])
            values = [prior_high, prior_low, last_open, last_high, last_low, last_close]
            if not all(math.isfinite(value) for value in values) or prior_high <= prior_low:
                return {**base, "reason": "Invalid OHLC values"}

            if last_close > prior_high:
                direction, score, reason = "BUY", 85.0, "Bullish break of prior range structure"
            elif last_close < prior_low:
                direction, score, reason = "SELL", 85.0, "Bearish break of prior range structure"
            elif last_high > prior_high and last_close < prior_high:
                direction, score, reason = "SELL", 80.0, "Buy-side liquidity sweep and rejection"
            elif last_low < prior_low and last_close > prior_low:
                direction, score, reason = "BUY", 80.0, "Sell-side liquidity sweep and rejection"
            else:
                return {
                    **base, "reason": "No confirmed break of structure or liquidity sweep",
                    "prior_high": prior_high, "prior_low": prior_low,
                }

            return {
                **base, "direction": direction, "score": score,
                "confidence": score, "valid": True, "reason": reason,
                "prior_high": prior_high, "prior_low": prior_low,
                "swept_high": last_high > prior_high,
                "swept_low": last_low < prior_low,
            }
        except (KeyError, TypeError, ValueError, IndexError, OverflowError) as exc:
            return {**base, "reason": f"Smart-money analysis unavailable: {exc}"}
