"""Read-only economic event evaluation. No orders or external side effects."""
from datetime import datetime, timezone
import math


def _number(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError, OverflowError):
        return None


def evaluate_event(event, now=None):
    """Evaluate a normalized calendar event; timestamps must include a timezone.

    Event fields: id, name, release_at (ISO 8601), impact (high), forecast,
    actual, previous, currency, source. Scenarios are conditional, not forecasts.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or not isinstance(event, dict):
        return None
    try:
        release = datetime.fromisoformat(str(event["release_at"]).replace("Z", "+00:00"))
        if release.tzinfo is None:
            return None
        seconds = (release - now).total_seconds()
    except (KeyError, ValueError, TypeError, OverflowError):
        return None
    if not event.get("id") or not event.get("source"):
        return None
    forecast = _number(event.get("forecast"))
    actual = _number(event.get("actual"))
    surprise = None
    if forecast is not None and actual is not None and seconds <= 0:
        surprise = "above" if actual > forecast else "below" if actual < forecast else "in_line"
    high = str(event.get("impact", "")).lower() == "high"
    return {
        "id": str(event["id"]),
        "name": event.get("name", ""),
        "source": event["source"],
        "currency": event.get("currency", ""),
        "release_at": release.astimezone(timezone.utc).isoformat(),
        "seconds_to_release": seconds,
        "alert_due": high and 0 < seconds <= 1800,
        "forecast": forecast,
        "actual": actual if seconds <= 0 else None,
        "surprise": surprise,
        "warning": "Event risk: market reaction is uncertain; compare with consensus and revisions.",
    }


def event_scenarios(event, now=None):
    """Conditional macro scenarios; no price forecast or directional score."""
    evaluated = evaluate_event(event, now)
    if evaluated is None:
        return None
    return {
        "event": evaluated,
        "scenarios": [
            {"condition": "above", "description": "Above consensus; reaction depends on policy expectations and revisions."},
            {"condition": "below", "description": "Below consensus; reaction depends on policy expectations and revisions."},
            {"condition": "in_line", "description": "In line with consensus; details and revisions may dominate."},
        ],
        "score_adjustment": 0,
        "execution_allowed": False,
    }
