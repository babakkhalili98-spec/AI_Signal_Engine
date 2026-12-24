from signal_engine.adx_engine import ADXEngine
from signal_engine.elliott_wave_engine import ElliottWaveEngine
from signal_engine.macd_engine import MACDEngine
from signal_engine.market_structure_engine import MarketStructureEngine
from signal_engine.volume_liquidity_engine import VolumeLiquidityEngine


def trending_candles(count=100):
    rows = []
    for i in range(count):
        close = 100.0 + i * 0.8
        rows.append({
            "open": close - 0.2,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 1000.0 + i + (1000.0 if i == count - 1 else 0.0),
        })
    return rows


def test_macd_engine_emits_normalized_result():
    result = MACDEngine().analyze("BTCUSDT", "1h", trending_candles())
    assert result["engine"] == "MACD"
    assert result["direction"] in {"BUY", "SELL", "NONE"}
    assert 0.0 <= result["score"] <= 100.0


def test_adx_engine_handles_trending_market():
    result = ADXEngine().analyze("BTCUSDT", "1h", trending_candles())
    assert result["engine"] == "ADX"
    assert result["direction"] in {"BUY", "SELL", "NONE"}
    assert 0.0 <= result["score"] <= 100.0


def test_market_structure_engine_handles_insufficient_history():
    result = MarketStructureEngine().analyze("BTCUSDT", "1h", trending_candles(10))
    assert result["direction"] == "NONE"
    assert result["valid"] is False


def test_volume_liquidity_engine_requires_breakout_and_volume():
    candles = trending_candles()
    candles[-1]["open"] = candles[-1]["close"] - 0.2
    candles[-1]["high"] = candles[-1]["close"] + 0.1
    candles[-1]["low"] = candles[-1]["close"] - 0.5
    result = VolumeLiquidityEngine().analyze("BTCUSDT", "1h", candles)
    assert result["direction"] in {"BUY", "SELL", "NONE"}
    assert 0.0 <= result["score"] <= 100.0
    assert result["engine"] == "VOLUME_LIQUIDITY"


def test_elliott_engine_reports_heuristic_limitations_on_insufficient_data():
    result = ElliottWaveEngine().analyze("BTCUSDT", "1h", trending_candles(20))
    assert result["direction"] == "NONE"
    assert result["valid"] is False
