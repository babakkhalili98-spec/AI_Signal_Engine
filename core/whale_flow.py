"""Normalize observed large transfers as evidence, never as trade orders."""
import math
from datetime import datetime, timezone


def evaluate_transfer(event, now=None, max_age_seconds=3600):
    """Return a descriptive observation, not a directional prediction."""
    if not isinstance(event, dict):
        return None
    now = now or datetime.now(timezone.utc)
    try:
        timestamp = datetime.fromisoformat(str(event["timestamp"]).replace("Z", "+00:00"))
        amount = float(event["amount"])
        if timestamp.tzinfo is None or now.tzinfo is None:
            return None
        age = (now - timestamp).total_seconds()
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not all(event.get(k) for k in ("id", "source", "asset")):
        return None
    if not math.isfinite(amount) or amount <= 0 or age < 0 or age > max_age_seconds:
        return None
    kind = event.get("kind", "unknown")
    if kind not in {"exchange_inflow", "exchange_outflow", "internal", "unknown"}:
        kind = "unknown"
    return {
        "id": str(event["id"]), "source": event["source"], "asset": event["asset"],
        "amount": amount, "kind": kind, "age_seconds": age,
        "direction": "unknown", "score_adjustment": 0,
        "warning": "Transfer alone does not establish a buy or sell.",
        "risk_flags": event.get("risk_flags") or event.get("labels") or [],
    }
