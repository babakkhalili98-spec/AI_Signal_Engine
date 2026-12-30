"""Research/signal evidence gate. Forecasts are not observations.

Call at decision time with the source publication/availability time, not just
the candle timestamp. Missing provenance fails closed. No execution actions.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Optional


@dataclass(frozen=True)
class Evidence:
    source: str
    observed_at: int  # UTC epoch seconds, end of observation interval
    available_at: int  # first time the engine could know this value
    value: float
    verified: bool
    complete: bool
    conflict: bool = False


def rejection_reason(item: Evidence, decision_at: int, max_age: int) -> Optional[str]:
    """Return a reason to quarantine, or None for admissible evidence."""
    if max_age < 0:
        raise ValueError("max_age must be nonnegative")
    if not item.source.strip() or not item.verified:
        return "UNVERIFIED_SOURCE"
    if not item.complete:
        return "INCOMPLETE"
    if item.conflict:
        return "UNRESOLVED_CONFLICT"
    if not isfinite(item.value):
        return "NONFINITE"
    if item.observed_at < 0 or item.available_at < item.observed_at:
        return "INVALID_TIMESTAMPS"
    if item.available_at > decision_at:
        return "NOT_YET_AVAILABLE"
    if decision_at - item.observed_at > max_age:
        return "STALE"
    return None


def evidence_gate(items, decision_at: int, max_age: int) -> dict:
    """Preserve rejected evidence for audit; never silently substitute it."""
    accepted, quarantined = [], []
    for item in items:
        reason = rejection_reason(item, decision_at, max_age)
        if reason is None:
            accepted.append(item)
        else:
            quarantined.append((item, reason))
    return {"accepted": accepted, "quarantined": quarantined,
            "status": "INSUFFICIENT_EVIDENCE" if not accepted else "REQUIRES_STRATEGY_VALIDATION"}
