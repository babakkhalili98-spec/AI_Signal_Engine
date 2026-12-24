from datetime import datetime, timedelta, timezone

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
    result = engine.analyze("BTCUSDT", "1h", sample_candles())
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
    result = engine.analyze("BTCUSDT", "1h", sample_candles())
    assert result["signal"] == "NO TRADE"
    assert result["score"] == 18.0


def test_high_noise_rejects_otherwise_valid_consensus():
    engine = make_engine(**{
        name: {"direction": "BUY", "score": 100.0}
        for name in ENGINE_ATTRS
    })
    engine.noise = FakeNoise("HIGH")
    result = engine.analyze("BTCUSDT", "1h", sample_candles())
    assert result["signal"] == "NO TRADE"
    assert result["valid"] is False


def test_engine_feature_flags_disable_category_without_fabricating_points(monkeypatch):
    import config.settings as settings

    monkeypatch.setattr(settings, "USE_MACD", False)
    engine = make_engine(macd={"direction": "BUY", "score": 100.0})
    result = engine.analyze("BTCUSDT", "1h", sample_candles())
    macd = next(item for item in result["engines"] if item["engine"] == "MACD")
    assert macd["direction"] == "NONE"
    assert "Disabled" in macd["reason"]
    assert result["score_breakdown"]["MACD"] == 0.0

 
def test_insufficient_candle_history_is_rejected_before_indicator_analysis():
    result = SignalEngine().analyze("BTCUSDT", "1h", sample_candles(149))
    assert result["signal"] == "NO TRADE"
    assert result["valid"] is False
    assert result["data_quality"]["valid"] is False
    assert "Insufficient history" in result["data_quality"]["reason"]
    assert result["engines"] == []


def test_analysis_narrative_explains_rsi_divergence_inside_rsi_category():
    report = {
        "direction": "BUY", "score": 82, "threshold": 70,
        "confluence": 85, "confirmations": 4, "noise_level": "LOW",
        "supporting_evidence": [{
            "category": "RSI", "label": "RSI", "evidence_score": 90,
            "points": 7.2, "maximum_points": 8, "reason": "RSI trend supports BUY",
            "details": {
                "current_rsi": 42.5,
                "divergence": {"regular_bullish": True, "hidden_bullish": False,
                               "regular_bearish": False, "hidden_bearish": False},
            },
        }],
        "opposing_evidence": [{"label": "MACD", "reason": "bearish momentum"}],
        "unconfirmed_evidence": [],
    }
    text = SignalEngine.render_analysis_text(report)
    assert "مقدار RSI(14): 42.5" in text
    assert "مثبت معمولی" in text
    assert "شواهد مخالف" in text
    assert "MACD" in text

 
def test_in_progress_latest_candle_is_excluded_before_scoring():
    now = datetime.now(timezone.utc)
    candles = []
    for index in range(150):
        opened = now - timedelta(hours=150 - index)
        close = 100.0 + index * 0.1
        candles.append({
            "timestamp": opened.isoformat(), "open": close - 0.1,
            "high": close + 0.5, "low": close - 0.5,
            "close": close, "volume": 1000.0 + index,
        })
    forming_open = now - timedelta(minutes=10)
    candles.append({
        "timestamp": forming_open.isoformat(), "open": 500.0,
        "high": 600.0, "low": 400.0, "close": 550.0, "volume": 999999.0,
    })

    engine = make_engine(**{
        name: {"direction": "BUY", "score": 100.0}
        for name in ENGINE_ATTRS
    })
    result = engine.analyze("BTCUSDT", "1h", candles)

    assert result["signal"] == "BUY"
    assert result["data_quality"]["source_candle_count"] == 151
    assert result["data_quality"]["candle_count"] == 150
    assert result["data_quality"]["forming_candle_excluded"] is True

 
def test_out_of_order_candle_timestamps_are_rejected():
    candles = sample_candles()
    candles[-1], candles[-2] = candles[-2], candles[-1]
    result = SignalEngine().analyze("BTCUSDT", "1h", candles)
    assert result["signal"] == "NO TRADE"
    assert result["data_quality"]["valid"] is False
    assert "not strictly increasing" in result["data_quality"]["reason"]
