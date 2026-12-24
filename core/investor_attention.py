"""Investor search-attention observations; attention is not buy/sell intent."""
from __future__ import annotations

ALLOWED_PROVIDERS = {"google_trends", "chatgpt", "other_search", "other_tool"}


def normalize_attention_observation(raw):
    if not isinstance(raw, dict):
        return None
    provider = str(raw.get("provider", "")).lower()
    asset = str(raw.get("asset", "")).strip().upper()
    if provider not in ALLOWED_PROVIDERS or not asset:
        return None
    try:
        value = float(raw["interest"])
        baseline = float(raw["baseline"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not (0 <= value <= 100 and 0 <= baseline <= 100):
        return None
    if not raw.get("timestamp") or not raw.get("source_url"):
        return None
    return {
        "provider": provider, "asset": asset, "market": raw.get("market", "unknown"),
        "interest": value, "baseline": baseline,
        "change": round(value - baseline, 2),
        "timestamp": raw["timestamp"], "source_url": raw["source_url"],
        "region": raw.get("region", "global"),
        "query": raw.get("query", asset),
        "interpretation": "attention_only_not_trade_intent",
        "score_adjustment": 0, "signal_created": False,
    }


def aggregate_attention(observations):
    grouped = {}
    for raw in observations or []:
        item = normalize_attention_observation(raw)
        if item is None:
            continue
        key = (item["asset"], item["provider"])
        grouped.setdefault(key, []).append(item)
    result = []
    for (asset, provider), items in sorted(grouped.items()):
        latest = sorted(items, key=lambda x: x["timestamp"])[-1]
        result.append({
            "asset": asset, "provider": provider, "latest": latest,
            "observations": len(items),
            "trend": "rising" if latest["change"] > 0 else
                     "falling" if latest["change"] < 0 else "flat",
            "caveat": "Search interest measures attention, not direction or executed flow.",
        })
    return result


def combined_attention_signal(observations):
    """Cross-provider agreement descriptor; never a directional trading signal."""
    groups = aggregate_attention(observations)
    by_asset = {}
    for item in groups:
        by_asset.setdefault(item["asset"], []).append(item)
    output = []
    for asset, items in sorted(by_asset.items()):
        rising = sum(x["trend"] == "rising" for x in items)
        falling = sum(x["trend"] == "falling" for x in items)
        output.append({
            "asset": asset, "providers": [x["provider"] for x in items],
            "rising_sources": rising, "falling_sources": falling,
            "attention_state": "broad_attention_rise" if rising > falling else
                               "broad_attention_fall" if falling > rising else "mixed_or_flat",
            "is_sentiment_direction": False, "score_adjustment": 0,
        })
    return output
