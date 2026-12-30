"""Research-only risk sizing and structural exits. No orders or live execution."""
from __future__ import annotations

INITIAL_EQUITY = 100_000.0
# Conservative interpretation of the latest instruction: risk up to 2%.
RISK_FRACTIONS = (0.005, 0.01, 0.015, 0.02)
LEVERAGES = tuple(range(4, 11))


def structural_exit(direction, entry, support, resistance, buffer=0.0):
    """Use levels already confirmed at signal time; return None if invalid."""
    if direction not in ("BUY", "SELL") or entry <= 0 or buffer < 0:
        return None
    if not 0 < support < entry < resistance:
        return None
    if direction == "BUY":
        stop, target = support - buffer, resistance
        risk, reward = entry - stop, target - entry
    else:
        stop, target = resistance + buffer, support
        risk, reward = stop - entry, entry - target
    if stop <= 0 or risk <= 0 or reward < risk:
        return None
    return {"sl": stop, "tp": target, "rr": reward / risk}


def size_position(equity, entry, stop, risk_fraction, leverage):
    """Cap notional by available margin; risk is equity loss at stop, before costs."""
    if equity <= 0 or entry <= 0 or stop <= 0 or stop == entry:
        raise ValueError("invalid equity or prices")
    if risk_fraction not in RISK_FRACTIONS or leverage not in LEVERAGES:
        raise ValueError("outside research grid")
    qty = min(equity * risk_fraction / abs(entry - stop), equity * leverage / entry)
    notional = qty * entry
    return {"quantity": qty, "notional": notional, "margin": notional / leverage,
            "planned_risk": qty * abs(entry - stop)}
