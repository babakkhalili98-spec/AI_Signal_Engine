from core.journal_performance import assess_period_performance, capital_scenarios


def test_fixed_and_compounded_capital_scenarios_are_separate():
    closed = [
        {"signal_id": "a", "realized_r_multiple": 2.0, "updated_at": "2026-01-01"},
        {"signal_id": "b", "realized_r_multiple": -1.0, "updated_at": "2026-01-02"},
        {"signal_id": "c", "realized_r_multiple": 1.0, "updated_at": "2026-01-03"},
    ]
    result = capital_scenarios(closed, initial_capital=1000, risk_percent=2)
    assert result["fixed_risk"]["net_profit"] == 40
    assert result["fixed_risk"]["final_capital"] == 1040
    assert round(result["compounded_risk"]["final_capital"], 2) == 1039.58
    assert result["hypothetical_only"] is True


def test_period_assessment_counts_winners_and_score_coverage():
    signals = {
        "a": {"signal_id": "a", "market": "crypto", "symbol": "BTCUSDT",
              "direction": "BUY", "timeframe": "1h", "realized_r_multiple": 1.5,
              "updated_at": "2026-01-01", "evidence": {"score_snapshot": {"total": 82}}},
        "b": {"signal_id": "b", "market": "crypto", "symbol": "BTCUSDT",
              "direction": "SELL", "timeframe": "1h", "realized_r_multiple": -1,
              "updated_at": "2026-01-02", "evidence": {"score_snapshot": {"total": 74}}},
        "c": {"signal_id": "c", "market": "forex", "symbol": "EURUSD",
              "direction": "BUY", "timeframe": "4h", "realized_r_multiple": None,
              "updated_at": "2026-01-03", "evidence": {}},
    }
    result = assess_period_performance(signals)
    assert result["signal_quality"]["issued"] == 3
    assert result["signal_quality"]["winners"] == 1
    assert result["signal_quality"]["high_score_signals"] == 2
    assert result["signal_quality"]["high_score_winners"] == 1
    assert result["capital_scenarios"]["closed_signals_used"] == 2
