"""Daily sourced whale-activity digest; never infers trades from transfers."""
from __future__ import annotations

from collections import defaultdict

from core.whale_wallet_filter import classify_wallet_size


def build_daily_whale_report(observations):
    """Summarize same-day observations already normalized by source adapters."""
    totals = defaultdict(lambda: {"exchange_inflow": 0.0, "exchange_outflow": 0.0})
    counts = defaultdict(int)
    items = []
    seen = set()
    for item in observations or []:
        if not isinstance(item, dict):
            continue
        key = (str(item.get("source", "")), str(item.get("id", "")))
        if not all(key) or key in seen:
            continue
        seen.add(key)
        wallet_size = classify_wallet_size(item)
        if wallet_size["tier"] in {"small", "invalid"}:
            continue
        asset = str(item.get("asset", "UNKNOWN")).upper()
        kind = item.get("kind", "unknown")
        try:
            amount = float(item.get("amount", 0))
        except (TypeError, ValueError):
            continue
        if amount <= 0:
            continue
        counts[asset] += 1
        if kind in ("exchange_inflow", "exchange_outflow"):
            totals[asset][kind] += amount
        items.append({
            "asset": asset, "source": item.get("source"), "id": item.get("id"),
            "kind": kind, "amount": amount,
            "wallet_label": item.get("wallet_label") or item.get("labels"),
            "wallet_tier": wallet_size["tier"],
            "wallet_balance_usd": wallet_size["balance_usd"],
            "large_wallet_verified": wallet_size["verified_large"],
            "risk_flags": item.get("risk_flags") or [],
            "timestamp": item.get("timestamp"),
        })
    assets = sorted(set(counts) | set(totals))
    return {
        "assets": [{
            "asset": asset, "observations": counts[asset],
            "exchange_inflow": totals[asset]["exchange_inflow"],
            "exchange_outflow": totals[asset]["exchange_outflow"],
        } for asset in assets],
        "observations": items,
        "trade_direction_inferred": False,
        "warning": "Transfers do not prove buys or sells; classified trades require trade-level source evidence.",
        "execution_allowed": False,
    }
