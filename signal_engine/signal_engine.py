"""Run all analysis engines and calculate the provisional 100-point score."""
from dataclasses import asdict, is_dataclass
import math

from config.settings import MIN_SIGNAL_SCORE as CONFIG_MIN_SIGNAL_SCORE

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
from signal_engine.market_structure_engine import MarketStructureEngine
from signal_engine.macd_engine import MACDEngine
from signal_engine.adx_engine import ADXEngine
from signal_engine.elliott_wave_engine import ElliottWaveEngine
from signal_engine.volume_liquidity_engine import VolumeLiquidityEngine


class SignalEngine:
    """Analysis only. Scores are provisional until historical/out-of-sample tests."""

    MIN_SIGNAL_SCORE = float(CONFIG_MIN_SIGNAL_SCORE)
    MIN_DIRECTIONAL_CONFIRMATIONS = 2
    MIN_CONFLUENCE = 60.0

    # Provisional point allocation. The values deliberately sum to 100.
    COMPONENT_WEIGHTS = {
        "MARKET_STRUCTURE": 15.0,
        "PIVOT": 10.0,
        "ICHIMOKU": 8.0,
        "RSI": 8.0,                 # Regular/hidden divergence stay inside RSI.
        "HARMONIC": 10.0,
        "CLASSIC_PATTERN": 7.0,
        "FIBONACCI": 5.0,
        "ELLIOTT_WAVE": 3.0,
        "AO": 3.0,
        "MACD": 3.0,
        "VOLUME_LIQUIDITY": 10.0,   # Shared cap for volume and smart-money evidence.
        "ADX": 4.0,
        "PULLBACK": 11.0,
        "CANDLESTICK": 3.0,
    }

    def __init__(self):
        self.market_structure = MarketStructureEngine()
        self.pivot = PivotEngine()
        self.ichimoku = IchimokuEngine()
        self.rsi = RSIEngine()
        self.harmonic = HarmonicEngine()
        self.classic_pattern = ClassicPatternEngine()
        self.fibonacci = FibonacciEngine()
        self.elliott_wave = ElliottWaveEngine()
        self.ao = AOEngine()
        self.macd = MACDEngine()
        self.volume_liquidity = VolumeLiquidityEngine()
        self.smart_money = SmartMoneyEngine()
        self.adx = ADXEngine()
        self.pullback = PullbackEngine()
        self.candlestick = CandlestickEngine()
        self.noise = NoiseEngine()

    @staticmethod
    def _normalize_candles(data):
        if isinstance(data, dict):
            candles = data.get("candles")
            if candles is not None:
                rows = candles
            else:
                keys = ("open", "high", "low", "close", "volume")
                arrays = {key: data.get(key) for key in keys}
                if not all(isinstance(v, (list, tuple)) for v in arrays.values()):
                    return []
                length = min(len(v) for v in arrays.values())
                times = data.get("time") or data.get("timestamp") or [None] * length
                rows = [
                    {"time": times[i] if i < len(times) else None,
                     "timestamp": times[i] if i < len(times) else None,
                     **{key: arrays[key][i] for key in keys}}
                    for i in range(length)
                ]
        else:
            rows = data
        if rows is None:
            return []
        normalized = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            candle = dict(row)
            candle.setdefault("time", candle.get("timestamp"))
            candle.setdefault("timestamp", candle.get("time"))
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
        direction = str(raw.get("direction") or raw.get("trend") or raw.get("signal") or "NONE").strip().upper()
        if direction in {"BULLISH", "LONG"}:
            direction = "BUY"
        elif direction in {"BEARISH", "SHORT"}:
            direction = "SELL"
        elif direction not in {"BUY", "SELL"}:
            direction = "NONE"
        try:
            score = float(raw.get("score", raw.get("final_score", 0)) or 0)
            if not math.isfinite(score):
                score = 0.0
        except (TypeError, ValueError, OverflowError):
            score = 0.0
        reason = raw.get("reason") or raw.get("reasons") or raw.get("status") or "No confirmed direction"
        if isinstance(reason, (list, tuple)):
            reason = "; ".join(str(item) for item in reason)
        raw.update({"engine": name, "direction": direction,
                    "score": max(0.0, min(100.0, score)), "reason": str(reason)})
        return raw

    def analyze(self, symbol, timeframe, data):
        candles = self._normalize_candles(data)
        if not candles:
            return {"symbol": symbol, "timeframe": timeframe, "signal": "NO TRADE",
                    "direction": "NONE", "score": 0.0, "confluence": 0.0,
                    "score_breakdown": {}, "engines": [], "valid": False,
                    "reasons": ["No valid candle data supplied"],
                    "noise": {"level": "UNKNOWN", "reason": "No candle data"}}

        calls = (
            ("MARKET_STRUCTURE", self.market_structure, candles),
            ("PIVOT", self.pivot, {"candles": candles}),
            ("ICHIMOKU", self.ichimoku, candles),
            ("RSI", self.rsi, candles),
            ("HARMONIC", self.harmonic, candles),
            ("CLASSIC_PATTERN", self.classic_pattern, candles),
            ("FIBONACCI", self.fibonacci, candles),
            ("ELLIOTT_WAVE", self.elliott_wave, candles),
            ("AO", self.ao, candles),
            ("MACD", self.macd, candles),
            ("VOLUME_LIQUIDITY", self.volume_liquidity, candles),
            ("SMART_MONEY", self.smart_money, candles),
            ("ADX", self.adx, candles),
            ("PULLBACK", self.pullback, candles),
            ("CANDLESTICK", self.candlestick, candles),
        )
        results = []
        for name, engine, engine_data in calls:
            try:
                raw = engine.analyze(symbol, timeframe, engine_data)
                results.append(self._normalize_result(name, raw))
            except Exception as exc:
                results.append(self._normalize_result(name, {
                    "direction": "NONE", "score": 0, "valid": False,
                    "reason": f"Engine error: {exc}"}))

        try:
            noise = self.noise.analyze(symbol, timeframe, candles)
        except Exception as exc:
            noise = {"level": "UNKNOWN", "reason": f"Noise analysis error: {exc}"}
        noise_level = str(noise.get("level", "UNKNOWN")).upper() if isinstance(noise, dict) else "UNKNOWN"

        # Merge smart-money and relative-volume into one capped category.
        by_name = {item["engine"]: item for item in results}
        volume_options = [by_name.get("VOLUME_LIQUIDITY", {}), by_name.get("SMART_MONEY", {})]
        volume_options = [x for x in volume_options if x.get("direction") in {"BUY", "SELL"} and x.get("valid", True) is not False]
        if volume_options:
            volume_pick = max(volume_options, key=lambda x: x["score"])
            by_name["VOLUME_LIQUIDITY"] = dict(volume_pick, engine="VOLUME_LIQUIDITY")
        else:
            by_name["VOLUME_LIQUIDITY"] = {"engine":"VOLUME_LIQUIDITY","direction":"NONE","score":0.0,"valid":False,"reason":"No volume/liquidity confirmation"}

        active = []
        for name, weight in self.COMPONENT_WEIGHTS.items():
            item = by_name.get(name, {})
            if item.get("direction") in {"BUY", "SELL"} and item.get("valid", True) is not False and item.get("score", 0) > 0:
                active.append((name, item, weight))

        buy_weight = sum(weight * item["score"] / 100.0 for _, item, weight in active if item["direction"] == "BUY")
        sell_weight = sum(weight * item["score"] / 100.0 for _, item, weight in active if item["direction"] == "SELL")
        if buy_weight > sell_weight:
            direction = "BUY"
            agreeing = [(n, x, w) for n, x, w in active if x["direction"] == "BUY"]
        elif sell_weight > buy_weight:
            direction = "SELL"
            agreeing = [(n, x, w) for n, x, w in active if x["direction"] == "SELL"]
        else:
            direction, agreeing = "NONE", []

        total_directional = buy_weight + sell_weight
        winning_weight = buy_weight if direction == "BUY" else sell_weight if direction == "SELL" else 0.0
        confluence = round(winning_weight / total_directional * 100.0, 2) if total_directional else 0.0

        breakdown = {name: 0.0 for name in self.COMPONENT_WEIGHTS}
        for name, item, weight in agreeing:
            breakdown[name] = round(weight * item["score"] / 100.0, 2)
        # One shared cap: do not double count smart money plus volume.
        score = round(min(100.0, sum(breakdown.values())), 2)
        enough_confirmation = len(agreeing) >= self.MIN_DIRECTIONAL_CONFIRMATIONS
        valid = (direction in {"BUY", "SELL"} and enough_confirmation
                 and score >= self.MIN_SIGNAL_SCORE and confluence >= self.MIN_CONFLUENCE
                 and noise_level in {"LOW", "MEDIUM"})
        reasons = [f"{name}: {item['reason']}" for name, item, _ in agreeing]
        for name, item, _ in active:
            if item["direction"] != direction:
                reasons.append(f"{name} opposes: {item['reason']}")
        if not enough_confirmation:
            reasons.append(f"Insufficient confirmations ({len(agreeing)}/{self.MIN_DIRECTIONAL_CONFIRMATIONS})")
        if score < self.MIN_SIGNAL_SCORE:
            reasons.append(f"Provisional score below {self.MIN_SIGNAL_SCORE:g}")
        if confluence < self.MIN_CONFLUENCE:
            reasons.append(f"Directional confluence below {self.MIN_CONFLUENCE:g}%")
        if noise_level == "HIGH":
            reasons.append("High market noise: signal rejected")
        elif noise_level not in {"LOW", "MEDIUM"}:
            reasons.append("Noise status unavailable: signal rejected")

        return {
            "symbol": symbol, "timeframe": timeframe,
            "signal": direction if valid else "NO TRADE",
            "direction": direction if valid else "NONE",
            "score": score, "final_score": score,
            "score_breakdown": breakdown,
            "confidence": round(score * confluence / 100.0, 2),
            "confluence": confluence,
            "primary_confirmations": len(agreeing),
            "primary_weight": winning_weight,
            "noise": noise, "reasons": reasons, "engines": results,
            "valid": valid,
            "scoring_model": "PROVISIONAL_100_POINT_TABLE",
        }
