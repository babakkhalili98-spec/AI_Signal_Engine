import json

import pytest

from core.signal_lifecycle import SignalLifecycleJournal, generate_signal_id


def make_journal(tmp_path):
    return SignalLifecycleJournal(tmp_path / "signals.sqlite3")


def test_tracks_variable_targets_and_partial_stop_out(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "s1", "symbol": "EURUSD", "market": "forex",
        "direction": "BUY", "timeframe": "1h", "entry": 1.1000,
        "stop_loss": 1.0900,
        "targets": [
            {"name": "tp1", "price": 1.1100, "allocation_percent": 60},
            {"name": "tp2", "price": 1.1200, "allocation_percent": 25},
            {"name": "tp3", "price": 1.1300, "allocation_percent": 15},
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
    assert outcome["remaining_percent"] == 40
    assert abs(outcome["realized_r_multiple"] - 0.2) < 1e-9


def test_sell_direction_and_three_targets(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "s2", "symbol": "BTCUSDT", "direction": "SELL",
        "entry": 100, "stop_loss": 110,
        "targets": [
            {"name": "tp1", "price": 98, "allocation_percent": 60},
            {"name": "tp2", "price": 96, "allocation_percent": 25},
            {"name": "tp3", "price": 94, "allocation_percent": 15},
        ],
    })
    result = journal.process_price("s2", 89, timestamp="2026-12-24T12:00:00+00:00")
    assert result["status"] == "TARGETS_COMPLETED"
    assert result["new_events"] == ["tp1", "tp2", "tp3"]


def test_rejects_more_than_three_or_invalid_target_order(tmp_path):
    journal = make_journal(tmp_path)
    base = {"signal_id": "bad", "symbol": "X", "direction": "BUY",
            "entry": 10, "stop_loss": 9,
            "targets": [{"name": f"tp{i}", "price": 10+i} for i in range(1,5)]}
    with pytest.raises(ValueError):
        journal.record_signal(base)
    base["signal_id"] = "bad-order"
    base["targets"] = [{"name": "tp2", "price": 11}]
    with pytest.raises(ValueError):
        journal.record_signal(base)
    base["signal_id"] = "bad-allocation"
    base["targets"] = [
        {"name": "tp1", "price": 11, "allocation_percent": 40},
        {"name": "tp2", "price": 12, "allocation_percent": 40},
    ]
    with pytest.raises(ValueError):
        journal.record_signal(base)


def test_duplicate_signal_id_cannot_overwrite_different_signal(tmp_path):
    journal = make_journal(tmp_path)
    base = {"signal_id": "same", "symbol": "X", "direction": "BUY",
            "entry": 10, "stop_loss": 9,
            "targets": [{"name": "tp1", "price": 11, "allocation_percent": 100}]}
    journal.record_signal(base)
    changed = dict(base, entry=10.5)
    with pytest.raises(ValueError):
        journal.record_signal(changed)


def test_weekly_summary_and_printable_html_include_outcome_reasons(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "print-1", "symbol": "XAUUSD", "market": "precious_metals",
        "direction": "BUY", "entry": 100, "stop_loss": 99,
        "targets": [{"name": "tp1", "price": 102, "allocation_percent": 100}],
        "sources": {"price": "TradingView"},
        "evidence": {"supporting_evidence": [{"category": "MARKET_STRUCTURE"}]},
    })
    # Keep the issued signal inside the report's fixed historical window.
    import sqlite3
    with sqlite3.connect(journal.database_path) as db:
        db.execute(
            "UPDATE signal_journal SET created_at=? WHERE signal_id=?",
            ("2026-12-24T09:00:00+00:00", "print-1"),
        )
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



def test_persists_price_observations_and_reports_signal_at_fixed_age(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "horizon-1", "symbol": "BTCUSDT", "market": "crypto",
        "direction": "BUY", "timeframe": "1h", "entry": 100, "stop_loss": 90,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
        "evidence": {"score_snapshot": {"total": 84}},
    })
    import sqlite3
    with sqlite3.connect(journal.database_path) as db:
        db.execute(
            "UPDATE signal_journal SET created_at=? WHERE signal_id=?",
            ("2026-12-01T00:00:00+00:00", "horizon-1"),
        )
    journal.process_price("horizon-1", 105, timestamp="2026-12-07T23:59:00+00:00")
    review = journal.horizon_review(as_of="2026-12-08T00:00:00+00:00")
    one_week = [x for x in review["signal_reviews"] if x["horizon"] == "one_week"]
    assert len(one_week) == 1
    assert one_week[0]["status_at_horizon"] == "OPEN_AT_HORIZON"
    assert one_week[0]["mark_price"] == 105
    assert one_week[0]["total_r_multiple"] == 0.5



