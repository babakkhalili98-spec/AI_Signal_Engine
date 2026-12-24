from core.signal_comparison import compare_signal_snapshots


def test_comparison_separates_observed_differences_from_hypotheses():
    result = compare_signal_snapshots(
        {
            "signal_id": "a", "symbol": "BTCUSDT", "timeframe": "1h",
            "direction": "BUY", "score": 82, "outcome": "TP1_HIT",
            "indicators_used": ["rsi", "macd"],
        },
        {
            "signal_id": "b", "symbol": "BTCUSDT", "timeframe": "1h",
            "direction": "BUY", "score": 68, "outcome": "STOP_LOSS_HIT",
            "indicators_used": ["rsi", "adx"],
        },
    )
    assert result["schema_version"] == "1.0"
    assert result["comparison_type"] == "descriptive_not_causal"
    fields = {item["field"] for item in result["observed_differences"]}
    assert {"score", "outcome", "analytical_tools_and_evidence"} <= fields
    assert result["hypotheses_for_research_only"]
    assert all(x["status"] == "UNTESTED_HYPOTHESIS"
               for x in result["hypotheses_for_research_only"])


def test_comparison_preserves_missing_values_and_does_not_infer_causality():
    result = compare_signal_snapshots(
        {"signal_id": "a", "score": None},
        {"signal_id": "b", "score": 75},
    )
    score = next(x for x in result["observed_differences"] if x["field"] == "score")
    assert score["left_value"] is None
    assert score["right_value"] == 75
    assert result["hypotheses_for_research_only"][0]["status"] == "UNTESTED_HYPOTHESIS"
