"""Indicator orchestration and normalized signal aggregation."""

from dataclasses import asdict, is_dataclass

from signal_engine.pivot_engine import PivotEngine
from signal_engine.rsi_engine import RSIEngine
from signal_engine.ichimoku_engine import IchimokuEngine
from signal_engine.candlestick_engine import CandlestickEngine
from signal_engine.fibonacci_engine import FibonacciEngine
from signal_engine.harmonic_engine import HarmonicEngine
from signal_engine.ao_engine import AOEngine
from signal_engine.smart_money_engine import SmartMoneyEngine
from signal_engine.noise_engine import NoiseEngine


class SignalEngine:
    """Run indicator engines on one normalized candle series."""

    MIN_SIGNAL_SCORE = 72.0
    MIN_DIRECTIONAL_CONFIRMATIONS = 2

    def __init__(self):
        self.pivot = PivotEngine()
        self.rsi = RSIEngine()
        self.ichimoku = IchimokuEngine()
        self.candlestick = CandlestickEngine()
        self.fibonacci = FibonacciEngine()
        self.harmonic = HarmonicEngine()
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
            "engine": raw.get("engine", name),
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

        directional = [
            result for result in results
            if (
                result["direction"] in {"BUY", "SELL"}
                and result["score"] > 0
                and result.get("valid", True) is not False
            )
        ]
        buy_results = [r for r in directional if r["direction"] == "BUY"]
        sell_results = [r for r in directional if r["direction"] == "SELL"]

        if len(buy_results) > len(sell_results):
            direction = "BUY"
            agreeing = buy_results
        elif len(sell_results) > len(buy_results):
            direction = "SELL"
            agreeing = sell_results
        else:
            direction = "NONE"
            agreeing = []

        confluence = (
            round(len(agreeing) / len(directional) * 100, 2)
            if directional else 0.0
        )
        score = (
            round(sum(r["score"] for r in agreeing) / len(agreeing), 2)
            if agreeing else 0.0
        )

        noise_level = str((noise or {}).get("level", "UNKNOWN")).upper() if isinstance(noise, dict) else "UNKNOWN"
        enough_confirmation = len(agreeing) >= self.MIN_DIRECTIONAL_CONFIRMATIONS
        score_passes = score >= self.MIN_SIGNAL_SCORE
        noise_passes = noise_level != "HIGH"

        is_valid = (
            direction in {"BUY", "SELL"}
            and enough_confirmation
            and score_passes
            and noise_passes
        )
        signal = direction if is_valid else "NO TRADE"

        reasons = [
            f"{r['engine']}: {r['reason']}"
            for r in agreeing
        ]
        if not enough_confirmation:
            reasons.append("Insufficient independent indicator confirmations")
        if not score_passes:
            reasons.append(f"Consensus score below {self.MIN_SIGNAL_SCORE:g}")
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
            "noise": noise,
            "reasons": reasons,
            "engines": results,
            "valid": is_valid,
        }
