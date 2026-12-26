import json
from pathlib import Path

import cloud.run_signal_cycle as publisher


def test_public_signal_preserves_user_facing_classification_and_evidence():
    signal = {
        "signal_id": "SIG-TEST-1",
        "symbol": "EURUSD",
        "timeframe": "4h",
        "signal": "SELL",
        "market_type": "forex",
        "asset_class": "forex",
        "confluence": 78,
        "score_breakdown": {"trend": 20},
        "data_quality": {"valid": True, "candle_count": 200},
        "analysis_text": "شواهد نزولی همسو هستند.",
        "analysis_report": {
            "supporting_evidence": [{"label": "ساختار بازار", "reason": "شکست کف"}],
            "opposing_evidence": [],
        },
        "entry": 1.08,
        "sl": 1.09,
        "tp1": 1.07,
        "tp2": 1.06,
        "tp3": 1.05,
    }
    result = publisher.public_signal(signal)
    for key in (
        "market_type", "asset_class", "confluence", "score_breakdown",
        "data_quality", "analysis_report", "analysis_text",
    ):
        assert result[key] == signal[key]
    assert result["execution_allowed"] is False
    assert result["publication_status"] == "RESEARCH_ONLY"


def test_publication_writes_latest_and_daily_history_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(publisher, "PUBLISH_DIR", tmp_path / "published")
    monkeypatch.setattr(publisher, "LATEST_FILE", tmp_path / "published" / "latest_signals.json")
    monkeypatch.setenv("SOURCE_COMMIT", "abc123")
    signal = {
        "signal_id": "SIG-TEST-2",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "signal": "BUY",
        "entry": 100,
        "sl": 95,
        "tp1": 105,
        "analysis_text": "test rationale",
        "analysis_report": {"supporting_evidence": [], "opposing_evidence": []},
        "risk": {"execution_allowed": False},
    }
    generated = "2026-12-26T12:00:00Z"
    publisher.write_publication([signal], generated)

    latest = json.loads((tmp_path / "published" / "latest_signals.json").read_text(encoding="utf-8"))
    history_path = tmp_path / "published" / "history" / "2026-12-26.jsonl"
    history = [json.loads(line) for line in history_path.read_text(encoding="utf-8").splitlines()]
    assert latest["signal_count"] == 1
    assert latest["signals"][0]["signal_id"] == "SIG-TEST-2"
    assert latest["execution_allowed"] is False
    assert history[0]["generated_at_utc"] == generated
    assert history[0]["signal_id"] == "SIG-TEST-2"

def test_scan_history_records_zero_signal_scans_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(publisher, "SCAN_HISTORY_DIR", tmp_path / "scans")
    record = {
        "schema_version": 1,
        "scan_id": "github:123:1",
        "generated_at_utc": "2026-12-26T14:00:00Z",
        "engine": "AI_Signal_Engine",
        "mode": "signal_only",
        "execution_allowed": False,
        "scan_status": "no_candidates_returned",
        "signal_count": 0,
        "signal_ids": [],
    }
    publisher.append_scan_record(record)
    publisher.append_scan_record(record)
    path = tmp_path / "scans" / "2026-12-26.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["scan_id"] == "github:123:1"
    assert rows[0]["scan_status"] == "no_candidates_returned"
    assert rows[0]["signal_count"] == 0


def test_scan_history_keeps_failed_scans_distinct(tmp_path, monkeypatch):
    monkeypatch.setattr(publisher, "SCAN_HISTORY_DIR", tmp_path / "scans")
    base = {
        "schema_version": 1,
        "generated_at_utc": "2026-12-26T14:00:00Z",
        "engine": "AI_Signal_Engine",
        "mode": "signal_only",
        "execution_allowed": False,
        "signal_count": 0,
        "signal_ids": [],
    }
    publisher.append_scan_record({**base, "scan_id": "run:1", "scan_status": "error", "error_type": "TimeoutError"})
    publisher.append_scan_record({**base, "scan_id": "run:2", "scan_status": "no_candidates_returned"})
    path = tmp_path / "scans" / "2026-12-26.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["scan_status"] for row in rows] == ["error", "no_candidates_returned"]
