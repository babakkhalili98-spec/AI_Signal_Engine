"""Period-level signal quality and hypothetical capital scenarios.

Calculations use closed journal outcomes in R-multiples. They are analytical
scenarios, not account statements, fills, or promises of performance.
"""
from __future__ import annotations


def capital_scenarios(closed_signals, initial_capital=1000.0, risk_percent=2.0):
    initial = float(initial_capital)
    risk = float(risk_percent)
    if initial <= 0 or not 0 < risk <= 100:
        raise ValueError("initial_capital must be positive and risk_percent in (0, 100]")
    ordered = sorted(
        (item for item in closed_signals if item.get("realized_r_multiple") is not None),
        key=lambda item: item.get("updated_at") or "",
    )
    risk_fraction = risk / 100.0
    net_r = sum(float(item["realized_r_multiple"]) for item in ordered)
    fixed_net = initial * risk_fraction * net_r
    compounded = initial
    sequence = []
    for item in ordered:
        r_value = float(item["realized_r_multiple"])
        factor = 1.0 + risk_fraction * r_value
        if factor < 0:
            factor = 0.0
        compounded *= factor
        sequence.append({
            "signal_id": item.get("signal_id"),
            "r_multiple": r_value,
            "equity_after": round(compounded, 8),
        })
    return {
        "initial_capital": initial,
        "risk_percent_per_signal": risk,
        "closed_signals_used": len(ordered),
        "net_r": net_r,
        "fixed_risk": {
            "net_profit": fixed_net,
            "final_capital": initial + fixed_net,
            "method": "fixed initial capital risk; no compounding",
        },
        "compounded_risk": {
            "net_profit": compounded - initial,
            "final_capital": compounded,
            "method": "risk percentage applied to current equity sequentially",
        },
        "sequence": sequence,
        "excludes": ["open signals", "fees", "spread", "slippage", "funding", "taxes"],
        "hypothetical_only": True,
    }


def assess_period_performance(signals, *, initial_capital=1000.0,
                              risk_percent=2.0, minimum_score=70.0):
    values = list((signals or {}).values())
    closed = [item for item in values if item.get("realized_r_multiple") is not None]
    winners = [item for item in closed if float(item["realized_r_multiple"]) > 0]
    losers = [item for item in closed if float(item["realized_r_multiple"]) < 0]
    scored = []
    for item in values:
        evidence = item.get("evidence") or {}
        score = evidence.get("score_snapshot")
        if isinstance(score, dict):
            score = score.get("total", score.get("score"))
        try:
            score = float(score)
        except (TypeError, ValueError):
            continue
        scored.append((item, score))
    high_score = [item for item, score in scored if score >= minimum_score]
    high_score_winners = [
        item for item, score in scored
        if score >= minimum_score and item.get("realized_r_multiple") is not None
        and float(item["realized_r_multiple"]) > 0
    ]
    return {
        "signal_quality": {
            "issued": len(values),
            "closed": len(closed),
            "open": len(values) - len(closed),
            "winners": len(winners),
            "losers": len(losers),
            "breakeven": len(closed) - len(winners) - len(losers),
            "win_rate_percent": 100.0 * len(winners) / len(closed) if closed else None,
            "high_score_signals": len(high_score),
            "high_score_winners": len(high_score_winners),
            "minimum_score_threshold": minimum_score,
            "score_coverage": len(scored),
        },
        "capital_scenarios": capital_scenarios(
            closed, initial_capital=initial_capital, risk_percent=risk_percent
        ),
        "strengths": [
            {"dimension": key, "group": name, **stats}
            for key, groups in (
                ("market", _group(values, "market")),
                ("symbol", _group(values, "symbol")),
                ("direction", _group(values, "direction")),
                ("timeframe", _group(values, "timeframe")),
            )
            for name, stats in groups.items()
            if stats["closed"] >= 3 and stats["net_r"] > 0
        ],
        "weaknesses": [
            {"dimension": key, "group": name, **stats}
            for key, groups in (
                ("market", _group(values, "market")),
                ("symbol", _group(values, "symbol")),
                ("direction", _group(values, "direction")),
                ("timeframe", _group(values, "timeframe")),
            )
            for name, stats in groups.items()
            if stats["closed"] >= 3 and stats["net_r"] < 0
        ],
        "assessment_note": (
            "Strength/weakness groups require at least three closed signals; "
            "correlation is descriptive and does not prove causation."
        ),
    }


def _group(values, key):
    groups = {}
    for item in values:
        name = str(item.get(key) or "UNKNOWN")
        bucket = groups.setdefault(name, {"signals": 0, "closed": 0, "net_r": 0.0})
        bucket["signals"] += 1
        if item.get("realized_r_multiple") is not None:
            bucket["closed"] += 1
            bucket["net_r"] += float(item["realized_r_multiple"])
    return groups
