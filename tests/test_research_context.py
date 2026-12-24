from datetime import datetime, timezone
from core.research_context import build_research_context


def test_context_deduplicates_and_never_changes_score():
    now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    event = {"id": "cpi", "source": "calendar", "name": "CPI",
             "release_at": "2026-01-01T12:20:00Z", "impact": "high"}
    flow = {"id": "tx", "source": "feed", "asset": "BTC", "amount": 10,
            "timestamp": "2026-01-01T11:50:00Z"}
    result = build_research_context([event, event], [flow, flow], now)
    assert len(result["economic_events"]) == 1
    assert result["economic_events"][0]["event"]["alert_due"]
    assert len(result["whale_flows"]) == 1
    assert result["score_adjustment"] == 0
    assert result["execution_allowed"] is False
