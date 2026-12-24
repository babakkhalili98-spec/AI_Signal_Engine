"""Large-wallet focus policy; unknown wallet sizes remain explicitly unverified."""
from __future__ import annotations


def classify_wallet_size(observation, *, large_usd=10_000_000, very_large_usd=100_000_000):
    """Classify by sourced wallet balance, never by token quantity alone."""
    raw = observation.get("wallet_balance_usd")
    if raw is not None:
        try:
            balance = float(raw)
        except (TypeError, ValueError):
            return {"tier": "invalid", "verified_large": False, "balance_usd": None}
        if balance < 0:
            return {"tier": "invalid", "verified_large": False, "balance_usd": None}
        if balance >= very_large_usd:
            tier = "very_large"
        elif balance >= large_usd:
            tier = "large"
        else:
            tier = "small"
        return {"tier": tier, "verified_large": tier in {"large", "very_large"},
                "balance_usd": balance}
    try:
        transfer_value = float(observation.get("usd_value"))
    except (TypeError, ValueError):
        transfer_value = None
    if transfer_value is not None and transfer_value >= large_usd:
        return {"tier": "large_transfer_unverified_wallet",
                "verified_large": False, "balance_usd": None}
    return {"tier": "unverified", "verified_large": False, "balance_usd": None}
