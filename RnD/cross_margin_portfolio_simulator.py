"""Research-only concurrent cross-margin replay (no liquidation model, no orders).

Positions share one account equity balance. Each new position reserves a configured
fraction of current equity as isolated bookkeeping margin; leverage determines
notional. Open positions are marked to market together. No forced minimum number
of positions: zero through max_concurrent_positions are allowed.
"""
from __future__ import annotations
from math import isfinite
from RnD.research_risk_policy import derive_structural_exit, MARGIN_FRACTIONS, LEVERAGES


def simulate_cross_portfolio(frame, signals, *, initial_equity=100_000.0,
        margin_fraction=0.05, leverage=5, max_concurrent_positions=None,
        lookback=120, buffer_atr=0.10, exit_method="SWING",
        fee_per_side=0.001):
    import pandas as pd
    if margin_fraction not in MARGIN_FRACTIONS or leverage not in LEVERAGES:
        raise ValueError("margin/leverage outside approved research grid")
    if max_concurrent_positions is not None and (not isinstance(max_concurrent_positions, int) or max_concurrent_positions < 1):
        raise ValueError("max_concurrent_positions must be None (unlimited) or a positive integer")
    if not isfinite(float(initial_equity)) or initial_equity <= 0:
        raise ValueError("initial_equity must be positive and finite")
    if not 0 <= fee_per_side < 1:
        raise ValueError("invalid fee_per_side")
    required={"timestamp","open","high","low","close"}
    if not required.issubset(frame.columns):
        raise ValueError("frame missing OHLC columns")
    data=frame.sort_values("timestamp",kind="stable").reset_index(drop=True)
    if data.timestamp.duplicated().any():
        raise ValueError("duplicate candle timestamps")
    pending={}
    for s in signals:
        i=int(s["index"])
        if 0 <= i < len(data)-1 and str(s["direction"]).upper() in ("BUY","SELL"):
            pending.setdefault(i+1,[]).append(str(s["direction"]).upper())
    balance=float(initial_equity)
    open_positions=[]
    trades=[]
    rejected=[]
    peak=float(initial_equity)
    max_dd=0.0
    max_open=0
    used_margin_peak=0.0
    for i in range(len(data)):
        bar=data.iloc[i]
        # Process exits against this candle. If both barriers are touched, SL wins.
        survivors=[]
        for p in open_positions:
            d=p["direction"]
            sl_hit=float(bar.low)<=p["sl"] if d=="BUY" else float(bar.high)>=p["sl"]
            tp_hit=float(bar.high)>=p["tp"] if d=="BUY" else float(bar.low)<=p["tp"]
            if sl_hit or tp_hit:
                px=p["sl"] if sl_hit else p["tp"]
                gross=p["notional"]*((px-p["entry"])/p["entry"] if d=="BUY" else (p["entry"]-px)/p["entry"])
                exit_fee=p["notional"]*(px/p["entry"])*fee_per_side
                net=gross-exit_fee
                balance += net
                trades.append({**p,"exit_index":i,"exit_time":bar.timestamp,
                    "exit_price":px,"gross_pnl":gross,"exit_fee":exit_fee,
                    "net_pnl":net,"exit_reason":"SL" if sl_hit else "TP",
                    "ambiguous_intrabar":bool(sl_hit and tp_hit)})
            else:
                survivors.append(p)
        open_positions=survivors
        # Enter at this candle's open, using only candles strictly before it.
        for direction in pending.get(i,[]):
            if max_concurrent_positions is not None and len(open_positions)>=max_concurrent_positions:
                rejected.append({"index":i,"reason":"MAX_CONCURRENT_POSITIONS"}); continue
            entry=float(bar.open)
            history=data.iloc[max(0,i-lookback):i].to_dict("records")
            levels=derive_structural_exit(history,entry,direction,lookback=lookback,
                                           buffer_atr=buffer_atr,method=exit_method)
            if levels is None:
                rejected.append({"index":i,"reason":"NO_VALID_STRUCTURAL_EXIT"}); continue
            # Shared cross-account equity includes unrealized PnL on all open positions.
            unrealized=0.0
            mark=float(bar.open)
            for q in open_positions:
                rr=(mark-q["entry"])/q["entry"] if q["direction"]=="BUY" else (q["entry"]-mark)/q["entry"]
                unrealized += q["notional"]*rr
            account_equity=max(0.0,balance+unrealized)
            margin=account_equity*margin_fraction
            notional=margin*leverage
            entry_fee=notional*fee_per_side
            balance -= entry_fee
            open_positions.append({"signal_index":i-1,"entry_index":i,
                "entry_time":bar.timestamp,"direction":direction,"entry":entry,
                "sl":levels["sl"],"tp":levels["tp"],"rr":levels["rr"],
                "margin":margin,"margin_fraction":margin_fraction,
                "leverage":leverage,"notional":notional,"entry_fee":entry_fee})
        # Newly opened positions must also be checked against their entry bar.
        survivors=[]
        for p in open_positions:
            if p["entry_index"] != i:
                survivors.append(p); continue
            d=p["direction"]
            sl_hit=float(bar.low)<=p["sl"] if d=="BUY" else float(bar.high)>=p["sl"]
            tp_hit=float(bar.high)>=p["tp"] if d=="BUY" else float(bar.low)<=p["tp"]
            if not (sl_hit or tp_hit):
                survivors.append(p); continue
            px=p["sl"] if sl_hit else p["tp"]
            gross=p["notional"]*((px-p["entry"])/p["entry"] if d=="BUY" else (p["entry"]-px)/p["entry"])
            fee=p["notional"]*(px/p["entry"])*fee_per_side
            balance+=gross-fee
            trades.append({**p,"exit_index":i,"exit_time":bar.timestamp,"exit_price":px,
                "gross_pnl":gross,"exit_fee":fee,"net_pnl":gross-fee,
                "exit_reason":"SL" if sl_hit else "TP","ambiguous_intrabar":bool(sl_hit and tp_hit)})
        open_positions=survivors
        max_open=max(max_open,len(open_positions))
        used=sum(p["margin"] for p in open_positions)
        used_margin_peak=max(used_margin_peak,used)
        # Mark-to-market drawdown on shared cross equity.
        close=float(bar.close)
        floating=sum(p["notional"]*((close-p["entry"])/p["entry"] if p["direction"]=="BUY" else (p["entry"]-close)/p["entry"]) for p in open_positions)
        marked=balance+floating
        peak=max(peak,marked)
        if peak>0: max_dd=max(max_dd,(peak-marked)/peak)
    # Positions still open are censored; do not fabricate a TP/SL exit.
    # Report mark-to-market equity separately from realized PnL.
    open_at_end=list(open_positions)
    last=float(data.iloc[-1].close)
    unrealized_end=sum(p["notional"]*((last-p["entry"])/p["entry"] if p["direction"]=="BUY" else (p["entry"]-last)/p["entry"]) for p in open_positions)
    wins=sum(t["net_pnl"]>0 for t in trades)
    losses=sum(t["net_pnl"]<0 for t in trades)
    gross_profit=sum(max(0,t["gross_pnl"]) for t in trades)
    gross_loss=sum(max(0,-t["gross_pnl"]) for t in trades)
    fees=sum(t["entry_fee"]+t["exit_fee"] for t in trades)
    return {"status":"DONE","initial_equity":initial_equity,"final_equity":balance,"open_at_end":open_at_end,"unrealized_pnl_at_end":unrealized_end,
        "net_pnl":balance-initial_equity,"return_pct":100*(balance/initial_equity-1),
        "max_drawdown_pct":100*max_dd,"trades":trades,"rejected":rejected,
        "trade_count":len(trades),"wins":wins,"losses":losses,
        "win_pct":100*wins/len(trades) if trades else 0,
        "gross_profit":gross_profit,"gross_loss":gross_loss,"fees":fees,
        "margin_fraction":margin_fraction,"leverage":leverage,
        "max_concurrent_positions":max_concurrent_positions,
        "overlap_policy":"UNLIMITED_UNLESS_EXPLICIT_CAP",
        "observed_max_open_positions":max_open,"peak_used_margin":used_margin_peak,
        "margin_model":"SHARED_CROSS_EQUITY_APPROXIMATION",
        "liquidation":"NOT_MODELLED","funding":"NOT_MODELLED",
        "same_candle_rule":"STOP_FIRST","research_only":True}
