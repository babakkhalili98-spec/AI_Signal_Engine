from signal_engine.signal_engine import SignalEngine


class FakeIndicator:
    def __init__(self, direction="NONE", score=0.0, valid=True, reason="test"):
        self.direction = direction
        self.score = score
        self.valid = valid
        self.reason = reason

    def analyze(self, symbol, timeframe, data):
        return {
            "direction": self.direction,
            "score": self.score,
            "valid": self.valid,
            "reason": self.reason,
        }


class FakeNoise:
    def __init__(self, level="LOW"):
        self.level = level

    def analyze(self, symbol, timeframe, data):
        return {"level": self.level, "reason": "test noise"}


def make_engine(**directions):
    engine = SignalEngine()
    for name in (
        "pivot",
        "rsi",
        "ichimoku",
        "ao",
        "harmonic",
        "classic_pattern",
        "pullback",
        "candlestick",
        "fibonacci",
        "smart_money",
    ):
        settings = directions.get(name, {})
        setattr(
            engine,
            name,
            FakeIndicator(
                direction=settings.get("direction", "NONE"),
                score=settings.get("score", 0.0),
                valid=settings.get("valid", True),
                reason=name,
            ),
        )
    engine.noise = FakeNoise()
    return engine


def test_primary_engines_use_weighted_consensus():
    engine = make_engine(
        pivot={"direction": "BUY", "score": 80.0},
        rsi={"direction": "BUY", "score": 90.0},
        ichimoku={"direction": "SELL", "score": 90.0},
        candlestick={"direction": "BUY", "score": 100.0},
    )

    result = engine.analyze(
        "BTCUSDT",
        "1h",
        [{"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}],
    )

    assert result["signal"] == "BUY"
    assert result["primary_confirmations"] == 2
    assert result["confluence"] == 60.0
    assert result["score"] == 86.67
    assert len(result["auxiliary_engines"]) == 3


def test_auxiliary_indicators_cannot_create_a_signal_alone():
    engine = make_engine(
        candlestick={"direction": "BUY", "score": 100.0},
        fibonacci={"direction": "BUY", "score": 100.0},
        smart_money={"direction": "BUY", "score": 100.0},
    )

    result = engine.analyze(
        "BTCUSDT",
        "1h",
        [{"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}],
    )

    assert result["signal"] == "NO TRADE"
    assert result["primary_confirmations"] == 0


def test_high_noise_rejects_otherwise_valid_primary_consensus():
    engine = make_engine(
        rsi={"direction": "BUY", "score": 90.0},
        ichimoku={"direction": "BUY", "score": 90.0},
    )
    engine.noise = FakeNoise("HIGH")

    result = engine.analyze(
        "BTCUSDT",
        "1h",
        [{"open": 100, "high": 101, "low": 99, "close": 100, "volume": 10}],
    )

    assert result["signal"] == "NO TRADE"
    assert result["valid"] is False
