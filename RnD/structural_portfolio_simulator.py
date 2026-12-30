"""Causal OHLCV portfolio replay with structural SL/TP. Research only; no orders."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from RnD.research_risk_policy import derive_structural_exit
from RnD.research_returns import summarize


def _utc(value):
    """Return an ISO-8601 UTC timestamp from ISO text or Unix epoch values.

    Canonical candle data uses Unix seconds, but tolerate millisecond,
    microsecond and nanosecond epochs at this boundary. Numeric strings are
    parsed as epochs too; they must never be sent to fromisoformat().
    """
    import math

    if isinstance(value, bool):
        raise ValueError("boolean is not a valid timestamp")

    numeric = None
    if isinstance(value, (int, float)):
        numeric = float(value)
    else:
        text = str(value).strip()
        if not text:
            raise ValueError("empty timestamp")
        try:
            numeric = float(text)
        except ValueError:
            numeric = None

    if numeric is not None:
        if not math.isfinite(numeric):
            raise ValueError(f"non-finite timestamp: {value!r}")
        magnitude = abs(numeric)
        if magnitude >= 100_000_000_000_000_000:  # nanoseconds
            numeric /= 1_000_000_000
        elif magnitude >= 100_000_000_000_000:    # microseconds
            numeric /= 1_000_000
        elif magnitude >= 100_000_000_000:        # milliseconds
            numeric /= 1_000
        return datetime.fromtimestamp(numeric, timezone.utc).isoformat()

    text = str(value).strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()
def simulate_portfolio(frame, signals, *, initial_equity=100_000.0,
                       lookback=120, buffer_atr=0.10, exit_method="SWING", fee_per_side=0.0,
                       finer_candles=None, bar_seconds=None, finer_seconds=None):
    """signals: iterable of {'index': signal_bar_index, 'direction': BUY|SELL}.
    Entry is next bar open; SL/TP levels use only bars through signal_bar_index.
    Full-equity unleveraged spot exposure, one position at a time, no fees/slippage
    (per approved research protocol). Ambiguous same-bar SL+TP resolves stop-first.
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
    next_available = 0
    for signal in ordered:
        i, direction = int(signal["index"]), str(signal["direction"]).upper()
        if direction not in ("BUY", "SELL") or i < 0 or i + 1 >= len(data):
            rejected.append({"index": i, "reason": "INVALID_SIGNAL_OR_NO_ENTRY_BAR"}); continue
        entry_i = i + 1
        if entry_i < next_available:
            rejected.append({"index": i, "reason": "POSITION_ALREADY_OPEN"}); continue
        entry = float(data.iloc[entry_i]["open"])
        levels = derive_structural_exit(
            data.iloc[max(0, entry_i-lookback):entry_i].to_dict("records"),
            entry, direction, lookback=lookback, buffer_atr=buffer_atr, method=exit_method
        )
        if levels is None:
            rejected.append({"index": i, "reason": "NO_VALID_STRUCTURAL_EXIT"}); continue
        exit_i, exit_price, exit_reason, ambiguous = None, None, None, False
        for j in range(entry_i, len(data)):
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
            exit_i = len(data)-1
            exit_price = float(data.iloc[exit_i]["close"])
            exit_reason = "END_OF_DATA"
        signed_return = (exit_price-entry)/entry if direction=="BUY" else (entry-exit_price)/entry
        # Fee charged on entry and exit notional (price changes on exit).
        fee_fraction = fee_per_side * (1 + exit_price / entry)
        net_return = signed_return - fee_fraction
        pnl = equity * net_return
        before = equity
        equity += pnl
        trades.append({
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
            "fees_slippage": before * fee_fraction, "exit_method": exit_method, "position_model": "100_PERCENT_EQUITY_SPOT_UNLEVERAGED"
        })
        next_available = exit_i + 1
    report = summarize(trades, initial=initial_equity)
    report["gross_loss"] = sum(max(0, -t["equity_before"] * t["gross_return_fraction"]) for t in trades)
    report["gross_profit"] = sum(max(0, t["equity_before"] * t["gross_return_fraction"]) for t in trades)
    report["fees"] = sum(t["fee_amount"] for t in trades)
    report["net_pnl"] = equity - initial_equity
    return {"status": "DONE", "initial_equity": initial_equity,
            "final_equity": equity, "trades": trades, "rejected": rejected,
            "ambiguous_trades": sum(t["ambiguous_intrabar"] for t in trades),
            "returns": report, "accounting": "NET_WITH_CONFIGURED_FEES" if fee_per_side else "GROSS_FEE_EXCLUDED",
            "position_model": "100_PERCENT_EQUITY_SPOT_UNLEVERAGED",
            "entry_rule": "NEXT_CANDLE_OPEN",
            "same_bar_rule": "STOP_FIRST"}
