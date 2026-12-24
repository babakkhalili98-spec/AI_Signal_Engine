"""Morning cross-asset watchlist; candidates are research-only, never signals."""
from __future__ import annotations

MARKET_GROUPS = ("crypto", "forex", "stocks", "indices", "energy", "precious_metals")


def rank_watch_candidates(observations, *, min_score=0.0, limit=30):
    """Rank supplied candidates by transparent readiness evidence.

    Expected optional numeric fields: relative_volume, volatility_percentile,
    momentum_abs, liquidity_score, data_quality. No missing value is imputed.
    """
    ranked = []
    for item in observations or []:
        if not isinstance(item, dict) or item.get("market") not in MARKET_GROUPS:
            continue
        required = ("symbol", "as_of")
        if not all(item.get(key) for key in required):
            continue
        metrics = {}
        for key in ("relative_volume", "volatility_percentile", "momentum_abs",
                    "liquidity_score", "data_quality"):
            try:
                value = float(item[key])
            except (KeyError, TypeError, ValueError):
                continue
            if value == value and abs(value) != float("inf"):
                metrics[key] = value
        if not metrics:
            continue
        # Ranking is for attention only; explicitly not a directional score.
        components = []
        if "relative_volume" in metrics:
            components.append(min(max(metrics["relative_volume"] / 3.0, 0), 1) * 25)
        if "volatility_percentile" in metrics:
            components.append(min(max(metrics["volatility_percentile"] / 100, 0), 1) * 20)
        if "momentum_abs" in metrics:
            components.append(min(max(metrics["momentum_abs"], 0), 1) * 15)
        if "liquidity_score" in metrics:
            components.append(min(max(metrics["liquidity_score"], 0), 1) * 20)
        if "data_quality" in metrics:
            components.append(min(max(metrics["data_quality"], 0), 1) * 20)
        score = round(sum(components) / len(components) * len(MARKET_GROUPS) / len(MARKET_GROUPS), 2)
        if score < min_score:
            continue
        ranked.append({
            "symbol": str(item["symbol"]).upper(), "market": item["market"],
            "as_of": item["as_of"], "watch_score": score,
            "metrics": metrics, "status": "WATCH_ONLY",
            "signal_created": False, "trade_required": False,
            "reason": "Research candidate; requires full analysis and independent confirmation.",
        })
    return sorted(ranked, key=lambda x: x["watch_score"], reverse=True)[:max(0, int(limit))]
