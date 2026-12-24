from core.signal_horizon_review import (
    evaluate_signal_horizons, summarize_horizon_performance,
)


def _signal(events=None, observations=None):
    return {
        "signal_id": "sig-1", "symbol": "BTCUSDT", "market": "crypto",
        "direction": "BUY", "timeframe": "1h",
        "created_at": "2026-01-01T00:00:00+00:00",
        "entry": 100, "stop_loss": 90,
        "targets": [{"name": "tp1", "price": 110, "allocation_percent": 100}],
        "events": events or [], "observations": observations or [],
        "evidence": {"score_snapshot": {"total": 82},\n                     "position_sizing": {"risk_amount_usd": 20}},
    }


def test_one_week_review_uses_only_events_before_exact_horizon():
    signal = _signal(events=[
        {"event_type": "TAKE_PROFIT", "occurred_at": "2026-01-08T00:01:00+00:00",
         "details": {"target_name": "tp1", "target_price": 110}},
    ])
    reviews = evaluate_signal_horizons(
        [signal], as_of="2026-01-08T00:00:00+00:00"
    )
    assert len(reviews) == 1
    assert reviews[0]["horizon"] == "one_week"
    assert reviews[0]["status_at_horizon"] == "OPEN_AT_HORIZON"
    assert reviews[0]["total_r_multiple"] is None


def test_target_hit_and_capital_result_are_based_on_published_signal():
    signal = _signal(events=[
        {"event_type": "TAKE_PROFIT", "occurred_at": "2026-01-03T00:00:00+00:00",
         "details": {"target_name": "tp1", "target_price": 110}},
        {"event_type": "TARGETS_COMPLETED", "occurred_at": "2026-01-03T00:00:00+00:00",
         "details": {"realized_r_multiple": 1.0}},
    ])
    reviews = evaluate_signal_horizons(
        [signal], as_of="2026-01-08T00:00:00+00:00"
    )
    assert reviews[0]["status_at_horizon"] == "TARGETS_COMPLETED"
    assert reviews[0]["realized_r_multiple"] == 1.0
    summary = summarize_horizon_performance(reviews)
    assert summary["one_week"]["closed_winners"] == 1
    assert summary["one_week"]["capital_scenarios"]["fixed_position_sizing"]["final_capital"] == 1020


def test_open_signal_is_marked_to_last_price_before_horizon():
    signal = _signal(observations=[
        {"observed_at": "2026-01-07T23:59:00+00:00", "price": 105},
        {"observed_at": "2026-01-08T00:01:00+00:00", "price": 120},
    ])
    reviews = evaluate_signal_horizons(
        [signal], as_of="2026-01-08T00:00:00+00:00"
    )
    assert reviews[0]["status_at_horizon"] == "OPEN_AT_HORIZON"
    assert reviews[0]["mark_price"] == 105
    assert reviews[0]["total_r_multiple"] == 0.5
