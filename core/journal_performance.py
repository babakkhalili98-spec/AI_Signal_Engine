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
    fixed_peak = initial
    compounded_peak = initial
    fixed_max_drawdown_usd = compounded_max_drawdown_usd = 0.0
    fixed_max_drawdown_pct = compounded_max_drawdown_pct = 0.0
    sequence = []
    for item in ordered:
        risk_cash = item.get("risk_amount_usd")
        r_multiple = float(item["realized_r_multiple"])
        gross_pnl = r_multiple * float(risk_cash) if risk_cash is not None else None
        if gross_pnl is not None:
            fixed_equity += gross_pnl
            compounded_pnl = gross_pnl * (compounded_equity / initial)
            compounded_equity += compounded_pnl
            fixed_peak = max(fixed_peak, fixed_equity)
            compounded_peak = max(compounded_peak, compounded_equity)
            fixed_dd = max(0.0, fixed_peak - fixed_equity)
            compounded_dd = max(0.0, compounded_peak - compounded_equity)
            fixed_max_drawdown_usd = max(fixed_max_drawdown_usd, fixed_dd)
            compounded_max_drawdown_usd = max(compounded_max_drawdown_usd, compounded_dd)
            fixed_max_drawdown_pct = max(fixed_max_drawdown_pct, fixed_dd / fixed_peak * 100.0 if fixed_peak else 0.0)
            compounded_max_drawdown_pct = max(compounded_max_drawdown_pct, compounded_dd / compounded_peak * 100.0 if compounded_peak else 0.0)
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
            "fixed_drawdown_usd": round(max(0.0, fixed_peak - fixed_equity), 8) if complete else None,
            "compounded_drawdown_usd": round(max(0.0, compounded_peak - compounded_equity), 8) if complete else None,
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
        "drawdown": {
            "fixed_gross_maximum_drawdown_usd": fixed_max_drawdown_usd if complete else None,
            "fixed_gross_maximum_drawdown_percent": fixed_max_drawdown_pct if complete else None,
            "compounded_gross_maximum_drawdown_usd": compounded_max_drawdown_usd if complete else None,
            "compounded_gross_maximum_drawdown_percent": compounded_max_drawdown_pct if complete else None,
            "method": "peak-to-trough equity drawdown; initial capital is the first equity peak; costs excluded",
        },
        "sequence": sequence,
        "cost_status": "NOT_DEDUCTED",
        "cost_note": "Gross results only: commission and other transaction costs were not calculated or deducted.",
        "excludes": ["commission", "spread", "slippage", "funding", "conversion", "taxes"],
        "hypothetical_only": True,
    }


def assess_period_performance(signals, *, initial_capital=1000.0, minimum_score=70.0):
    values = list((signals or {}).values())
    invalid_states = {"INVALID", "INVALIDATED", "UNSUPPORTED", "DATA_INVALID", "REJECTED_AS_INVALID"}
    expired_states = {"EXPIRED", "CANCELLED", "CANCELED"}
    def state(item):
        return str(item.get("outcome") or item.get("status") or "PENDING").upper()
    invalid = [item for item in values if state(item) in invalid_states]
    expired = [item for item in values if state(item) in expired_states]
    closed = [item for item in values if item.get("realized_r_multiple") is not None and state(item) not in invalid_states and state(item) not in expired_states]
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
            "issued": len(values), "closed": len(closed),
            "open": len(values) - len(closed) - len(invalid) - len(expired),
            "invalid": len(invalid), "expired_or_cancelled": len(expired),
            "winners": len(winners), "losers": len(losers),
            "breakeven": len(closed) - len(winners) - len(losers),
            "win_rate_percent": 100.0 * len(winners) / len(closed) if closed else None,
            "loss_rate_percent": 100.0 * len(losers) / len(closed) if closed else None,
            "breakeven_rate_percent": 100.0 * (len(closed)-len(winners)-len(losers)) / len(closed) if closed else None,
            "invalid_rate_percent_of_issued": 100.0 * len(invalid) / len(values) if values else None,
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
        if item.get("realized_r_multiple") is not None and str(item.get("outcome") or item.get("status") or "").upper() not in {"INVALID", "INVALIDATED", "UNSUPPORTED", "DATA_INVALID", "REJECTED_AS_INVALID", "EXPIRED", "CANCELLED", "CANCELED"}:
            bucket["closed"] += 1
            bucket["net_r"] += float(item["realized_r_multiple"])
    return groups



def calendar_period_reports(signals, *, as_of=None, initial_capital=1000.0, minimum_score=70.0):
    """Build UTC calendar-period cohorts without changing signal outcomes.

    A signal belongs to a cohort by its issue/creation timestamp, not its close
    timestamp. Supported periods are day, ISO week, month, quarter, half-year,
    and year. P&L remains gross-only and unavailable when recorded stop-risk is
    missing. This is a reporting primitive, not a backtest runner.
    """
    from datetime import date, datetime, timezone

    def parse_day(value):
        if not value:
            return None
        try:
            if isinstance(value, datetime):
                stamp = value
            else:
                stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            return stamp.astimezone(timezone.utc).date()
        except (TypeError, ValueError, OverflowError):
            return None

    def keys(day):
        iso_year, iso_week, _ = day.isocalendar()
        quarter = (day.month - 1) // 3 + 1
        half = 1 if day.month <= 6 else 2
        return {
            "daily": day.isoformat(),
            "weekly": f"{iso_year}-W{iso_week:02d}",
            "monthly": f"{day.year}-{day.month:02d}",
            "quarterly": f"{day.year}-Q{quarter}",
            "semiannual": f"{day.year}-H{half}",
            "annual": str(day.year),
        }

    source = list(signals.values()) if isinstance(signals, dict) else list(signals or [])
    result = {name: {} for name in
              ("daily", "weekly", "monthly", "quarterly", "semiannual", "annual")}
    invalid_timestamp = []
    for item in source:
        day = parse_day(item.get("created_at") or item.get("issued_at") or item.get("timestamp"))
        if day is None:
            invalid_timestamp.append(item.get("signal_id"))
            continue
        for period, label in keys(day).items():
            result[period].setdefault(label, []).append(item)

    reports = {}
    for period, cohorts in result.items():
        reports[period] = {}
        for label, rows in sorted(cohorts.items()):
            keyed_rows = {
                str(item.get("signal_id") or f"row-{index}"): item
                for index, item in enumerate(rows)
            }
            performance = assess_period_performance(
                keyed_rows, initial_capital=initial_capital, minimum_score=minimum_score
            )
            reports[period][label] = {
                "cohort_basis": "signal_issue_timestamp_utc",
                "signal_count": len(rows),
                "performance": performance,
                "cost_scenarios": {
                    "base_gross_no_costs": {
                        "status": "AVAILABLE_IF_POSITION_SIZING_RECORDED",
                        "costs_deducted": [],
                    },
                    "net_scenarios": {
                        "status": "NOT_IMPLEMENTED",
                        "reason": "No verified fee/spread/slippage/funding inputs were supplied to this reporting primitive.",
                    },
                },
            }
    return {
        "timezone": "UTC",
        "periods": reports,
        "signals_excluded_for_invalid_timestamp": invalid_timestamp,
        "initial_capital_usd": float(initial_capital),
        "minimum_analytical_score": float(minimum_score),
        "notes": [
            "Cohorts use issue time, not close time.",
            "Gross and compounded gross are separate; transaction costs are not deducted.",
            "Net cost scenarios are not fabricated; implement them only with explicit source/venue assumptions.",
            "Analytical score is not win probability.",
        ],
    }
