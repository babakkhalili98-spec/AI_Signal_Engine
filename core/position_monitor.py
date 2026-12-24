"""Read-only monitoring of previously issued signal levels.

This module emits an urgent manual-review/close alert. It deliberately has no
broker adapter and cannot place, simulate, or queue an order.
"""
from __future__ import annotations

import math

AUTO_CLOSE_ENABLED = False
ORDER_EXECUTION_ALLOWED = False


def evaluate_position_update(position, current_price=None, current_direction=None):
    """Return one deduplicated-worthy invalidation event or None.

    Opposite direction must be supplied by a separate confirmed analysis.
    A single noisy tick cannot invalidate a position unless it crosses the
    published stop level.
    """
    if not isinstance(position, dict):
        return None
    direction = str(position.get("direction", "")).upper()
    if direction not in {"BUY", "SELL"}:
        return None

    try:
        price = float(current_price)
        stop = float(position["stop_loss"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not all(math.isfinite(x) and x > 0 for x in (price, stop)):
        return None

    stop_hit = price <= stop if direction == "BUY" else price >= stop
    new_direction = str(current_direction or "NONE").upper()
    reversal = new_direction in {"BUY", "SELL"} and new_direction != direction

    if stop_hit:
        reason = "STOP_LOSS_BREACHED"
        urgency = "CRITICAL"
        message = "حدضرر اعلام‌شده شکسته شده؛ بررسی فوری و بستن دستی موقعیت."
    elif reversal:
        reason = "CONFIRMED_TREND_REVERSAL"
        urgency = "HIGH"
        message = "تحلیل جدید جهت مخالف را تأیید کرده؛ خروج دستی از موقعیت را بررسی کن."
    else:
        return None

    return {
        "event": reason,
        "urgency": urgency,
        "symbol": str(position.get("symbol", "UNKNOWN")),
        "original_direction": direction,
        "current_direction": new_direction,
        "current_price": price,
        "stop_loss": stop,
        "message": message,
        "manual_action_required": True,
        "automatic_close_enabled": AUTO_CLOSE_ENABLED,
        "order_execution_allowed": ORDER_EXECUTION_ALLOWED,
    }
