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
