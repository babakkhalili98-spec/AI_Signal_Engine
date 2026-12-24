"""Observed post-release price-response retention; not a forecast."""
from datetime import datetime, timezone
import math


def response_retention(pre_release_price, initial_post_price, observed_price,
                       pre_release_at, initial_post_at, observed_at,
                       expected_window_minutes):
    """Measure signed displacement retained vs initial reaction.

    Returns None unless all prices/timestamps are valid and initial reaction is
    non-zero. Values below 0 indicate reversal; above 100 indicate amplification.
    It is a realized price-response ratio, not causal attribution to the news.
    """
    try:
        prices = [float(pre_release_price), float(initial_post_price), float(observed_price)]
        if any(not math.isfinite(p) or p <= 0 for p in prices):
            return None
        times = []
        for value in (pre_release_at, initial_post_at, observed_at):
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                return None
            times.append(dt.astimezone(timezone.utc))
        window = float(expected_window_minutes)
        if not math.isfinite(window) or window <= 0:
            return None
        initial_minutes = (times[1] - times[0]).total_seconds() / 60
        elapsed = (times[2] - times[1]).total_seconds() / 60
        if initial_minutes < 0 or elapsed < 0 or elapsed > window + 5:
            return None
        impulse = prices[1] - prices[0]
        if abs(impulse) <= max(prices[0] * 1e-10, 1e-12):
            return None
        retained = prices[2] - prices[0]
        return {
            "remaining_percent": round(retained / impulse * 100, 2),
            "initial_move_percent": round(impulse / prices[0] * 100, 5),
            "current_move_percent": round(retained / prices[0] * 100, 5),
            "minutes_after_initial_reaction": round(elapsed, 2),
            "window_minutes": window,
            "interpretation": "observed_signed_price_response_not_causal_news_impact",
            "measured_market_impact": False,
        }
    except (TypeError, ValueError, OverflowError):
        return None
