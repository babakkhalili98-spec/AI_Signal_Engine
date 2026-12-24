from datetime import datetime, timedelta, timezone

from core.economic_events import evaluate_event


def test_alert_window_and_release_surprise():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    event = {"id": "cpi", "source": "calendar", "impact": "high",
             "release_at": (now + timedelta(minutes=30)).isoformat(),
             "forecast": 2.5, "actual": 2.7}
    result = evaluate_event(event, now)
    assert result["alert_due"] is True
    assert result["actual"] is None
    assert result["surprise"] is None
    assert evaluate_event(event, now + timedelta(minutes=30))["surprise"] == "above"
    assert evaluate_event(event, now - timedelta(seconds=1))["alert_due"] is False


def test_invalid_and_missing_data():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert evaluate_event({"id": "x", "release_at": "bad"}, now) is None
    assert evaluate_event({"id": "x", "source": "s", "release_at": "2026-01-01"}, now) is None
    result = evaluate_event({"id": "x", "source": "s", "release_at": now.isoformat(),
                             "forecast": "NaN", "actual": 1}, now)
    assert result["surprise"] is None
    assert result["alert_due"] is False

def test_conditional_scenarios_do_not_change_score():
    from core.economic_events import event_scenarios
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    event = {"id": "cpi", "source": "calendar", "impact": "high",
             "release_at": (now + timedelta(minutes=10)).isoformat(), "forecast": 2.5}
    result = event_scenarios(event, now)
    assert [s["condition"] for s in result["scenarios"]] == ["above", "below", "in_line"]
    assert result["score_adjustment"] == 0
    assert result["execution_allowed"] is False
    assert event_scenarios({}, now) is None
