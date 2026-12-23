from score.score_engine import ScoreEngine


class EmptyDNA:
    def get_dna(self, **kwargs):
        return {
            "dna_status": "DATA_NOT_ENOUGH",
            "minimum_score": 70.0,
            "sample_size": 0,
            "win_rate": 0.0,
        }


def test_confluence_percentage_is_scaled_to_forty_points():
    engine = ScoreEngine(dna_selector=EmptyDNA())
    result = engine.calculate(
        {
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "signal": "BUY",
            "confluence": 90.0,
            "confidence": 90.0,
            "risk": {"rr1": 2.0},
        }
    )

    assert result["confluence_score"] == 36.0
    assert result["minimum_score"] == 72.0
    assert result["dna_status"] == "DATA_NOT_ENOUGH"


def test_dna_minimum_score_can_raise_the_baseline():
    class StrictDNA:
        def get_dna(self, **kwargs):
            return {
                "dna_status": "VALIDATED",
                "minimum_score": 88.0,
                "sample_size": 500,
                "win_rate": 0.72,
                "best_timeframe": "H1",
            }

    engine = ScoreEngine(dna_selector=StrictDNA())
    result = engine.calculate(
        {
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "signal": "BUY",
            "confluence": 100.0,
            "confidence": 95.0,
            "risk": {"rr1": 2.5},
        }
    )

    assert result["minimum_score"] == 88.0
    assert engine.validate(
        {
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "signal": "BUY",
            "confluence": 100.0,
            "confidence": 95.0,
            "risk": {"rr1": 2.5},
        }
    ) is True
