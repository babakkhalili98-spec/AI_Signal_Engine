"""Indicator orchestration and normalized signal aggregation."""

from dataclasses import asdict, is_dataclass

from signal_engine.pivot_engine import PivotEngine
from signal_engine.rsi_engine import RSIEngine
from signal_engine.ichimoku_engine import IchimokuEngine
from signal_engine.candlestick_engine import CandlestickEngine
from signal_engine.fibonacci_engine import FibonacciEngine
from signal_engine.harmonic_engine import HarmonicEngine
from signal_engine.classic_pattern_engine import ClassicPatternEngine
from signal_engine.pullback_engine import PullbackEngine
from signal_engine.ao_engine import AOEngine
from signal_engine.smart_money_engine import SmartMoneyEngine
from signal_engine.noise_engine import NoiseEngine


class SignalEngine:
    """Run indicator engines on one normalized candle series."""

    MIN_SIGNAL_SCORE = 72.0
    MIN_DIRECTIONAL_CONFIRMATIONS = 2
    MIN_CONFLUENCE = 60.0

    # Primary engines follow the priorities defined for this project.
    # Classic-pattern and pullback weights are reserved for their integrations.
    PRIMARY_WEIGHTS = {
        "RSI": 20.0,
        "ICHIMOKU": 20.0,
        "AO": 15.0,
        "HARMONIC": 15.0,
        "PIVOT": 10.0,
        "CLASSIC_PATTERN": 10.0,
        "PULLBACK": 10.0,
    }
    AUXILIARY_ENGINES = {
        "CANDLESTICK",
        "FIBONACCI",
        "SMART_MONEY",
    }

    def __init__(self):
        self.pivot = PivotEngine()
        self.rsi = RSIEngine()
        self.ichimoku = IchimokuEngine()
        self.candlestick = CandlestickEngine()
        self.fibonacci = FibonacciEngine()
        self.harmonic = HarmonicEngine()
        self.classic_pattern = ClassicPatternEngine()
        self.pullback = PullbackEngine()
        self.ao = AOEngine()
        self.smart_money = SmartMoneyEngine()
        self.noise = NoiseEngine()

    @staticmethod
    def _normalize_candles(data):
        if isinstance(data, dict):
            candles = data.get("candles")
            if candles is not None:
                normalized = []
                for row in candles:
                    if not isinstance(row, dict):
                        continue
                    candle = dict(row)
                    if candle.get("time") is None:
                        candle["time"] = candle.get("timestamp")
                    if candle.get("timestamp") is None:
                        candle["timestamp"] = candle.get("time")
                    normalized.append(candle)
                return normalized

            keys = ("open", "high", "low", "close", "volume")
            arrays = {key: data.get(key) for key in keys}
            if all(isinstance(value, (list, tuple)) for value in arrays.values()):
                length = min(len(value) for value in arrays.values())
                times = data.get("time") or data.get("timestamp") or [None] * length
                return [
                    {
                        "time": times[i] if i < len(times) else None,
                        "timestamp": times[i] if i < len(times) else None,
                        **{key: arrays[key][i] for key in keys},
                    }
                    for i in range(length)
                ]
            return []

        if data is None:
            return []

        normalized = []
        for row in data:
            if not isinstance(row, dict):
                continue
            candle = dict(row)
            if candle.get("time") is None:
                candle["time"] = candle.get("timestamp")
            if candle.get("timestamp") is None:
                candle["timestamp"] = candle.get("time")
            normalized.append(candle)
        return normalized

    @staticmethod
    def _normalize_result(name, result):
        if result is None:
            raw = {}
        elif is_dataclass(result):
            raw = asdict(result)
        elif isinstance(result, dict):
            raw = dict(result)
        elif hasattr(result, "__dict__"):
            raw = vars(result).copy()
        else:
            raw = {}

        direction = (
            raw.get("direction")
            or raw.get("trend")
            or raw.get("signal")
            or "NONE"
        )
        direction = str(direction).strip().upper()
        if direction in {"BULLISH", "LONG"}:
            direction = "BUY"
        elif direction in {"BEARISH", "SHORT"}:
            direction = "SELL"
        elif direction not in {"BUY", "SELL"}:
            direction = "NONE"

        score_value = raw.get("score", raw.get("final_score", 0))
        try:
            score = max(0.0, min(100.0, float(score_value or 0)))
        except (TypeError, ValueError):
            score = 0.0

        reason = raw.get("reason")
        if not reason:
            reason = raw.get("reasons", raw.get("status", "No confirmed direction"))
        if isinstance(reason, (list, tuple)):
            reason = "; ".join(str(item) for item in reason) or "No confirmed direction"

        normalized = dict(raw)
        normalized.update({
            "engine": str(name).upper(),
            "direction": direction,
            "score": round(score, 2),
            "reason": str(reason),
        })
        return normalized

    def analyze(self, symbol, timeframe, data):
        candles = self._normalize_candles(data)
        if not candles:
            return {
                "symbol": symbol,
                "timeframe": timeframe,
                "signal": "NO TRADE",
                "direction": "NONE",
                "score": 0.0,
                "confluence": 0.0,
                "noise": {"level": "UNKNOWN", "reason": "No candle data"},
                "reasons": ["No valid candle data supplied"],
                "engines": [],
            }

        engine_calls = (
            ("PIVOT", self.pivot),
            ("RSI", self.rsi),
            ("ICHIMOKU", self.ichimoku),
            ("CANDLESTICK", self.candlestick),
            ("FIBONACCI", self.fibonacci),
            ("HARMONIC", self.harmonic),
            ("CLASSIC_PATTERN", self.classic_pattern),
            ("PULLBACK", self.pullback),
            ("AO", self.ao),
            ("SMART_MONEY", self.smart_money),
        )

        results = []
        for name, engine in engine_calls:
            try:
                engine_data = (
                    {"candles": candles}
                    if name == "PIVOT"
                    else candles
                )
                raw_result = engine.analyze(
                    symbol,
                    timeframe,
                    engine_data,
                )
                results.append(self._normalize_result(name, raw_result))
            except Exception as exc:
                results.append(self._normalize_result(name, {
                    "direction": "NONE",
                    "score": 0,
                    "reason": f"Engine error: {exc}",
                    "valid": False,
                }))

        try:
            noise = self.noise.analyze(symbol, timeframe, candles)
        except Exception as exc:
            noise = {"level": "UNKNOWN", "reason": f"Noise analysis error: {exc}"}

        primary_directional = [
            result for result in results
            if (
                result["engine"] in self.PRIMARY_WEIGHTS
                and result["direction"] in {"BUY", "SELL"}
                and result["score"] > 0
                and result.get("valid", True) is not False
            )
        ]
        buy_results = [
            result for result in primary_directional
            if result["direction"] == "BUY"
        ]
        sell_results = [
            result for result in primary_directional
            if result["direction"] == "SELL"
        ]

        buy_weight = sum(self.PRIMARY_WEIGHTS[r["engine"]] for r in buy_results)
        sell_weight = sum(self.PRIMARY_WEIGHTS[r["engine"]] for r in sell_results)

        if buy_weight > sell_weight:
            direction = "BUY"
            agreeing = buy_results
            agreeing_weight = buy_weight
        elif sell_weight > buy_weight:
            direction = "SELL"
            agreeing = sell_results
            agreeing_weight = sell_weight
        else:
            direction = "NONE"
            agreeing = []
            agreeing_weight = 0.0

        total_directional_weight = buy_weight + sell_weight
        confluence = (
            round(agreeing_weight / total_directional_weight * 100.0, 2)
            if total_directional_weight > 0
            else 0.0
        )
        score = (
            round(
                sum(
                    result["score"] * self.PRIMARY_WEIGHTS[result["engine"]]
                    for result in agreeing
                ) / agreeing_weight,
                2,
            )
            if agreeing_weight > 0
            else 0.0
        )

        auxiliary_results = [
            result for result in results
            if result["engine"] in self.AUXILIARY_ENGINES
        ]
        noise_level = (
            str((noise or {}).get("level", "UNKNOWN")).upper()
            if isinstance(noise, dict)
            else "UNKNOWN"
        )

        enough_confirmation = (
            len(agreeing) >= self.MIN_DIRECTIONAL_CONFIRMATIONS
        )
        score_passes = score >= self.MIN_SIGNAL_SCORE
        confluence_passes = confluence >= self.MIN_CONFLUENCE
        noise_passes = noise_level != "HIGH"

        is_valid = (
            direction in {"BUY", "SELL"}
            and enough_confirmation
            and score_passes
            and confluence_passes
            and noise_passes
        )
        signal = direction if is_valid else "NO TRADE"

        reasons = [
            f"{result['engine']}: {result['reason']}"
            for result in agreeing
        ]
        if direction == "BUY":
            opposing = sell_results
        elif direction == "SELL":
            opposing = buy_results
        else:
            opposing = []
        reasons.extend(
            f"{result['engine']} opposes: {result['reason']}"
            for result in opposing
        )
        reasons.extend(
            f"Auxiliary {result['engine']}: {result['reason']}"
            for result in auxiliary_results
            if result["direction"] in {"BUY", "SELL"}
        )

        if not enough_confirmation:
            reasons.append(
                "Insufficient primary-engine confirmations "
                f"({len(agreeing)}/{self.MIN_DIRECTIONAL_CONFIRMATIONS})"
            )
        if not score_passes:
            reasons.append(f"Weighted primary score below {self.MIN_SIGNAL_SCORE:g}")
        if not confluence_passes:
            reasons.append(f"Primary confluence below {self.MIN_CONFLUENCE:g}%")
        if not noise_passes:
            reasons.append("High market noise: signal rejected")

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": signal,
            "direction": direction if is_valid else "NONE",
            "score": score,
            "confidence": round(score * confluence / 100.0, 2),
            "confluence": confluence,
            "primary_confirmations": len(agreeing),
            "primary_weight": agreeing_weight,
            "auxiliary_engines": auxiliary_results,
            "noise": noise,
            "reasons": reasons,
            "engines": results,
            "valid": is_valid,
        }
