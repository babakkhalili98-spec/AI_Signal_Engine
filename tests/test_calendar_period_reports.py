from core.journal_performance import calendar_period_reports


def test_calendar_period_reports_use_issue_time_and_keep_gross_costs_separate():
    rows = [
        {"signal_id": "a", "created_at": "2026-01-02T10:00:00Z",
         "realized_r_multiple": 2.0, "risk_amount_usd": 20.0},
        {"signal_id": "b", "created_at": "2026-01-03T10:00:00Z",
         "realized_r_multiple": -1.0, "risk_amount_usd": 30.0},
        {"signal_id": "c", "created_at": "2026-02-01T10:00:00Z",
         "realized_r_multiple": 0.0, "risk_amount_usd": 10.0},
        {"signal_id": "bad", "created_at": "not-a-date",
         "realized_r_multiple": 1.0, "risk_amount_usd": 10.0},
    ]
    report = calendar_period_reports(rows, initial_capital=1000)
    jan = report["periods"]["monthly"]["2026-01"]
    assert jan["signal_count"] == 2
    assert jan["performance"]["signal_quality"]["winners"] == 1
    assert jan["performance"]["signal_quality"]["losers"] == 1
    assert jan["performance"]["capital_scenarios"]["gross_profit"]["gross_profit_usd"] == 10.0
    assert jan["performance"]["capital_scenarios"]["compounded_gross_profit"]["gross_profit_usd"] is not None
    assert jan["cost_scenarios"]["base_gross_no_costs"]["costs_deducted"] == []
    assert jan["cost_scenarios"]["net_scenarios"]["status"] == "NOT_IMPLEMENTED"
    assert report["signals_excluded_for_invalid_timestamp"] == ["bad"]
    assert report["periods"]["daily"]["2026-01-02"]["signal_count"] == 1
    assert report["periods"]["quarterly"]["2026-Q1"]["signal_count"] == 3
    assert report["periods"]["semiannual"]["2026-H1"]["signal_count"] == 3
    assert report["periods"]["annual"]["2026"]["signal_count"] == 3
