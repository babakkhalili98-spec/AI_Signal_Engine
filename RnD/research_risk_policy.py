"""Research-only risk sizing and structural exits. No orders or live execution."""
from __future__ import annotations

INITIAL_EQUITY = 100_000.0
# Price-distance cap and margin allocation are distinct.
MAX_STOP_DISTANCE = 0.02
MARGIN_FRACTIONS = (0.02, 0.03, 0.04, 0.05, 0.06, 0.07)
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
    if stop <= 0 or risk <= 0 or risk / entry > MAX_STOP_DISTANCE or reward < risk:
        return None
    return {"sl": stop, "tp": target, "rr": reward / risk}


def size_position(equity, entry, stop, margin_fraction, leverage):
    """Research sizing: allocate margin first; leverage determines notional."""
    if equity <= 0 or entry <= 0 or stop <= 0 or stop == entry:
        raise ValueError("invalid equity or prices")
    if margin_fraction not in MARGIN_FRACTIONS or leverage not in LEVERAGES:
        raise ValueError("outside research grid")
    if abs(entry - stop) / entry > MAX_STOP_DISTANCE + 1e-12:
        raise ValueError("stop exceeds price-distance cap")
    margin = equity * margin_fraction
    notional = margin * leverage
    qty = notional / entry
    return {"quantity": qty, "notional": notional, "margin": margin,
            "planned_risk": qty * abs(entry - stop)}
