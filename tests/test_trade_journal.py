import pytest

import core.database_manager as database_module
from core.database_manager import DatabaseManager


def sample_trade():
    return {
        "trade_id": "TRADE-FUTURE-001",
        "signal_report_id": "SIG-FUTURE-001",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "direction": "BUY",
        "opened_at": "2026-12-24T00:00:00+00:00",
        "entry_price": 90000.0,
        "quantity": 0.001,
        "stop_loss": 88000.0,
        "take_profits": [92000.0, 94000.0],
        "fees": 0.2,
        "execution_source": "MANUAL_OR_EXTERNAL",
    }


def test_trade_journal_is_disabled_until_explicitly_activated(tmp_path):
    database = DatabaseManager()
    database.db_path = tmp_path / "future_trades.sqlite"
    database.initialize()

    try:
        with pytest.raises(PermissionError, match="disabled"):
            database.record_trade_journal_entry(sample_trade())
        assert database.get_trade_journal() == []
    finally:
        database.close()


def test_future_trade_journal_records_manual_execution_only_when_enabled(monkeypatch, tmp_path):
    monkeypatch.setattr(database_module, "TRADE_JOURNAL_ENABLED", True)
    database = DatabaseManager()
    database.db_path = tmp_path / "future_trades.sqlite"
    database.initialize()

    try:
        database.record_trade_journal_entry(sample_trade())
        rows = database.get_trade_journal()
        assert len(rows) == 1
        assert rows[0]["trade_id"] == "TRADE-FUTURE-001"
        assert rows[0]["signal_report_id"] == "SIG-FUTURE-001"
        assert rows[0]["weekday_fa"]
        assert rows[0]["status"] == "OPEN"

        database.close_trade_journal_entry(
            "TRADE-FUTURE-001",
            exit_price=92000.0,
            pnl=2.0,
            fees=0.4,
            at="2026-12-24T02:00:00+00:00",
        )
        closed = database.get_trade_journal()[0]
        assert closed["status"] == "CLOSED"
        assert closed["exit_price"] == 92000.0
        assert closed["pnl"] == 2.0
    finally:
        database.close()
