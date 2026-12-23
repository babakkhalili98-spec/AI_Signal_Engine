import json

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
        }

        try:
            database.save_signal_v2(signal)
        except ValueError as exc:
            assert "entry, stop_loss and TP1" in str(exc)
        else:
            raise AssertionError("Expected missing required levels to be rejected")
    finally:
        database.close()
