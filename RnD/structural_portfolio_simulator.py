"""Causal OHLCV portfolio replay with structural SL/TP. Research only; no orders."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from RnD.research_risk_policy import derive_structural_exit
from RnD.research_returns import summarize
from RnD.timestamp_contract import utc_iso


def _utc(value):
    return utc_iso(value)

def simulate_portfolio(frame, signals, *, initial_equity=100_000.0,
                       lookback=120, buffer_atr=0.10, exit_method="SWING", fee_per_side=0.0,
                       finer_candles=None, bar_seconds=None, finer_seconds=None):
    """Signals are confirmed indicator-alignment bars. Entry waits for a retest of
    the signal candle's body zone and a directional confirmation candle. The
    confirmation candle close is the entry; no next-open shortcut is used.
    Structural levels use only completed candles before that entry.
    """
    import pandas as pd
    if initial_equity <= 0 or not isfinite(float(initial_equity)):
        raise ValueError("initial_equity must be positive and finite")
    required = {"timestamp", "open", "high", "low", "close"}
    if not required.issubset(frame.columns):
        raise ValueError("frame missing required OHLCV columns")
    data = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if data["timestamp"].duplicated().any():
        raise ValueError("duplicate candle timestamps")
    if not isfinite(float(fee_per_side)) or not 0 <= fee_per_side < 1:
        raise ValueError("invalid fee_per_side")
    finer = None
    if finer_candles is not None:
        if not bar_seconds or not finer_seconds or not 0 < finer_seconds < bar_seconds or bar_seconds % finer_seconds:
            raise ValueError("valid divisible timeframe durations required")
        finer = finer_candles.sort_values("timestamp").reset_index(drop=True)
        if finer["timestamp"].duplicated().any(): raise ValueError("duplicate finer timestamps")
    equity = float(initial_equity)
    trades, rejected = [], []
    ordered = sorted(signals, key=lambda x: int(x["index"]))
    open_at_end = []
    for signal in ordered:
        i, direction = int(signal["index"]), str(signal["direction"]).upper()
        if direction not in ("BUY", "SELL") or i < 0 or i + 1 >= len(data):
            rejected.append({"index": i, "reason": "INVALID_SIGNAL_OR_NO_ENTRY_BAR"}); continue
        search_start = i + 1
        signal_candle = data.iloc[i]
        zone_low = min(float(signal_candle["open"]), float(signal_candle["close"]))
        zone_high = max(float(signal_candle["open"]), float(signal_candle["close"]))
        entry_i, entry = None, None
        # Wait up to 12 bars for a genuine body-zone retest followed by a
        # directional close. No forced entry if price never retests.
        for candidate_i in range(search_start, min(len(data), i + 13)):
            candle = data.iloc[candidate_i]
            touched = float(candle["low"]) <= zone_high and float(candle["high"]) >= zone_low
            confirmed = ((float(candle["close"]) > float(candle["open"]) and float(candle["close"]) > zone_high)
                         if direction == "BUY"
                         else (float(candle["close"]) < float(candle["open"]) and float(candle["close"]) < zone_low))
            if touched and confirmed:
                entry_i = candidate_i
                entry = float(candle["close"])
                break
        if entry_i is None:
            rejected.append({"index": i, "reason": "NO_RETEST_PRICE_ACTION_CONFIRMATION"}); continue
        levels = derive_structural_exit(
            data.iloc[max(0, entry_i-lookback):entry_i].to_dict("records"),
            entry, direction, lookback=lookback, buffer_atr=buffer_atr, method=exit_method
        )
        if levels is None:
            rejected.append({"index": i, "reason": "NO_VALID_STRUCTURAL_EXIT"}); continue
        exit_i, exit_price, exit_reason, ambiguous = None, None, None, False
        for j in range(entry_i + 1, len(data)):
            candle = data.iloc[j]
            hit_sl = float(candle["low"]) <= levels["sl"] if direction == "BUY" else float(candle["high"]) >= levels["sl"]
            hit_tp = float(candle["high"]) >= levels["tp"] if direction == "BUY" else float(candle["low"]) <= levels["tp"]
            if hit_sl:
                exit_i, exit_price, exit_reason = j, levels["sl"], "SL"
                ambiguous = bool(hit_tp)
                if hit_tp and finer is not None:
                    # Numeric UTC seconds or milliseconds; require complete coverage.
                    ts = float(candle["timestamp"])
                    scale = 1000 if ts > 100_000_000_000 else 1
                    sub = finer[(finer["timestamp"] >= ts) & (finer["timestamp"] < ts + bar_seconds*scale)]
                    expected = [ts + k*finer_seconds*scale for k in range(bar_seconds//finer_seconds)]
                    if list(sub["timestamp"]) == expected:
                        for _, small in sub.iterrows():
                            sl_hit = float(small["low"]) <= levels["sl"] if direction == "BUY" else float(small["high"]) >= levels["sl"]
                            tp_hit = float(small["high"]) >= levels["tp"] if direction == "BUY" else float(small["low"]) <= levels["tp"]
                            if sl_hit or tp_hit:
                                ambiguous = bool(sl_hit and tp_hit)
                                exit_reason = "SL" if sl_hit else "TP"
                                exit_price = levels["sl"] if sl_hit else levels["tp"]
                                break
                break
            if hit_tp:
                exit_i, exit_price, exit_reason = j, levels["tp"], "TP"
                break
        if exit_i is None:
            open_at_end.append({"signal_index": i, "entry_index": entry_i,
                "signal_time": _utc(data.iloc[i]["timestamp"]), "entry_time": _utc(data.iloc[entry_i]["timestamp"]),
                "direction": direction, "entry_price": entry,
                "sl": levels["sl"], "tp": levels["tp"], "rr": levels["rr"],
                "status": "OPEN_AT_END_OF_DATA", "last_timestamp": _utc(data.iloc[-1]["timestamp"]),
                "last_close": float(data.iloc[-1]["close"])})
            continue
        signed_return = (exit_price-entry)/entry if direction=="BUY" else (entry-exit_price)/entry
        # Fee charged on entry and exit notional (price changes on exit).
        fee_fraction = fee_per_side * (1 + exit_price / entry)
        net_return = signed_return - fee_fraction
        before = float(initial_equity)
        pnl = before * net_return
        equity += pnl
        trades.append({
            "signal_index": i, "entry_index": entry_i, "exit_index": exit_i,
            "signal_time": _utc(data.iloc[i]["timestamp"]),
            "entry_time": _utc(data.iloc[entry_i]["timestamp"]),
            "exit_time": _utc(data.iloc[exit_i]["timestamp"]),
            "direction": direction, "entry_price": entry, "sl": levels["sl"],
            "tp": levels["tp"], "exit_price": float(exit_price),
            "exit_reason": exit_reason, "rr": levels["rr"],
            "sl_distance_pct": levels["sl_distance_pct"],
            "return_fraction": net_return, "gross_return_fraction": signed_return,
            "fee_fraction": fee_fraction, "fee_amount": before * fee_fraction,
            "equity_before": before,
            "pnl": pnl, "equity_after": equity, "ambiguous_intrabar": ambiguous,
            "fees_slippage": before * fee_fraction, "exit_method": exit_method, "position_model": "INDEPENDENT_OVERLAPPING_FIXED_INITIAL_EQUITY_NOTIONAL"
        })
    report = summarize(trades, initial=initial_equity)
    report["gross_loss"] = sum(max(0, -t["equity_before"] * t["gross_return_fraction"]) for t in trades)
    report["gross_profit"] = sum(max(0, t["equity_before"] * t["gross_return_fraction"]) for t in trades)
    report["fees"] = sum(t["fee_amount"] for t in trades)
    report["net_pnl"] = equity - initial_equity
    report["compounding_basis"] = "SEQUENTIAL_EXIT_ORDER; NOT_AN_OVERLAP_AWARE_SHARED_ACCOUNT_CURVE"
    # Count simultaneous open intervals; do not serialize or discard overlapping trades.
    concurrency_events=[]
    for trade in trades:
        concurrency_events.append((trade["entry_index"],1))
        concurrency_events.append((trade["exit_index"],-1))
    for position in open_at_end:
        concurrency_events.append((position["entry_index"],1))
    active=max_active=0
    for _index,delta in sorted(concurrency_events,key=lambda item:(item[0],-item[1])):
        active+=delta
        max_active=max(max_active,active)
    report["max_concurrent_positions"] = max_active
    report["overlapping_trade_count"] = sum(
        1 for i,left in enumerate(trades)
        for right in trades[i+1:]
        if max(left["entry_index"],right["entry_index"]) <= min(left["exit_index"],right["exit_index"])
    )
    report["open_at_end_count"] = len(open_at_end)
    return {"status": "DONE", "initial_equity": initial_equity,
            "final_equity": equity, "trades": trades, "open_at_end": open_at_end, "rejected": rejected,
            "ambiguous_trades": sum(t["ambiguous_intrabar"] for t in trades),
            "returns": report, "accounting": "NET_WITH_CONFIGURED_FEES" if fee_per_side else "GROSS_FEE_EXCLUDED",
            "position_model": "INDEPENDENT_FIXED_INITIAL_EQUITY_NOTIONAL_PER_SIGNAL",
            "entry_rule": "SIGNAL_BODY_ZONE_RETEST_AND_DIRECTIONAL_CLOSE",
            "overlap_policy": "ALL_SIGNALS_INDEPENDENT; OVERLAPPING_POSITIONS_ALLOWED",
            "same_bar_rule": "STOP_FIRST"}
