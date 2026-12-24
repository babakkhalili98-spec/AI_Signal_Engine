import math

from signal_engine.ao_engine import AOEngine
from signal_engine.ichimoku_engine import IchimokuEngine
from signal_engine.signal_engine import SignalEngine
from core.scanner import Scanner


def sample_candles(count=120):
    candles = []
    for index in range(count):
        close = 100.0 + index * 0.08 + (index * index) * 0.001
        candles.append({
            "time": index,
            "open": close - 0.15,
            "high": close + 0.6,
            "low": close - 0.6,
            "close": close,
            "volume": 1000.0 + index,
        })
    return candles


def test_ao_engine_returns_standard_result():
    result = AOEngine().analyze("BTCUSDT", "1h", sample_candles())

    assert result["symbol"] == "BTCUSDT"
    assert result["timeframe"] == "1h"
    assert result["direction"] in {"BUY", "SELL", "NONE"}
    assert 0 <= result["score"] <= 100
    assert isinstance(result["reason"], str)


def test_ao_engine_handles_insufficient_history():
    result = AOEngine().analyze("BTCUSDT", "1h", sample_candles(20))

    assert result["valid"] is False
    assert result["direction"] == "NONE"
    assert result["score"] == 0


def test_signal_engine_accepts_market_data_payload():
    candles = sample_candles()
    payload = {
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "candles": candles,
        "open": [item["open"] for item in candles],
        "high": [item["high"] for item in candles],
        "low": [item["low"] for item in candles],
        "close": [item["close"] for item in candles],
        "volume": [item["volume"] for item in candles],
        "time": [item["time"] for item in candles],
    }

    result = SignalEngine().analyze("BTCUSDT", "1h", payload)

    assert result["symbol"] == "BTCUSDT"
    assert result["timeframe"] == "1h"
    assert result["signal"] in {"BUY", "SELL", "NO TRADE"}
    assert 0 <= result["score"] <= 100
    assert isinstance(result["engines"], list)
    assert len(result["engines"]) == 15
    engine_errors = [
        item["reason"]
        for item in result["engines"]
        if str(item.get("reason", "")).startswith("Engine error:")
    ]
    assert not engine_errors, "; ".join(engine_errors)


def test_signal_engine_rejects_missing_candles():
    result = SignalEngine().analyze("BTCUSDT", "1h", {})

    assert result["signal"] == "NO TRADE"
    assert result["direction"] == "NONE"
    assert result["score"] == 0
    assert result["engines"] == []


def test_ichimoku_engine_calculates_lines_and_direction():
    result = IchimokuEngine().analyze(
        "BTCUSDT",
        "1h",
        sample_candles(),
    )

    assert result.trend in {"BUY", "SELL", "NEUTRAL"}
    assert 0 <= result.score <= 100
    assert result.tenkan > 0
    assert result.kijun > 0
    assert result.senkou_a > 0
    assert result.senkou_b > 0
    assert isinstance(result.reasons, list)


def test_scanner_uses_dna_minimum_score_from_score_engine():
    scanner = Scanner.__new__(Scanner)

    assert scanner._minimum_score({
        "score_result": {"dna_minimum_score": 70}
    }) == 70


def test_signal_engine_adapts_timestamp_only_candles_for_pivot():
    candles = sample_candles()
    for index, candle in enumerate(candles):
        candle.pop("time", None)
        candle["timestamp"] = index

    result = SignalEngine().analyze(
        "BTCUSDT",
        "1h",
        {"candles": candles},
    )

    pivot_result = next(
        item for item in result["engines"]
        if str(item["engine"]).upper() == "PIVOT"
    )

    assert "Engine error" not in pivot_result["reason"]
    assert pivot_result["direction"] in {"BUY", "SELL", "NONE"}
    assert 0.0 <= pivot_result["score"] <= 100.0
    assert pivot_result["model_votes"]["total"] == 5


def test_signal_engine_ignores_invalid_directional_engine_results():
    class FakeIndicator:
        def __init__(self, direction, score, valid):
            self.direction = direction
            self.score = score
            self.valid = valid

        def analyze(self, symbol, timeframe, data):
            return {
                "direction": self.direction,
                "score": self.score,
                "valid": self.valid,
                "reason": "test",
            }

    class QuietNoise:
        def analyze(self, symbol, timeframe, candles):
            return {"level": "LOW", "reason": "quiet"}

    engine = SignalEngine()
    engine.pivot = FakeIndicator("BUY", 80.0, True)
    engine.rsi = FakeIndicator("BUY", 100.0, False)
    engine.ichimoku = FakeIndicator("NONE", 0.0, False)
    engine.candlestick = FakeIndicator("NONE", 0.0, False)
    engine.fibonacci = FakeIndicator("NONE", 0.0, False)
    engine.harmonic = FakeIndicator("NONE", 0.0, False)
    engine.ao = FakeIndicator("NONE", 0.0, False)
    engine.smart_money = FakeIndicator("NONE", 0.0, False)
    engine.noise = QuietNoise()

    result = engine.analyze("BTCUSDT", "1h", sample_candles())

    assert result["signal"] == "NO TRADE"
    assert result["direction"] == "NONE"
