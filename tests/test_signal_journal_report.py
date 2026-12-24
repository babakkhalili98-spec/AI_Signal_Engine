from core.signal_journal_report import build_weekly_signal_summary, format_weekly_signal_summary


def test_weekly_summary_separates_resolved_pending_and_signal_price_moves():
    rows = [
        {"symbol": "EURUSD", "timeframe": "1h", "direction": "BUY",
         "entry": 1.0, "outcome_price": 1.02, "outcome": "TP1_HIT",
         "local_date": "2026-12-21",
         "analysis_json": '{"supporting_evidence":[{"label":"RSI"}]}'},
        {"symbol": "EURUSD", "timeframe": "4h", "direction": "SELL",
         "entry": 1.0, "outcome_price": 1.01, "outcome": "STOP_LOSS_HIT",
         "local_date": "2026-12-22", "analysis_json": "{}"},
        {"symbol": "GBPUSD", "timeframe": "1h", "direction": "BUY",
         "entry": 1.2, "outcome_price": None, "outcome": "PENDING",
         "local_date": "2026-12-23", "analysis_json": "{}"},
    ]
    result = build_weekly_signal_summary(rows, "2026-12-21", "2026-12-27")
    assert result["signal_count"] == 3
    assert result["wins"] == 1
    assert result["losses"] == 1
    assert result["pending_count"] == 1
    assert result["win_rate_percent"] == 50.0
    assert result["average_directional_price_move_percent"] == 0.5
    assert result["evidence_frequency"] == {"RSI": 1}
    assert result["pnl_status"] == "NOT_CALCULABLE_FROM_SIGNAL_JOURNAL"
    assert "سود و زیان پولی واقعی" in format_weekly_signal_summary(result)
