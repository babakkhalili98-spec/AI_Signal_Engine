from score.score_engine import ScoreEngine


def test_score_engine_uses_signal_engine_table_score_without_legacy_additions():
    engine = ScoreEngine()
    signal = {
        "symbol": "BTCUSDT", "timeframe": "1h", "signal": "BUY",
        "score": 73.5, "score_breakdown": {"RSI": 8.0, "PIVOT": 10.0},
        "scoring_model": "PROVISIONAL_100_POINT_TABLE",
        "risk": {"rr": 1.8},
    }
    result = engine.calculate(signal)
    assert result["final_score"] == 73.5
    assert result["score_breakdown"] == {"RSI": 8.0, "PIVOT": 10.0}
    assert result["dna_score"] == 0.0
    assert result["minimum_score"] == 70.0
    assert engine.validate(signal) is True


def test_score_engine_does_not_add_old_base_confidence_or_dna_points():
    class HighDNA:
        def get_dna(self, **kwargs):
            return {"status": "VALIDATED", "win_rate": 0.99, "sample_size": 5000}

    engine = ScoreEngine(dna_selector=HighDNA())
    result = engine.calculate({
        "symbol": "BTCUSDT", "timeframe": "1h", "signal": "BUY",
        "score": 12.0, "confidence": 100.0, "confluence": 100.0,
        "risk": {"rr": 4.0},
    })
    assert result["final_score"] == 12.0
    assert result["dna_score"] == 0.0
    assert result["dna_status"] == "VALIDATED"
    assert engine.validate({
        "symbol": "BTCUSDT", "timeframe": "1h", "signal": "BUY",
        "score": 12.0, "risk": {"rr": 4.0},
    }) is False


def test_score_engine_rejects_rr_below_one():
    engine = ScoreEngine()
    assert engine.validate({
        "symbol": "BTCUSDT", "timeframe": "1h", "signal": "BUY",
        "score": 90.0, "risk": {"rr": 0.9},
    }) is False
