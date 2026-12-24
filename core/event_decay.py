"""Research-only recency proxy, NOT a measured causal market impact."""
from datetime import datetime, timezone
import math


def event_recency(release_at, now=None, half_life_minutes=120):
    """Percentage of initial assumed influence under an uncalibrated decay model."""
    now = now or datetime.now(timezone.utc)
    try:
        release = datetime.fromisoformat(str(release_at).replace("Z", "+00:00"))
        half = float(half_life_minutes)
        if release.tzinfo is None or now.tzinfo is None or not math.isfinite(half) or half <= 0:
            return None
        minutes = (now - release).total_seconds() / 60
        if minutes < 0:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return {"remaining_percent": round(100 * 2 ** (-minutes / half), 2),
            "minutes_since_release": round(minutes, 2), "half_life_minutes": half,
            "model": "uncalibrated_exponential_recency",
            "measured_market_impact": False, "score_adjustment": 0}
