"""Awesome Oscillator adapter used by the signal orchestration layer.

This module intentionally exposes a small, dependency-light public API.
The previous file mixed many unrelated engines, duplicated class names and
large embedded sample outputs, making imports and maintenance fragile.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


class AOCalculator:
    """Calculate Bill Williams' Awesome Oscillator (SMA(5) - SMA(34))."""

    FAST_PERIOD = 5
    SLOW_PERIOD = 34

    def calculate(self, candles: pd.DataFrame) -> pd.Series:
        if not isinstance(candles, pd.DataFrame):
            raise TypeError("candles must be a pandas DataFrame")

        required = ("High", "Low")
        missing = [column for column in required if column not in candles.columns]
        if missing:
            raise ValueError("Missing candle columns: " + ", ".join(missing))

        high = pd.to_numeric(candles["High"], errors="coerce")
        low = pd.to_numeric(candles["Low"], errors="coerce")
        median_price = (high + low) / 2.0

        fast = median_price.rolling(
            window=self.FAST_PERIOD,
            min_periods=self.FAST_PERIOD,
        ).mean()
        slow = median_price.rolling(
            window=self.SLOW_PERIOD,
            min_periods=self.SLOW_PERIOD,
        ).mean()
        return fast - slow


class AOEngine:
    """Return a normalized AO result compatible with SignalEngine."""

    MIN_CANDLES = 35

    def __init__(self) -> None:
        self.calculator = AOCalculator()

    @staticmethod
    def _to_frame(data: Any) -> pd.DataFrame:
        """Accept normalized candle rows, OHLC arrays, or a DataFrame."""
        payload = data
        if isinstance(payload, dict):
            payload = payload.get("candles", payload)
            if isinstance(payload, dict):
                aliases = {}
                for name in ("open", "high", "low", "close", "volume"):
                    value = payload.get(name, payload.get(name.title()))
                    if value is not None:
                        aliases[name.title()] = value
                if not {"High", "Low"}.issubset(aliases):
                    raise ValueError("AO input requires High and Low candle data")
                frame = pd.DataFrame(aliases)
            else:
                frame = pd.DataFrame(payload)
        elif isinstance(payload, pd.DataFrame):
            frame = payload.copy()
        else:
            frame = pd.DataFrame(payload)

        rename = {}
        for column in frame.columns:
            normalized = str(column).strip().lower()
            if normalized in {"open", "high", "low", "close", "volume"}:
                rename[column] = normalized.title()
        frame = frame.rename(columns=rename)

        missing = [name for name in ("High", "Low") if name not in frame.columns]
        if missing:
            raise ValueError("AO input missing columns: " + ", ".join(missing))

        frame = frame.copy()
        for name in ("High", "Low"):
            frame[name] = pd.to_numeric(frame[name], errors="coerce")

        frame = frame.replace([np.inf, -np.inf], np.nan)
        frame = frame.dropna(subset=["High", "Low"])
        frame = frame.loc[frame["High"] >= frame["Low"]]
        return frame.reset_index(drop=True)

    def analyze(self, symbol: str, timeframe: str, data: Any) -> dict[str, Any]:
        base = {
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": "NONE",
            "score": 0.0,
            "valid": False,
        }
        try:
            frame = self._to_frame(data)
            if len(frame) < self.MIN_CANDLES:
                return {
                    **base,
                    "reason": (
                        "Insufficient valid candles for AO "
                        f"(minimum {self.MIN_CANDLES}, received {len(frame)})"
                    ),
                }

            ao = self.calculator.calculate(frame).dropna()
            if len(ao) < 2:
                return {**base, "reason": "AO calculation returned insufficient values"}

            previous = float(ao.iloc[-2])
            current = float(ao.iloc[-1])
            delta = current - previous

            if current > 0.0 and delta > 0.0:
                direction = "BUY"
                reason = "AO is above zero and rising"
            elif current < 0.0 and delta < 0.0:
                direction = "SELL"
                reason = "AO is below zero and falling"
            else:
                direction = "NONE"
                reason = "AO momentum is mixed or weakening"

            recent = ao.tail(20)
            scale = float(recent.std(ddof=0))
            if not np.isfinite(scale) or scale <= 1e-12:
                scale = float(recent.abs().mean())
            if not np.isfinite(scale) or scale <= 1e-12:
                scale = 1e-12

            strength = min(45.0, abs(delta) / scale * 20.0)
            score = 50.0 + strength if direction != "NONE" else 0.0

            crossed_up = previous <= 0.0 < current
            crossed_down = previous >= 0.0 > current
            if direction != "NONE" and (crossed_up or crossed_down):
                score = min(100.0, score + 10.0)
                reason += "; zero-line cross confirmed"

            return {
                **base,
                "direction": direction,
                "score": round(min(100.0, score), 2),
                "reason": reason,
                "ao": current,
                "previous_ao": previous,
                "zero_cross": (
                    "UP" if crossed_up else "DOWN" if crossed_down else "NONE"
                ),
                "valid": True,
            }
        except (TypeError, ValueError, KeyError, IndexError) as exc:
            return {**base, "reason": f"AO analysis unavailable: {exc}"}


__all__ = ["AOCalculator", "AOEngine"]
