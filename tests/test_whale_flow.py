from datetime import datetime, timedelta, timezone

from core.whale_flow import evaluate_transfer


def test_transfer_is_evidence_not_direction():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    event = {"id": "tx", "source": "feed", "asset": "BTC", "amount": 100,
             "timestamp": now.isoformat(), "kind": "exchange_inflow"}
    result = evaluate_transfer(event, now)
    assert result["direction"] == "unknown"
    assert result["score_adjustment"] == 0
    assert evaluate_transfer(event, now + timedelta(hours=2)) is None
    assert evaluate_transfer(event, now - timedelta(seconds=1)) is None
    assert evaluate_transfer({**event, "amount": float("nan")}, now) is None
