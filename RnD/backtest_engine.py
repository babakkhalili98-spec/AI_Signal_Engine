"""Historical signal outcome analysis for the R&D engine.

This module evaluates already-generated historical signals against subsequent
candles. It does not generate signals, place orders, or modify operational DNA.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from .experiment_result import SignalOutcome
from .historical_signal_simulator import HistoricalSignal
from .metrics import RnDMetrics

logger = logging.getLogger(__name__)


@dataclass
class BacktestConfig:
    """Controls the forward observation window for each historical signal."""

    horizons: List[int] = field(default_factory=lambda: [1, 3, 5, 10, 20])
    success_threshold: float = 1.0
    failure_threshold: float = 1.0
    neutral_zone: float = 0.5
    max_lookahead: int = 50

    def __post_init__(self) -> None:
        self.horizons = sorted({int(value) for value in self.horizons if int(value) > 0})
        if not self.horizons:
            raise ValueError("BacktestConfig.horizons must contain a positive integer")
        if self.success_threshold <= 0 or self.failure_threshold <= 0:
            raise ValueError("Success and failure thresholds must be positive")
        if self.neutral_zone < 0:
            raise ValueError("neutral_zone cannot be negative")
        if self.max_lookahead < 1:
            raise ValueError("max_lookahead must be at least 1")


@dataclass
class BacktestResult:
    """Serializable result for one symbol/timeframe backtest."""

    symbol: str
    market: str
    asset_class: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    total_signals: int
    metrics: RnDMetrics
    signal_outcomes: List[SignalOutcome]
    config: BacktestConfig
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "market": self.market,
            "asset_class": self.asset_class,
            "timeframe": self.timeframe,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "total_signals": self.total_signals,
            "metrics": self.metrics.to_dict(),
            "signal_outcomes": [
                {
                    "timestamp": item.timestamp.isoformat(),
                    "direction": item.direction,
                    "entry_price": item.entry_price,
                    "outcome_after_1candle": item.outcome_after_1candle,
                    "outcome_after_3candles": item.outcome_after_3candles,
                    "outcome_after_5candles": item.outcome_after_5candles,
                    "outcome_after_10candles": item.outcome_after_10candles,
                    "outcome_after_20candles": item.outcome_after_20candles,
                    "max_favorable_excursion": item.max_favorable_excursion,
                    "max_adverse_excursion": item.max_adverse_excursion,
                    "candles_to_max_favorable": item.candles_to_max_favorable,
                    "candles_to_max_adverse": item.candles_to_max_adverse,
                    "final_outcome": item.final_outcome,
                    "indicators_used": item.indicators_used,
                    "patterns_detected": item.patterns_detected,
                    "market_context": item.market_context,
                }
                for item in self.signal_outcomes
            ],
            "config": {
                "horizons": list(self.config.horizons),
                "success_threshold": self.config.success_threshold,
                "failure_threshold": self.config.failure_threshold,
                "neutral_zone": self.config.neutral_zone,
                "max_lookahead": self.config.max_lookahead,
            },
            "summary": dict(self.summary),
        }


class BacktestEngine:
    """Measure forward price outcomes for historical BUY/SELL signals."""

    def __init__(self, config: Optional[BacktestConfig] = None) -> None:
        self.config = config or BacktestConfig()
        self.results: List[BacktestResult] = []

    @staticmethod
    def _timestamp(value: Any) -> datetime:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, (int, float)):
            # Exchange candle timestamps are commonly milliseconds.
            seconds = float(value) / 1000.0 if abs(float(value)) > 1e11 else float(value)
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        elif isinstance(value, str):
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        else:
            raise ValueError(f"Unsupported candle timestamp: {value!r}")
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @classmethod
    def _normalize_timestamp(cls, value: Any) -> str:
        return cls._timestamp(value).isoformat()

    @staticmethod
    def _direction(direction: Any) -> str:
        value = str(direction or "").strip().lower()
        if value in {"buy", "long", "bull", "bullish"}:
            return "buy"
        if value in {"sell", "short", "bear", "bearish"}:
            return "sell"
        raise ValueError(f"Unsupported signal direction: {direction!r}")

    @staticmethod
    def _price(candle: Dict[str, Any], field_name: str, fallback: float) -> float:
        value = candle.get(field_name, fallback)
        try:
            result = float(value)
        except (TypeError, ValueError):
            return fallback
        return result if result > 0 else fallback

    def analyze(
        self,
        signals: List[HistoricalSignal],
        candles: List[Dict[str, Any]],
        symbol: str,
        market: str,
        asset_class: str,
        timeframe: str,
    ) -> BacktestResult:
        """Analyze each signal using only candles strictly after its signal candle."""
        if not signals or not candles:
            logger.warning("Backtest skipped: signals or candle data are empty")
            return self._empty_result(symbol, market, asset_class, timeframe)

        normalized_candles = []
        for candle in candles:
            if not isinstance(candle, dict) or candle.get("timestamp") is None:
                continue
            row = dict(candle)
            row["_dt"] = self._timestamp(row["timestamp"])
            normalized_candles.append(row)
        normalized_candles.sort(key=lambda row: row["_dt"])

        if not normalized_candles:
            return self._empty_result(symbol, market, asset_class, timeframe)

        # Duplicate timestamps make candle indexing ambiguous; fail explicitly.
        timestamps = [row["_dt"] for row in normalized_candles]
        if len(timestamps) != len(set(timestamps)):
            raise ValueError("Candle data contains duplicate timestamps")

        timestamp_to_index = {row["_dt"]: i for i, row in enumerate(normalized_candles)}
        metrics = RnDMetrics()
        outcomes: List[SignalOutcome] = []
        max_horizon = max(self.config.horizons)

        for signal in sorted(signals, key=lambda item: self._timestamp(item.timestamp)):
            signal_dt = self._timestamp(signal.timestamp)
            signal_index = timestamp_to_index.get(signal_dt)
            if signal_index is None:
                logger.warning("Signal timestamp %s is absent from candle data", signal_dt.isoformat())
                continue

            try:
                direction = self._direction(signal.direction)
                entry = float(signal.entry_price)
            except (TypeError, ValueError) as exc:
                logger.warning("Skipping malformed signal at %s: %s", signal_dt, exc)
                continue
            if entry <= 0:
                logger.warning("Skipping signal with non-positive entry at %s", signal_dt)
                continue

            horizon_returns: Dict[int, Optional[float]] = {}
            for horizon in self.config.horizons:
                target_index = signal_index + horizon
                if target_index >= len(normalized_candles):
                    horizon_returns[horizon] = None
                    continue
                close = self._price(normalized_candles[target_index], "close", entry)
                move = (close - entry) / entry * 100.0
                horizon_returns[horizon] = move if direction == "buy" else -move

            future_end = min(signal_index + self.config.max_lookahead, len(normalized_candles) - 1)
            max_favorable = 0.0
            max_adverse = 0.0
            bars_to_favorable: Optional[int] = None
            bars_to_adverse: Optional[int] = None
            first_threshold: Optional[str] = None

            for index in range(signal_index + 1, future_end + 1):
                candle = normalized_candles[index]
                high = self._price(candle, "high", self._price(candle, "close", entry))
                low = self._price(candle, "low", self._price(candle, "close", entry))
                if direction == "buy":
                    favorable = (high - entry) / entry * 100.0
                    adverse = (low - entry) / entry * 100.0
                else:
                    favorable = (entry - low) / entry * 100.0
                    adverse = (entry - high) / entry * 100.0

                if favorable > max_favorable:
                    max_favorable, bars_to_favorable = favorable, index - signal_index
                if adverse < max_adverse:
                    max_adverse, bars_to_adverse = adverse, index - signal_index

                hit_favorable = favorable >= self.config.success_threshold
                hit_adverse = adverse <= -self.config.failure_threshold
                if first_threshold is None and (hit_favorable or hit_adverse):
                    # OHLC cannot reveal intrabar ordering. If both thresholds
                    # occur in one candle, classify conservatively as failure.
                    if hit_favorable and hit_adverse:
                        first_threshold = "failure"
                    else:
                        first_threshold = "success" if hit_favorable else "failure"

            final_move = horizon_returns.get(max_horizon)
            final_outcome = self._determine_outcome(
                max_favorable, max_adverse, final_move, first_threshold
            )

            outcome = SignalOutcome(
                timestamp=signal.timestamp,
                direction=signal.direction,
                entry_price=entry,
                outcome_after_1candle=horizon_returns.get(1),
                outcome_after_3candles=horizon_returns.get(3),
                outcome_after_5candles=horizon_returns.get(5),
                outcome_after_10candles=horizon_returns.get(10),
                outcome_after_20candles=horizon_returns.get(20),
                max_favorable_excursion=max_favorable,
                max_adverse_excursion=max_adverse,
                candles_to_max_favorable=bars_to_favorable,
                candles_to_max_adverse=bars_to_adverse,
                final_outcome=final_outcome,
                indicators_used=list(signal.indicators or []),
                patterns_detected=list(signal.patterns or []),
                market_context=dict(signal.market_context or {}),
            )
            outcomes.append(outcome)

            condition = (signal.market_context or {}).get("condition", "unknown")
            metrics.add_signal_result(
                direction=direction,
                final_outcome=final_outcome,
                favorable_excursion=max_favorable,
                adverse_excursion=max_adverse,
                candles_to_favorable=bars_to_favorable,
                candles_to_adverse=bars_to_adverse,
                timeframe=timeframe,
                market=market,
                asset=symbol,
                indicators=list(signal.indicators or []),
                patterns=list(signal.patterns or []),
                market_condition=condition,
            )

        signal_dates = [self._timestamp(item.timestamp) for item in signals]
        summary = {
            "success_rate": metrics.success_rate,
            "failure_rate": metrics.failure_rate,
            "neutral_rate": (
                metrics.neutral_outcomes / metrics.total_signals
                if metrics.total_signals else 0.0
            ),
            "avg_favorable_excursion": metrics.average_favorable_excursion,
            "avg_adverse_excursion": metrics.average_adverse_excursion,
            "total_signals_received": len(signals),
            "total_signals_analyzed": len(outcomes),
            "signals_missing_candles": len(signals) - len(outcomes),
            "observation_window_candles": self.config.max_lookahead,
        }
        result = BacktestResult(
            symbol=symbol,
            market=market,
            asset_class=asset_class,
            timeframe=timeframe,
            start_date=min(signal_dates),
            end_date=max(signal_dates),
            total_signals=len(outcomes),
            metrics=metrics,
            signal_outcomes=outcomes,
            config=self.config,
            summary=summary,
        )
        self.results.append(result)
        return result

    def _determine_outcome(
        self,
        max_favorable: float,
        max_adverse: float,
        final_move: Optional[float],
        first_threshold: Optional[str] = None,
    ) -> str:
        """Classify outcome by first threshold hit; unresolved ties are conservative."""
        if first_threshold in {"success", "failure"}:
            return first_threshold
        if final_move is None:
            return "neutral"
        if abs(final_move) < self.config.neutral_zone:
            return "neutral"
        return "success" if final_move > 0 else "failure"

    def _empty_result(
        self, symbol: str, market: str, asset_class: str, timeframe: str
    ) -> BacktestResult:
        now = datetime.now(timezone.utc)
        return BacktestResult(
            symbol=symbol,
            market=market,
            asset_class=asset_class,
            timeframe=timeframe,
            start_date=now,
            end_date=now,
            total_signals=0,
            metrics=RnDMetrics(),
            signal_outcomes=[],
            config=self.config,
            summary={
                "success_rate": 0.0,
                "failure_rate": 0.0,
                "neutral_rate": 0.0,
                "total_signals_received": 0,
                "total_signals_analyzed": 0,
            },
        )

    def get_all_results(self) -> List[BacktestResult]:
        return list(self.results)

    def get_aggregate_metrics(self) -> Dict[str, Any]:
        total = sum(result.total_signals for result in self.results)
        successes = sum(result.metrics.successful_signals for result in self.results)
        failures = sum(result.metrics.failed_signals for result in self.results)
        neutrals = sum(result.metrics.neutral_outcomes for result in self.results)
        return {
            "total_backtests": len(self.results),
            "total_signals": total,
            "successful_signals": successes,
            "failed_signals": failures,
            "neutral_signals": neutrals,
            "overall_success_rate": successes / total if total else 0.0,
            "overall_failure_rate": failures / total if total else 0.0,
            "overall_neutral_rate": neutrals / total if total else 0.0,
            "markets_analyzed": sorted({r.market for r in self.results}),
            "symbols_analyzed": sorted({r.symbol for r in self.results}),
            "timeframes_analyzed": sorted({r.timeframe for r in self.results}),
        }
