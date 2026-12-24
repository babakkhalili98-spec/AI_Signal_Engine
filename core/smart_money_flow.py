"""Read-only smart-money flow aggregation; never converts transfers into trades."""
from __future__ import annotations

from collections import defaultdict


def summarize_flows(observations):
    """Aggregate only explicitly classified exchange inflows/outflows.

    Suspicion is reported only when a source supplies explicit risk flags or
    labels. No wallet identity or illicit activity is inferred from size alone.
    """
    totals = defaultdict(lambda: {"exchange_inflow": 0.0, "exchange_outflow": 0.0})
    suspicious = []
    accepted = []
    seen = set()
    for item in observations or []:
        if not isinstance(item, dict):
            continue
        identity = (str(item.get("source", "")), str(item.get("id", "")))
        if not all(identity) or identity in seen:
            continue
        seen.add(identity)
        asset = str(item.get("asset", "UNKNOWN")).upper()
        kind = item.get("kind")
        try:
            amount = float(item.get("amount"))
        except (TypeError, ValueError, OverflowError):
            continue
        if amount <= 0:
            continue
        if kind in {"exchange_inflow", "exchange_outflow"}:
            totals[asset][kind] += amount
            accepted.append(item)
        flags = item.get("risk_flags") or item.get("labels") or []
        if isinstance(flags, str):
            flags = [flags]
        if flags:
            suspicious.append({
                "id": item.get("id"),
                "asset": asset,
                "source": item.get("source"),
                "flags": [str(flag) for flag in flags],
                "interpretation": "پرچم ریسک اعلام‌شده از سوی منبع؛ نیازمند راستی‌آزمایی مستقل.",
            })
    return {
        "by_asset": {asset: dict(values) for asset, values in totals.items()},
        "suspicious_observations": suspicious,
        "observations_count": len(accepted),
        "score_adjustment": 0,
        "trade_direction_inferred": False,
    }
