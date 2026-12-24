from core.journal_performance import assess_period_performance, capital_scenarios


def test_capital_scenarios_do_not_assume_fixed_risk_percent():
    signals = [
        {"signal_id": "a", "realized_r_multiple": 2.0, "updated_at": "2026-01-01",
         "risk_amount_usd": 25.0},
        {"signal_id": "b", "realized_r_multiple": -1.0, "updated_at": "2026-01-02",
         "risk_amount_usd": 40.0},
    ]
    result = capital_scenarios(signals, initial_capital=1000)
    assert result["gross_r"] == 1.0
    assert result["dollar_pnl_available"] is True
    assert result["fixed_position_sizing"]["net_profit"] == 10.0
    assert result["fixed_position_sizing"]["final_capital"] == 1010.0


def test_dollar_return_is_unavailable_without_recorded_position_size():
    result = capital_scenarios([
        {"signal_id": "a", "realized_r_multiple": 1.5, "updated_at": "2026-01-01"}
    ], initial_capital=1000)
    assert result["initial_capital"] == 1000
    assert result["dollar_pnl_available"] is False
    assert result["fixed_position_sizing"]["final_capital"] is None
    assert result["missing_position_sizing_signal_ids"] == ["a"]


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
    assert result["capital_scenarios"]["signals_used"] == 2
    assert result["capital_scenarios"]["dollar_pnl_available"] is False



def test_gross_and_compounded_gross_are_reported_without_commission():
    signals = [
        {"signal_id": "a", "realized_r_multiple": 1.0, "updated_at": "2026-01-01",
         "risk_amount_usd": 20.0},
        {"signal_id": "b", "realized_r_multiple": 1.0, "updated_at": "2026-01-02",
         "risk_amount_usd": 20.0},
    ]
    result = capital_scenarios(signals, initial_capital=1000)
    assert result["gross_profit"]["gross_profit_usd"] == 40.0
    assert result["gross_profit"]["final_capital_usd"] == 1040.0
    assert abs(result["compounded_gross_profit"]["gross_profit_usd"] - 40.4) < 1e-9
    assert abs(result["compounded_gross_profit"]["final_capital_usd"] - 1040.4) < 1e-9
    assert result["cost_status"] == "NOT_DEDUCTED"
    assert "commission" in result["cost_note"]


def test_compounded_gross_is_unavailable_without_any_recorded_stop_risk():
    result = capital_scenarios([
        {"signal_id": "missing", "realized_r_multiple": 1.0}
    ], initial_capital=1000)
    assert result["gross_profit"]["gross_profit_usd"] is None
    assert result["compounded_gross_profit"]["gross_profit_usd"] is None



def test_capital_scenarios_report_peak_to_trough_drawdown():
    result = capital_scenarios([
        {"signal_id": "win", "realized_r_multiple": 2.0,
         "risk_amount_usd": 20.0, "updated_at": "2026-01-01"},
        {"signal_id": "loss", "realized_r_multiple": -1.0,
         "risk_amount_usd": 60.0, "updated_at": "2026-01-02"},
    ], initial_capital=1000)
    drawdown = result["drawdown"]
    assert drawdown["fixed_gross_maximum_drawdown_usd"] == 60.0
    assert abs(drawdown["fixed_gross_maximum_drawdown_percent"] - (60 / 1040 * 100)) < 1e-9
    assert drawdown["compounded_gross_maximum_drawdown_usd"] is not None


def test_invalid_and_expired_signals_are_not_counted_as_open_or_closed():
    result = assess_period_performance({
        "win": {"signal_id": "win", "status": "TARGETS_COMPLETED",
                "realized_r_multiple": 1.0, "risk_amount_usd": 10.0},
        "invalid": {"signal_id": "invalid", "status": "INVALID",
                    "realized_r_multiple": None},
        "expired": {"signal_id": "expired", "status": "EXPIRED",
                    "realized_r_multiple": None},
        "open": {"signal_id": "open", "status": "OPEN",
                 "realized_r_multiple": None},
    })
    quality = result["signal_quality"]
    assert quality["issued"] == 4
    assert quality["closed"] == 1
    assert quality["invalid"] == 1
    assert quality["expired_or_cancelled"] == 1
    assert quality["open"] == 1
    assert quality["invalid_rate_percent_of_issued"] == 25.0
