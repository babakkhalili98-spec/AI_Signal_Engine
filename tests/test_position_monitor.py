from core.position_monitor import evaluate_position_update


def test_stop_breach_emits_manual_urgent_alert_only():
    event = evaluate_position_update(
        {"symbol": "BTCUSDT", "direction": "BUY", "stop_loss": 95},
        current_price=94,
    )
    assert event["event"] == "STOP_LOSS_BREACHED"
    assert event["manual_action_required"] is True
    assert event["automatic_close_enabled"] is False
    assert event["order_execution_allowed"] is False


def test_confirmed_reversal_emits_alert():
    event = evaluate_position_update(
        {"symbol": "EURUSD", "direction": "SELL", "stop_loss": 1.12},
        current_price=1.10,
        current_direction="BUY",
    )
    assert event["event"] == "CONFIRMED_TREND_REVERSAL"


def test_no_reversal_or_stop_hit_is_silent():
    assert evaluate_position_update(
        {"direction": "BUY", "stop_loss": 95},
        current_price=100,
        current_direction="BUY",
    ) is None
