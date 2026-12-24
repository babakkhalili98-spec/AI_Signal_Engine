"""Aggregate sourced observations without changing signal scores."""
from datetime import datetime, timezone
from core.economic_events import event_scenarios
from core.whale_flow import evaluate_transfer
from core.event_decay import event_recency


def build_research_context(events=(), transfers=(), now=None):
    """Build optional context from already acquired observations, not predictions."""
    now = now or datetime.now(timezone.utc)
    calendar, flows = [], []
    seen_events, seen_flows = set(), set()
    for raw in events:
        result = event_scenarios(raw, now)
        if result is None:
            continue
        event = result["event"]
        event["recency_proxy"] = event_recency(event["release_at"], now)
        key = (str(event["source"]), event["id"])
        if key not in seen_events:
            seen_events.add(key)
            calendar.append(result)
    for raw in transfers:
        result = evaluate_transfer(raw, now)
        if result is None:
            continue
        key = (str(result["source"]), result["id"])
        if key not in seen_flows:
            seen_flows.add(key)
            flows.append(result)
    return {"economic_events": calendar, "whale_flows": flows,
            "score_adjustment": 0, "execution_allowed": False}
