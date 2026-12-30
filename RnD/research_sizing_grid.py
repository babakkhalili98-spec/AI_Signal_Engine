"""Post-process a structural trade ledger. Research only; no exchange orders.

Assumes sequential positions and margin as a fraction of current equity.
Leverage scales notional and fees, not the underlying price path. This is NOT
an exchange liquidation model: maintenance margin, mark price and funding
are required to estimate liquidation. END_OF_DATA is marked separately.
"""
from math import isfinite
from RnD.research_risk_policy import MARGIN_FRACTIONS, LEVERAGES


def replay_sizing(trades, margin_fraction, leverage, *, initial=100000.0, fee_per_side=0.001):
    if margin_fraction not in MARGIN_FRACTIONS or leverage not in LEVERAGES:
        raise ValueError("outside research grid")
    if not isfinite(initial) or initial <= 0 or not 0 <= fee_per_side < 1:
        raise ValueError("invalid initial equity or fee")
    equity = peak = float(initial)
    profit = loss = fees = drawdown = 0.0
    wins = losses = flat = end_of_data = 0
    rows = []
    for t in trades:
        if equity <= 0:
            break
        entry, exit_price = float(t["entry_price"]), float(t["exit_price"])
        if not all(isfinite(x) and x > 0 for x in (entry, exit_price)):
            raise ValueError("invalid price")
        direction = t["direction"]
        if direction not in ("BUY", "SELL"):
            raise ValueError("invalid direction")
        notional = equity * margin_fraction * leverage
        gross = notional * ((exit_price-entry)/entry if direction == "BUY" else (entry-exit_price)/entry)
        fee = notional * fee_per_side * (1 + exit_price/entry)
        net = gross-fee
        before = equity
        equity += net
        profit += max(0, gross)
        loss += max(0, -gross)
        fees += fee
        wins += net > 0
        losses += net < 0
        flat += net == 0
        end_of_data += t.get("exit_reason") == "END_OF_DATA"
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak-equity)/peak)
        rows.append({"exit_time":t.get("exit_time"), "gross":gross, "fee":fee,
                     "net":net, "equity_before":before, "equity_after":equity,
                     "exit_reason":t.get("exit_reason")})
    n = len(rows)
    return {"margin_fraction":margin_fraction, "leverage":leverage, "initial":initial,
            "final":equity, "gross_profit":profit, "gross_loss":loss, "fees":fees,
            "net_pnl":equity-initial, "compound_pct":100*(equity/initial-1),
            "max_drawdown_pct":100*drawdown, "trades":n, "wins":wins, "losses":losses,
            "flat":flat, "win_pct":100*wins/n if n else 0, "loss_pct":100*losses/n if n else 0,
            "end_of_data":end_of_data, "liquidation": "NOT_MODELLED",
            "funding": "NOT_MODELLED", "ledger":rows}


def sizing_grid(trades, *, initial=100000.0, fee_per_side=0.001):
    """42 scenarios; caller supplies a single non-overlapping ledger in time order."""
    trades = list(trades)
    return [replay_sizing(trades, m, l, initial=initial, fee_per_side=fee_per_side)
            for m in MARGIN_FRACTIONS for l in LEVERAGES]


def yearly_sizing(trades, *, initial=100000.0, fee_per_side=0.001, years=None):
    """Cumulative calendar-year reports; each scenario starts with the same equity.
    Closed trades are attributed to their UTC exit year. Drawdown is realized only.
    """
    trades = list(trades)
    years = sorted(set(years) if years is not None else {int(t["exit_time"][:4]) for t in trades})
    results = []
    for margin in MARGIN_FRACTIONS:
        for leverage in LEVERAGES:
            periods = {}
            for year in years:
                selected = [t for t in trades if int(t["exit_time"][:4]) <= year]
                result = replay_sizing(selected, margin, leverage, initial=initial,
                                       fee_per_side=fee_per_side)
                result.pop("ledger", None)
                periods[str(year)] = result
            results.append({"margin_fraction": margin, "leverage": leverage,
                            "cumulative_by_exit_year": periods})
    return results
