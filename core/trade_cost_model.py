"""Transparent provisional transaction-cost estimates for journal scenarios.

The default 0.10% per-side commission is an illustrative placeholder, not a
claim about any venue's actual fee schedule. Actual venue fees override it.
"""
from __future__ import annotations

DEFAULT_INITIAL_CAPITAL_USD = 1000.0
DEFAULT_COMMISSION_RATE_PER_SIDE = 0.001  # 0.10% of notional per side


def estimate_trade_costs(
    *,
    entry_notional_usd: float,
    exit_notional_usd: float,
    commission_rate_per_side: float = DEFAULT_COMMISSION_RATE_PER_SIDE,
    spread_cost_usd: float | None = None,
    slippage_cost_usd: float | None = None,
    funding_cost_usd: float | None = None,
    conversion_cost_usd: float | None = None,
) -> dict:
    """Estimate known costs; leave unprovided cost components explicitly unknown."""
    notionals = (float(entry_notional_usd), float(exit_notional_usd))
    rate = float(commission_rate_per_side)
    if any(value < 0 for value in notionals) or rate < 0:
        raise ValueError("Notionals and commission rate must be non-negative")
    commission = sum(notionals) * rate
    supplied = {
        "spread": spread_cost_usd,
        "slippage": slippage_cost_usd,
        "funding": funding_cost_usd,
        "conversion": conversion_cost_usd,
    }
    for name, value in supplied.items():
        if value is not None and float(value) < 0:
            raise ValueError(f"{name} cost must be non-negative")
    known_other = sum(float(v) for v in supplied.values() if v is not None)
    unknown = [name for name, value in supplied.items() if value is None]
    return {
        "commission_usd": commission,
        "commission_rate_per_side": rate,
        "commission_assumption": "provisional_illustrative_not_venue_verified",
        "other_costs_usd": {name: value for name, value in supplied.items()},
        "known_total_costs_usd": commission + known_other,
        "unknown_cost_components": unknown,
        "complete_net_cost_available": not unknown,
    }


def apply_costs_to_gross_pnl(gross_pnl_usd: float, cost_estimate: dict) -> dict:
    """Only publish net P&L when every required cost component is known."""
    known_costs = float(cost_estimate["known_total_costs_usd"])
    complete = bool(cost_estimate["complete_net_cost_available"])
    return {
        "gross_pnl_usd": float(gross_pnl_usd),
        "known_costs_usd": known_costs,
        "net_pnl_usd": float(gross_pnl_usd) - known_costs if complete else None,
        "net_pnl_status": "complete" if complete else "incomplete_cost_data",
        "unknown_cost_components": list(cost_estimate["unknown_cost_components"]),
    }
