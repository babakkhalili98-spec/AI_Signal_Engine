from core.trade_cost_model import (
    DEFAULT_INITIAL_CAPITAL_USD, estimate_trade_costs, apply_costs_to_gross_pnl,
)


def test_thousand_dollar_baseline_and_provisional_round_trip_commission():
    assert DEFAULT_INITIAL_CAPITAL_USD == 1000.0
    costs = estimate_trade_costs(entry_notional_usd=1000, exit_notional_usd=1000)
    assert costs["commission_usd"] == 2.0
    assert costs["commission_rate_per_side"] == 0.001
    assert costs["complete_net_cost_available"] is False


def test_net_pnl_is_not_claimed_when_non_commission_costs_are_unknown():
    costs = estimate_trade_costs(entry_notional_usd=1000, exit_notional_usd=1000)
    result = apply_costs_to_gross_pnl(25, costs)
    assert result["net_pnl_usd"] is None
    assert result["net_pnl_status"] == "incomplete_cost_data"


def test_net_pnl_calculated_when_all_costs_are_supplied():
    costs = estimate_trade_costs(
        entry_notional_usd=1000, exit_notional_usd=1000,
        spread_cost_usd=1, slippage_cost_usd=0.5,
        funding_cost_usd=0.2, conversion_cost_usd=0.3,
    )
    result = apply_costs_to_gross_pnl(25, costs)
    assert result["net_pnl_usd"] == 21.0
    assert result["net_pnl_status"] == "complete"
