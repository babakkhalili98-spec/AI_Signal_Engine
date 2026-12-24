import json

from core.signal_lifecycle import SignalLifecycleJournal


def make_journal(tmp_path):
    return SignalLifecycleJournal(tmp_path / "signals.sqlite3")


def test_tracks_variable_targets_and_partial_stop_out(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "s1", "symbol": "EURUSD", "market": "forex",
        "direction": "BUY", "timeframe": "1h", "entry": 1.1000,
        "stop_loss": 1.0900,
        "targets": [
            {"name": "tp1", "price": 1.1100, "allocation_percent": 40},
            {"name": "tp2", "price": 1.1200, "allocation_percent": 35},
            {"name": "tp3", "price": 1.1300, "allocation_percent": 25},
        ],
        "sources": {"price": "Alpari", "analysis": "internal"},
    })
    first = journal.process_price("s1", 1.1110, timestamp="2026-12-24T10:00:00+00:00")
    assert first["new_events"] == ["tp1"]
    stopped = journal.process_price("s1", 1.0890, timestamp="2026-12-24T11:00:00+00:00")
    assert stopped["status"] == "STOPPED"
    events = journal.events("s1")
    assert [event["event_type"] for event in events] == ["TAKE_PROFIT", "STOP_LOSS"]
    outcome = json.loads(events[-1]["details_json"])
    assert outcome["remaining_percent"] == 60
    assert abs(outcome["realized_r_multiple"] - (-0.16)) < 1e-9


def test_sell_direction_and_arbitrary_number_of_targets(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "s2", "symbol": "BTCUSDT", "direction": "SELL",
        "entry": 100, "stop_loss": 110,
        "targets": [
            {"name": "tp1", "price": 98, "allocation_percent": 40},
            {"name": "tp2", "price": 96, "allocation_percent": 35},
            {"name": "tp3", "price": 94, "allocation_percent": 25},
        ],
    })
    result = journal.process_price("s2", 89, timestamp="2026-12-24T12:00:00+00:00")
    assert result["status"] == "TARGETS_COMPLETED"
    assert result["new_events"] == ["tp1", "tp2", "tp3"]


def test_duplicate_signal_id_cannot_overwrite_different_signal(tmp_path):
    journal = make_journal(tmp_path)
    base = {"signal_id": "same", "symbol": "X", "direction": "BUY",
            "entry": 10, "stop_loss": 9,
            "targets": [{"name": "tp1", "price": 11, "allocation_percent": 100}]}
    journal.record_signal(base)
    changed = dict(base, entry=10.5)
    try:
        journal.record_signal(changed)
    except ValueError:
        pass
    else:
        raise AssertionError("different payload with same id must be rejected")

def test_weekly_summary_and_printable_html_include_outcome_reasons(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "print-1", "symbol": "XAUUSD", "market": "precious_metals",
        "direction": "BUY", "entry": 100, "stop_loss": 99,
        "targets": [{"name": "tp1", "price": 102, "allocation_percent": 100}],
        "sources": {"price": "TradingView"},
        "evidence": {"supporting_evidence": [{"category": "MARKET_STRUCTURE"}]},
    })
    journal.process_price("print-1", 102,
                          timestamp="2026-12-24T10:00:00+00:00",
                          market_evidence={"trend": "bullish", "volume": "expanding"})
    summary = journal.weekly_summary("2026-12-24T00:00:00+00:00",
                                     "2026-12-25T00:00:00+00:00")
    assert summary["metrics"]["winners"] == 1
    assert summary["by_source"]["price:TradingView"]["closed"] == 1
    assert summary["by_indicator"]["MARKET_STRUCTURE"]["closed"] == 1
    output = tmp_path / "weekly.html"
    journal.export_print_ready_html("2026-12-24T00:00:00+00:00",
                                    "2026-12-25T00:00:00+00:00", output)
    assert "گزارش ژورنال سیگنال‌ها" in output.read_text(encoding="utf-8")
    assert "TAKE_PROFIT" in output.read_text(encoding="utf-8")
