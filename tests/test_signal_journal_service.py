from core.signal_journal_service import SignalJournalService


def test_service_records_published_signal_and_processes_market_updates(tmp_path):
    service = SignalJournalService(tmp_path / "signals.sqlite3")
    signal_id = service.record_published_signal(
        {"symbol": "EURUSD", "direction": "BUY", "timeframe": "1h"},
        {"entry": 1.10, "stop_loss": 1.09,
         "targets": [{"name": "tp0", "price": 1.11, "allocation_percent": 100}]},
        market="forex",
        sources={"market_data": "Alpari", "analysis": "AI Signal Engine"},
        evidence={"reasons": ["structure", "momentum"]},
    )
    result = service.on_market_update("EURUSD", 1.111,
                                      timestamp="2026-12-24T13:00:00+00:00")
    assert result[0]["signal_id"] == signal_id
    assert result[0]["status"] == "TARGETS_COMPLETED"


def test_journal_reconstructs_usd_pnl_from_recorded_stop_risk(tmp_path):
    service = SignalJournalService(tmp_path / "signals.sqlite3")
    signal_id = service.record_published_signal(
        {"symbol": "BTCUSDT", "direction": "BUY", "timeframe": "1h"},
        {"entry": 100.0, "stop_loss": 90.0,
         "targets": [{"name": "tp1", "price": 110.0,
                      "allocation_percent": 100}],
         "risk_amount_usd": 8.0},
        market="crypto",
        sources={"market_data": "public-feed"},
    )
    # Keep the issued signal inside the report's fixed historical window.
    import sqlite3
    with sqlite3.connect(service.journal.database_path) as db:
        db.execute(
            "UPDATE signal_journal SET created_at=? WHERE signal_id=?",
            ("2026-12-24T12:00:00+00:00", signal_id),
        )
    service.on_market_update(
        "BTCUSDT", 110.0, timestamp="2026-12-24T13:00:00+00:00"
    )
    report = service.journal.weekly_summary(
        "2026-12-24T00:00:00+00:00", "2026-12-25T00:00:00+00:00"
    )
    capital = report["performance_review"]["capital_scenarios"]
    assert signal_id in report["signals"]
    assert capital["dollar_pnl_available"] is True
    assert capital["fixed_position_sizing"]["net_profit"] == 8.0
    assert capital["fixed_position_sizing"]["final_capital"] == 1008.0
    assert capital["compounded_capital"]["final_capital"] == 1008.0
