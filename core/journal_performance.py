"""Period-level signal quality and stop-based capital scenarios."""
from __future__ import annotations


def capital_scenarios(signals, initial_capital=1000.0):
    """Report gross fixed-size and illustrative compounded outcomes.

    Commission, spread, slippage, funding, conversion and taxes are excluded.
    Compounding scales each recorded stop-risk amount by current equity /
    initial capital; this is an explicit proportional-sizing scenario, not
    evidence of an actual account return.
    """
    initial = float(initial_capital)
    if initial <= 0:
        raise ValueError("initial_capital must be positive")
    ordered = sorted(
        (item for item in signals if item.get("realized_r_multiple") is not None),
        key=lambda item: item.get("updated_at") or "",
    )
    gross_r = sum(float(item["realized_r_multiple"]) for item in ordered)
    missing = [item.get("signal_id") for item in ordered
               if item.get("risk_amount_usd") is None]
    complete = not missing
    fixed_gross_profit = sum(
        float(item["realized_r_multiple"]) * float(item["risk_amount_usd"])
        for item in ordered
    ) if complete else None
    fixed_equity = initial
    compounded_equity = initial
    sequence = []
    for item in ordered:
        risk_cash = item.get("risk_amount_usd")
        r_multiple = float(item["realized_r_multiple"])
        gross_pnl = r_multiple * float(risk_cash) if risk_cash is not None else None
        if gross_pnl is not None:
            fixed_equity += gross_pnl
            compounded_pnl = gross_pnl * (compounded_equity / initial)
            compounded_equity += compounded_pnl
        else:
            compounded_pnl = None
        sequence.append({
            "signal_id": item.get("signal_id"),
            "r_multiple": r_multiple,
            "risk_amount_usd": risk_cash,
            "gross_pnl_usd": gross_pnl,
            "fixed_equity_after": round(fixed_equity, 8) if complete else None,
            "compounded_gross_pnl_usd": compounded_pnl,
            "compounded_equity_after": round(compounded_equity, 8) if complete else None,
        })
    fixed_compounded_profit = compounded_equity - initial if complete else None
    return {
        "initial_capital": initial,
        "risk_model": "actual_signal_stop_and_recorded_position_size",
        "signals_used": len(ordered),
        "gross_r": gross_r,
        "dollar_pnl_available": complete,
        "missing_position_sizing_signal_ids": missing,
        "gross_profit": {
            "gross_profit_usd": fixed_gross_profit,
            "final_capital_usd": initial + fixed_gross_profit if complete else None,
            "method": "sum of realized R multiplied by each signal's recorded USD stop-risk",
        },
        "compounded_gross_profit": {
            "gross_profit_usd": fixed_compounded_profit,
            "final_capital_usd": compounded_equity if complete else None,
            "method": "each recorded stop-risk scales proportionally with current equity / initial capital",
            "assumption": "illustrative proportional-sizing scenario; not actual account performance",
        },
        # Backward-compatible aliases; values are gross, not net of costs.
        "fixed_position_sizing": {
            "net_profit": fixed_gross_profit,
            "final_capital": initial + fixed_gross_profit if complete else None,
            "method": "gross P&L: sum of each signal's R multiplied by recorded USD risk",
        },
        "compounded_capital": {
            "net_profit": fixed_compounded_profit,
            "final_capital": compounded_equity if complete else None,
            "method": "gross proportional compounding; transaction costs excluded",
        },
        "sequence": sequence,
        "cost_status": "NOT_DEDUCTED",
        "cost_note": "Gross results only: commission and other transaction costs were not calculated or deducted.",
        "excludes": ["commission", "spread", "slippage", "funding", "conversion", "taxes"],
        "hypothetical_only": True,
    }


def assess_period_performance(signals, *, initial_capital=1000.0, minimum_score=70.0):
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
    dimensions = ("market", "symbol", "direction", "timeframe")
    strengths, weaknesses = [], []
    for dimension in dimensions:
        for name, stats in _group(values, dimension).items():
            record = {"dimension": dimension, "group": name, **stats}
            if stats["closed"] >= 3 and stats["net_r"] > 0:
                strengths.append(record)
            elif stats["closed"] >= 3 and stats["net_r"] < 0:
                weaknesses.append(record)
    return {
        "signal_quality": {
            "issued": len(values), "closed": len(closed), "open": len(values) - len(closed),
            "winners": len(winners), "losers": len(losers),
            "breakeven": len(closed) - len(winners) - len(losers),
            "win_rate_percent": 100.0 * len(winners) / len(closed) if closed else None,
            "high_score_signals": len(high_score), "high_score_winners": len(high_score_winners),
            "minimum_score_threshold": minimum_score, "score_coverage": len(scored),
        },
        "capital_scenarios": capital_scenarios(closed, initial_capital=initial_capital),
        "strengths": strengths, "weaknesses": weaknesses,
        "assessment_note": (
            "Strength/weakness groups require at least three closed signals; "
            "dollar P&L requires actual per-signal position sizing and stop distance."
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
