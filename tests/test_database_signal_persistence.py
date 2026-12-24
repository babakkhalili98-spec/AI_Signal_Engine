import json
import sqlite3

from core.database_manager import DatabaseManager


def test_save_signal_v2_accepts_missing_confidence_and_optional_targets(tmp_path):
    database = DatabaseManager()
    database.db_path = tmp_path / "signals.sqlite"
    database.initialize()

    signal = {
        "report_id": "SIG-TEST-001",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "signal": "BUY",
        "final_score": 82.5,
        "risk": {
            "entry": 100.0,
            "sl": 95.0,
            "tp1": 105.0,
            "tp2": None,
            "tp3": None,
            "status": "RESEARCH_ONLY",
            "execution_allowed": False,
        },
        "metadata": {},
        "analysis_report": {"decision": "ISSUE_SIGNAL", "direction": "BUY", "data_quality": {"valid": True}, "risk": {"entry": 100.0, "stop_loss": 95.0, "targets": [105.0], "rr": 1.0, "execution_allowed": False}, "supporting_evidence": [{"label": "RSI", "reason": "test"}]},
        "analysis_text": "تحلیل: RSI و ساختار بازار همسو هستند.",
    }

    try:
        database.save_signal_v2(signal)
        row = database.fetchone(
            "SELECT * FROM signals WHERE report_id=?",
            ("SIG-TEST-001",),
        )

        assert row is not None
        assert row["score"] == 82.5
        assert row["confidence"] is None
        assert row["entry"] == 100.0
        assert row["stop_loss"] == 95.0
        assert row["tp1"] == 105.0
        assert row["tp2"] is None
        assert row["tp3"] is None

        payload = json.loads(row["payload_json"])
        assert payload["risk"]["status"] == "RESEARCH_ONLY"
        assert payload["risk"]["execution_allowed"] is False
        journal = database.fetchone(
            "SELECT * FROM signal_journal WHERE report_id=?",
            ("SIG-TEST-001",),
        )
        assert journal is not None
        assert journal["symbol"] == "BTCUSDT"
        assert journal["direction"] == "BUY"
        assert journal["local_date"]
        assert journal["local_time"]
        assert journal["weekday"]
        assert journal["weekday_fa"]
        assert journal["entry"] == 100.0
        assert journal["stop_loss"] == 95.0
        assert journal["tracking_status"] == "PENDING"
        assert journal["outcome"] == "PENDING"
        assert journal["analysis_text"] == signal["analysis_text"]
        assert json.loads(journal["analysis_json"])["decision"] == "ISSUE_SIGNAL"
    finally:
        database.close()


def test_save_signal_v2_rejects_missing_required_trade_levels(tmp_path):
    database = DatabaseManager()
    database.db_path = tmp_path / "signals.sqlite"
    database.initialize()

    try:
        signal = {
            "report_id": "SIG-TEST-002",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "signal": "BUY",
            "final_score": 80.0,
            "metadata": {},
            "analysis_report": {"decision": "ISSUE_SIGNAL", "data_quality": {"valid": True}},
            "analysis_text": "تحلیل آزمایشی",
        }

        try:
            database.save_signal_v2(signal)
        except ValueError as exc:
            assert "entry, stop_loss and TP1" in str(exc)
        else:
            raise AssertionError("Expected missing required levels to be rejected")
    finally:
        database.close()


def test_existing_database_migrates_signal_payload_column(tmp_path):
    database_path = tmp_path / "legacy.sqlite"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE signals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT UNIQUE,
            symbol TEXT,
            timeframe TEXT,
            signal_type TEXT,
            score REAL,
            confidence REAL,
            entry REAL,
            stop_loss REAL,
            tp1 REAL,
            tp2 REAL,
            tp3 REAL,
            created_at TEXT
        )
        """
    )
    connection.commit()
    connection.close()

    database = DatabaseManager()
    database.db_path = database_path
    database.initialize()

    try:
        columns = {
            row[1]
            for row in database.fetchall("PRAGMA table_info(signals)")
        }
        assert "payload_json" in columns
        assert "analysis_text" in columns
        assert "analysis_json" in columns
    finally:
        database.close()


def test_signal_journal_outcome_tracking_does_not_create_trade(tmp_path):
    database = DatabaseManager()
    database.db_path = tmp_path / "signals.sqlite"
    database.initialize()
    signal = {
        "report_id": "SIG-TEST-OUTCOME", "symbol": "ETHUSDT",
        "timeframe": "4h", "signal": "SELL", "final_score": 75.0,
        "created_at": "2026-12-24T00:00:00+00:00",
        "risk": {"entry": 3000.0, "sl": 3100.0, "tp1": 2800.0},
        "analysis_report": {"decision": "ISSUE_SIGNAL", "direction": "SELL", "data_quality": {"valid": True}, "risk": {"entry": 3000.0, "stop_loss": 3100.0, "targets": [2800.0], "rr": 2.0, "execution_allowed": False}},
        "analysis_text": "تحلیل: ساختار نزولی و مومنتوم فروش همسو هستند.",
    }
    try:
        database.save_signal_v2(signal)
        database.update_signal_journal_outcome(
            "SIG-TEST-OUTCOME", "TP1_HIT", price=2800.0,
            at="2026-12-24T02:00:00+00:00",
        )
        row = database.fetchone(
            "SELECT outcome, outcome_price, tracking_status FROM signal_journal WHERE report_id=?",
            ("SIG-TEST-OUTCOME",),
        )
        assert tuple(row) == ("TP1_HIT", 2800.0, "CLOSED")
        assert database.scalar("SELECT COUNT(*) FROM trades") == 0
    finally:
        database.close()

def test_signal_journal_can_be_retrieved_for_complete_weekly_date_range(tmp_path):
    database = DatabaseManager()
    database.db_path = tmp_path / "signals.sqlite"
    database.initialize()
    try:
        for report_id, day in (("SIG-WEEK-1", "2026-12-21"), ("SIG-WEEK-2", "2026-12-27"), ("SIG-OUTSIDE", "2026-12-28")):
            signal = {
                "report_id": report_id, "symbol": "EURUSD", "timeframe": "1h",
                "signal": "BUY", "final_score": 80.0,
                "created_at": f"{day}T09:00:00+00:00",
                "risk": {"entry": 1.0, "sl": 0.99, "tp1": 1.01},
                "analysis_report": {
                    "decision": "ISSUE_SIGNAL", "direction": "BUY",
                    "data_quality": {"valid": True},
                    "risk": {"entry": 1.0, "stop_loss": 0.99, "targets": [1.01],
                             "rr": 1.0, "execution_allowed": False},
                },
                "analysis_text": "ساختار و مومنتوم همسو هستند.",
            }
            database.save_signal_v2(signal)
        weekly = database.get_signal_journal_between("2026-12-21", "2026-12-27")
        assert [row["report_id"] for row in weekly] == ["SIG-WEEK-1", "SIG-WEEK-2"]
    finally:
        database.close()
