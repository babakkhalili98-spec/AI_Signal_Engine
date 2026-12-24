"""Transparent market sentiment inputs and public crypto Fear & Greed retrieval.

Only Crypto Fear & Greed is treated as an externally published index. Other
markets receive a transparent composite only when all required inputs exist.
"""
from __future__ import annotations

from datetime import datetime, timezone
from statistics import mean


# Publicly named benchmarks/proxies; none is a universal fear-greed index.
MARKET_SENTIMENT_REFERENCES = {
    "crypto": {"name": "Alternative.me Crypto Fear & Greed",
               "kind": "published_sentiment_index",
               "url": "https://alternative.me/crypto/fear-and-greed-index/"},
    "stocks": {"name": "CNN Business Fear & Greed",
               "kind": "published_equity_sentiment_index",
               "url": "https://www.cnn.com/markets/fear-and-greed"},
    "sp500": {"name": "Cboe VIX", "kind": "implied_volatility_proxy",
              "url": "https://www.cboe.com/tradable-products/vix"},
    "nasdaq100": {"name": "Cboe VXN", "kind": "implied_volatility_proxy",
                  "url": "https://www.cboe.com/us/indices/"},
    "dow": {"name": "Cboe VXD", "kind": "implied_volatility_proxy",
            "url": "https://www.cboe.com/us/indices/"},
    "gold": {"name": "Cboe GVZ", "kind": "implied_volatility_proxy",
             "url": "https://www.cboe.com/us/indices/benchmark_indices/"},
    "oil": {"name": "Cboe OVX", "kind": "implied_volatility_proxy",
            "url": "https://www.cboe.com/us/indices/benchmark_indices/"},
    "fx_eur": {"name": "Cboe EVZ EuroCurrency Volatility",
               "kind": "implied_volatility_proxy",
               "url": "https://www.cboe.com/us/indices/benchmark_indices/"},
    "silver": {"name": "Cboe VXSLV", "kind": "implied_volatility_proxy",
               "url": "https://www.cboe.com/us/indices/benchmark_indices/"},
}


def classify_fear_greed(value):
    value = max(0, min(100, float(value)))
    if value <= 24:
        return "ترس شدید"
    if value <= 44:
        return "ترس"
    if value <= 55:
        return "خنثی"
    if value <= 75:
        return "طمع"
    return "طمع شدید"


def build_composite_sentiment(market, components, *, weights=None, source="internal_composite"):
    """Build a 0-100 proxy; missing components are not silently imputed."""
    if not isinstance(components, dict) or not components:
        return {"market": market, "available": False, "reason": "no_components"}
    weights = weights or {key: 1.0 for key in components}
    usable = []
    for key, value in components.items():
        if key not in weights:
            continue
        try:
            number, weight = float(value), float(weights[key])
        except (TypeError, ValueError):
            continue
        if not 0 <= number <= 100 or weight <= 0:
            continue
        usable.append((number, weight, key))
    if len(usable) < 2:
        return {"market": market, "available": False,
                "reason": "at_least_two_valid_components_required"}
    total_weight = sum(item[1] for item in usable)
    score = sum(value * weight for value, weight, _ in usable) / total_weight
    return {"market": market, "available": True, "score": round(score, 2),
            "label": classify_fear_greed(score), "source": source,
            "components": {key: value for value, _, key in usable},
            "as_of": datetime.now(timezone.utc).isoformat(),
            "is_official_index": False}


def fetch_crypto_fear_greed(timeout=10):
    """Fetch Alternative.me public endpoint; returns None on any source failure."""
    try:
        import requests
        response = requests.get("https://api.alternative.me/fng/?limit=1&format=json",
                                timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        item = payload["data"][0]
        value = int(item["value"])
        return {"market": "crypto", "available": True, "score": value,
                "label": item.get("value_classification") or classify_fear_greed(value),
                "source": "Alternative.me Fear & Greed Index",
                "source_url": "https://alternative.me/crypto/fear-and-greed-index/",
                "timestamp": item.get("timestamp"),
                "is_official_index": True}
    except Exception as exc:
        return {"market": "crypto", "available": False,
                "reason": "source_unavailable", "detail": str(exc)}