def test_generated_signal_ids_are_opaque_and_unique():
    first = generate_signal_id()
    second = generate_signal_id()
    assert first.startswith("sig_")
    assert len(first) == 36
    assert first != second


def test_signal_invalidation_requires_precise_reason_and_persists_event(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "invalidate-me", "symbol": "BTCUSDT", "market": "crypto",
        "direction": "BUY", "timeframe": "1h", "entry": 100, "stop_loss": 95,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
    })
    with pytest.raises(ValueError):
        journal.invalidate_signal("invalidate-me", reason_code="UNKNOWN", reason="bad")
    with pytest.raises(ValueError):
        journal.invalidate_signal("invalidate-me", reason_code="DATA_GAP", reason=" ")
    result = journal.invalidate_signal(
        "invalidate-me", reason_code="DATA_GAP",
        reason="A missing candle invalidates the signal's source window.",
        timestamp="2026-12-24T15:00:00+00:00",
        evidence={"missing_interval": "2026-12-24T14:45:00Z"},
    )
    assert result["invalidated"] is True
    assert result["status"] == "INVALIDATED"
    events = journal.events("invalidate-me")
    assert events[-1]["event_type"] == "INVALIDATED"
    details = json.loads(events[-1]["details_json"])
    assert details["reason_code"] == "DATA_GAP"
    assert details["evidence"]["missing_interval"] == "2026-12-24T14:45:00Z"
    assert journal.invalidate_signal(
        "invalidate-me", reason_code="MANUAL_REVIEW", reason="Already closed."
    )["invalidated"] is False



def test_record_signal_generates_and_returns_id_when_missing(tmp_path):
    journal = make_journal(tmp_path)
    signal_id = journal.record_signal({
        "symbol": "ETHUSDT", "market": "crypto", "direction": "BUY",
        "timeframe": "4h", "entry": 100, "stop_loss": 95,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
    })
    assert signal_id.startswith("sig_")
    assert len(signal_id) == 36
    assert journal.open_signals()[0]["signal_id"] == signal_id


def test_duplicate_signal_id_rejects_changes_to_immutable_payload(tmp_path):
    journal = make_journal(tmp_path)
    base = {
        "signal_id": "immutable", "symbol": "BTCUSDT", "market": "crypto",
        "direction": "BUY", "timeframe": "1h", "entry": 100, "stop_loss": 90,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
        "sources": {"provider": "source-a"},
        "evidence": {"score": 82},
    }
    journal.record_signal(base)
    changed_payloads = [
        dict(base, timeframe="4h"),
        dict(base, targets=[{"name": "tp1", "price": 115, "allocation_percent": 100}]),
        dict(base, sources={"provider": "source-b"}),
        dict(base, evidence={"score": 83}),
        dict(base, market="forex"),
    ]
    for changed in changed_payloads:
        with pytest.raises(ValueError, match="immutable signal data"):
            journal.record_signal(changed)


def test_out_of_order_market_observation_cannot_change_lifecycle(tmp_path):
    journal = make_journal(tmp_path)
    journal.record_signal({
        "signal_id": "ordered", "symbol": "BTCUSDT", "market": "crypto",
        "direction": "BUY", "timeframe": "1h", "entry": 100, "stop_loss": 90,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
    })
    first = journal.process_price(
        "ordered", 100, timestamp="2026-12-24T12:00:00+00:00"
    )
    assert first["status"] == "OPEN"
    stale = journal.process_price(
        "ordered", 80, timestamp="2026-12-24T11:00:00+00:00"
    )
    assert stale["ignored_out_of_order"] is True
    assert stale["status"] == "OPEN"
    assert journal.events("ordered") == []
    with pytest.raises(ValueError, match="same timestamp"):
        journal.process_price(
            "ordered", 80, timestamp="2026-12-24T12:00:00Z"
        )
    latest = journal.process_price(
        "ordered", 110, timestamp="2026-12-24T13:00:00+00:00"
    )
    assert latest["status"] == "TARGETS_COMPLETED"
    assert latest["new_events"] == ["tp1"]

