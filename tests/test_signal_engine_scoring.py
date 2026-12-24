from signal_engine.signal_engine import SignalEngine


def sample_candles(count=160):
    rows = []
    for index in range(count):
        close = 100.0 + index * 0.05 + (index % 7) * 0.01
        rows.append({"timestamp": index, "open": close - 0.1, "high": close + 0.5,
                     "low": close - 0.5, "close": close, "volume": 1000.0 + index})
    return rows


class FakeIndicator:
    def __init__(self, direction="NONE", score=0.0, valid=True, reason="test"):
        self.direction, self.score, self.valid, self.reason = direction, score, valid, reason

    def analyze(self, symbol, timeframe, data):
        return {"direction": self.direction, "score": self.score,
                "valid": self.valid, "reason": self.reason}


class FakeNoise:
    def __init__(self, level="LOW"):
        self.level = level

    def analyze(self, symbol, timeframe, data):
        return {"level": self.level, "reason": "test noise"}


ENGINE_ATTRS = (
    "market_structure", "pivot", "ichimoku", "rsi", "harmonic",
    "classic_pattern", "fibonacci", "elliott_wave", "ao", "macd",
    "volume_liquidity", "smart_money", "adx", "pullback", "candlestick",
)


def make_engine(**directions):
    engine = SignalEngine()
    for name in ENGINE_ATTRS:
        settings = directions.get(name, {})
        setattr(engine, name, FakeIndicator(
            direction=settings.get("direction", "NONE"),
            score=settings.get("score", 0.0),
            valid=settings.get("valid", True),
            reason=name,
        ))
    engine.noise = FakeNoise()
    return engine


def test_provisional_table_weights_sum_to_one_hundred_and_are_capped():
    assert sum(SignalEngine.COMPONENT_WEIGHTS.values()) == 100.0
    engine = make_engine(**{
        name: {"direction": "BUY", "score": 100.0}
        for name in ENGINE_ATTRS
    })
    result = engine.analyze("BTCUSDT", "1h", [
        {"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}
    ])
    assert result["score"] == 100.0
    assert result["score_breakdown"]["RSI"] == 8.0
    assert result["score_breakdown"]["CANDLESTICK"] == 3.0
    assert result["signal"] == "BUY"
    assert result["scoring_model"] == "PROVISIONAL_100_POINT_TABLE"


def test_regular_and_hidden_divergence_are_nested_inside_single_rsi_engine():
    engine = SignalEngine()
    assert hasattr(engine.rsi, "regular_divergence")
    assert hasattr(engine.rsi, "hidden_divergence")
    assert "RSI" in engine.COMPONENT_WEIGHTS
    assert "DIVERGENCE" not in engine.COMPONENT_WEIGHTS


def test_auxiliary_evidence_cannot_reach_threshold_by_itself():
    engine = make_engine(
        candlestick={"direction": "BUY", "score": 100.0},
        fibonacci={"direction": "BUY", "score": 100.0},
        smart_money={"direction": "BUY", "score": 100.0},
    )
    result = engine.analyze("BTCUSDT", "1h", [
        {"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}
    ])
    assert result["signal"] == "NO TRADE"
    assert result["score"] == 18.0


def test_high_noise_rejects_otherwise_valid_consensus():
    engine = make_engine(**{
        name: {"direction": "BUY", "score": 100.0}
        for name in ENGINE_ATTRS
    })
    engine.noise = FakeNoise("HIGH")
    result = engine.analyze("BTCUSDT", "1h", [
        {"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}
    ])
    assert result["signal"] == "NO TRADE"
    assert result["valid"] is False


def test_engine_feature_flags_disable_category_without_fabricating_points(monkeypatch):
    import config.settings as settings

    monkeypatch.setattr(settings, "USE_MACD", False)
    engine = make_engine(macd={"direction": "BUY", "score": 100.0})
    result = engine.analyze("BTCUSDT", "1h", [
        {"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}
    ])
    macd = next(item for item in result["engines"] if item["engine"] == "MACD")
    assert macd["direction"] == "NONE"
    assert "Disabled" in macd["reason"]
    assert result["score_breakdown"]["MACD"] == 0.0
