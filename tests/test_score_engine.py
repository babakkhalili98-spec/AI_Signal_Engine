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
    assert result["dna_research_evidence"] == []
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



def test_score_engine_exposes_matching_research_evidence_without_scoring_it(tmp_path):
    import json
    from core.dna_selector import DNASelector

    root = tmp_path
    evidence_dir = root / "data" / "research" / "dna_evidence"
    evidence_dir.mkdir(parents=True)
    record = {
        "record_type": "APPROVED_RESEARCH_DNA_EVIDENCE",
        "proposal_id": "abc123",
        "scope": {"symbol": "BTCUSDT", "timeframe": "1h", "direction": "BUY",
                  "tool": "ema_cross", "horizon_bars": 3},
        "metrics": {"oos": {"samples": 50, "mean_forward_return": 0.01}},
        "production_activation": "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL",
    }
    (evidence_dir / "abc123.json").write_text(json.dumps(record))
    selector = DNASelector(base_path=str(root / "RnD"))
    result = ScoreEngine(dna_selector=selector).calculate({
        "symbol": "BTCUSDT", "timeframe": "1h", "signal": "BUY",
        "score": 73.5, "risk": {"rr": 1.5},
    })
    assert len(result["dna_research_evidence"]) == 1
    assert result["dna_research_evidence"][0]["proposal_id"] == "abc123"
    assert result["dna_score"] == 0.0
    assert result["final_score"] == 73.5
