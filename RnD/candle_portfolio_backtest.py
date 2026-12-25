"""Research-only historical candle portfolio backtest.

Uses canonical archived OHLCV candles. No exchange orders, fees, or live trading.
Each symbol/timeframe/direction is an independent research scope.
"""
from __future__ import annotations

import argparse
import gzip
import itertools
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader

TIMEFRAMES = ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
INITIAL_EQUITY = 100_000.0
RISK_FRACTION = 0.01
# More than 1,000 deterministic parameter/configuration trials per asset/TF
EMA_PAIRS = [(a, b) for a in (5, 8, 10, 12, 15, 20, 25, 30) for b in (30, 40, 50, 60, 80) if a < b]
RSI_PERIODS = (7, 9, 14, 18, 21, 28)
RSI_LEVELS = (20, 25, 30, 35, 40, 60, 65, 70, 75, 80)
BB_PERIODS = (10, 14, 20, 30, 40, 50)
BB_Z = (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5)
MACD_PARAMS = [(a, b, s) for a in (8, 10, 12, 16) for b in (21, 26, 30, 35) for s in (5, 7, 9) if a < b]
MOMENTUM_PERIODS = (5, 8, 10, 14, 20, 30, 40)
CCI_PERIODS = (10, 14, 20, 30, 40)
ADX_PERIODS = (7, 10, 14, 20, 28)
ADX_LEVELS = (15, 18, 20, 23, 25, 30, 35)
ATR_PERIODS = (7, 10, 14, 20)
SL_ATR = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0)
TP_R = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
THRESHOLDS = (50, 55, 60, 65, 70, 75, 80)


def indicators(df: pd.DataFrame) -> dict[str, pd.Series]:
    c, h, l = df.close, df.high, df.low
    out: dict[str, pd.Series] = {}
    for fast, slow in EMA_PAIRS:
        out[f"EMA_{fast}_{slow}"] = (c.ewm(span=fast, adjust=False).mean() > c.ewm(span=slow, adjust=False).mean()).astype(float) * 100
    for p in (10, 20, 50, 100):
        sma = c.rolling(p).mean()
        out[f"SMA_{p}"] = (c > sma).astype(float) * 100
    delta = c.diff()
    for p in RSI_PERIODS:
        gain = delta.clip(lower=0).ewm(alpha=1/p, adjust=False, min_periods=p).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/p, adjust=False, min_periods=p).mean()
        rs = gain / loss.replace(0, float("nan"))
        rsi = 100 - 100/(1+rs)
        for level in RSI_LEVELS[:5]:
            out[f"RSI_{p}_BUY_{level}"] = (rsi < level).astype(float)*100
        for level in RSI_LEVELS[5:]:
            out[f"RSI_{p}_SELL_{level}"] = (rsi > level).astype(float)*100
    for p in BB_PERIODS:
        mid = c.rolling(p).mean()
        sd = c.rolling(p).std(ddof=0).replace(0, float("nan"))
        z = (c-mid)/sd
        for level in BB_Z:
            out[f"BB_{p}_BUY_{level}"] = (z < -level).astype(float)*100
            out[f"BB_{p}_SELL_{level}"] = (z > level).astype(float)*100
    for fast, slow, sig in MACD_PARAMS:
        line = c.ewm(span=fast, adjust=False).mean()-c.ewm(span=slow, adjust=False).mean()
        signal = line.ewm(span=sig, adjust=False).mean()
        out[f"MACD_{fast}_{slow}_{sig}"] = (line > signal).astype(float)*100
    for p in MOMENTUM_PERIODS:
        out[f"MOM_{p}"] = (c > c.shift(p)).astype(float)*100
    tp = (h+l+c)/3
    for p in CCI_PERIODS:
        ma = tp.rolling(p).mean()
        md = tp.rolling(p).apply(lambda x: float(abs(x-x.mean()).mean()), raw=True)
        cci = (tp-ma)/(0.015*md.replace(0, float("nan")))
        out[f"CCI_{p}_BUY"] = (cci < -100).astype(float)*100
        out[f"CCI_{p}_SELL"] = (cci > 100).astype(float)*100
    # Directional movement / ADX family
    up, down = h.diff(), -l.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
    for p in ADX_PERIODS:
        atr = tr.ewm(alpha=1/p, adjust=False, min_periods=p).mean()
        plus = 100*plus_dm.ewm(alpha=1/p, adjust=False).mean()/atr
        minus = 100*minus_dm.ewm(alpha=1/p, adjust=False).mean()/atr
        dx = 100*(plus-minus).abs()/(plus+minus).replace(0, float("nan"))
        adx = dx.ewm(alpha=1/p, adjust=False).mean()
        for level in ADX_LEVELS:
            out[f"ADX_{p}_{level}_BUY"] = ((adx > level) & (plus > minus)).astype(float)*100
            out[f"ADX_{p}_{level}_SELL"] = ((adx > level) & (minus > plus)).astype(float)*100
    return out


def _trade_stats(trades: list[dict], initial: float = INITIAL_EQUITY) -> dict[str, Any]:
    equity = initial
    peak = initial
    max_dd = 0.0
    gross_profit = gross_loss = compounded_profit = compounded_loss = 0.0
    wins = losses = flat = 0
    for t in trades:
        pnl = float(t["pnl"])
        if pnl > 0:
            wins += 1
            gross_profit += pnl
            compounded_profit = compounded_profit * (1 + pnl / max(equity, 1e-12)) + pnl
        elif pnl < 0:
            losses += 1
            gross_loss += abs(pnl)
            compounded_loss = compounded_loss * (1 + abs(pnl) / max(equity, 1e-12)) + abs(pnl)
        else:
            flat += 1
        equity += pnl
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak-equity)/peak if peak else 0)
    return {
        "trades": len(trades), "wins": wins, "losses": losses, "breakeven": flat,
        "win_rate_pct": 100*wins/len(trades) if trades else None,
        "gross_profit": gross_profit, "gross_loss": gross_loss,
        "net_gross_pnl": gross_profit-gross_loss,
        "compounded_gross_profit": compounded_profit,
        "compounded_gross_loss": compounded_loss,
        "final_equity": equity, "max_drawdown_pct": max_dd*100,
        "profit_factor": gross_profit/gross_loss if gross_loss else (None if not gross_profit else "INF"),
    }


def simulate(df: pd.DataFrame, score: pd.Series, direction: str, threshold: float,
             atr_period: int, sl_mult: float, tp_r: float) -> dict[str, Any]:
    """Next-open entries, single concurrent position, stop-first on ambiguous OHLC bars."""
    high, low, close, op = df.high, df.low, df.close, df.open
    tr = pd.concat([high-low, (high-close.shift()).abs(), (low-close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/atr_period, adjust=False, min_periods=atr_period).mean()
    equity = INITIAL_EQUITY
    trades: list[dict] = []
    i = max(atr_period+2, 2)
    ambiguous = 0
    while i < len(df)-1:
        s = score.iloc[i]
        if pd.isna(s) or s < threshold or pd.isna(atr.iloc[i]) or atr.iloc[i] <= 0:
            i += 1
            continue
        entry_i = i+1
        entry = float(op.iloc[entry_i])
        risk_dist = float(atr.iloc[i])*sl_mult
        if risk_dist <= 0 or entry <= 0:
            i += 1
            continue
        qty = equity*RISK_FRACTION/risk_dist
        if direction == "BUY":
            stop, target = entry-risk_dist, entry+risk_dist*tp_r
        else:
            stop, target = entry+risk_dist, entry-risk_dist*tp_r
        exit_i = None
        exit_price = None
        reason = "END_OF_DATA"
        for j in range(entry_i, len(df)):
            hi, lo = float(high.iloc[j]), float(low.iloc[j])
            if direction == "BUY":
                hit_sl, hit_tp = lo <= stop, hi >= target
            else:
                hit_sl, hit_tp = hi >= stop, lo <= target
            if hit_sl and hit_tp:
                ambiguous += 1
                exit_i, exit_price, reason = j, stop, "SL_AMBIGUOUS_STOP_FIRST"
                break
            if hit_sl:
                exit_i, exit_price, reason = j, stop, "SL"
                break
            if hit_tp:
                exit_i, exit_price, reason = j, target, "TP"
                break
        if exit_i is None:
            exit_i, exit_price = len(df)-1, float(close.iloc[-1])
        pnl = (exit_price-entry)*qty if direction == "BUY" else (entry-exit_price)*qty
        trades.append({"entry_index": entry_i, "exit_index": exit_i, "entry": entry,
                       "exit": exit_price, "pnl": pnl, "reason": reason,
                       "score": float(s), "sl": stop, "tp": target})
        equity += pnl
        i = exit_i+1
    stats = _trade_stats(trades)
    stats["ambiguous_intrabar"] = ambiguous
    stats["risk_per_trade_pct"] = RISK_FRACTION*100
    stats["sl_atr_multiple"] = sl_mult
    stats["tp_r_multiple"] = tp_r
    stats["atr_period"] = atr_period
    return stats


def evaluate_scope(df: pd.DataFrame, symbol: str, timeframe: str, direction: str) -> list[dict]:
    signals = indicators(df)
    rows = []
    # One-indicator sweeps, each parameter variant tested independently.
    directed = {k:v for k,v in signals.items()
                if (direction == "BUY" and ("SELL" not in k)) or
                   (direction == "SELL" and ("BUY" not in k))}
    # Single tools + all two-tool and selected 3-tool combinations.
    variants = [(k, [k]) for k in directed]
    keys = list(directed)
    # Combination breadth is intentionally bounded per scope, while the
    # individual parameter sweep remains exhaustive over declared grids.
    variants += [(f"{a}+{b}", [a,b]) for a,b in itertools.combinations(keys,2)]
    # Select a deterministic diverse subset of triples to keep the job bounded.
    stride = max(1, len(keys)//120)
    sample_keys = keys[::stride][:120]
    variants += [(f"{a}+{b}+{c}", [a,b,c])
                 for a,b,c in itertools.islice(itertools.combinations(sample_keys,3), 2500)]
    for name, members in variants:
        matrix = pd.concat([directed[m].rename(m) for m in members], axis=1)
        # equal normalized weights; score is 0..100. Research optimization can
        # later sweep weights; no operational score is changed.
        score = matrix.mean(axis=1)
        for threshold, atr_p, sl, tp in itertools.product(THRESHOLDS, ATR_PERIODS, SL_ATR, TP_R):
            result = simulate(df, score, direction, threshold, atr_p, sl, tp)
            if result["trades"] < 5:
                continue
            rows.append({
                "symbol":symbol, "timeframe":timeframe, "direction":direction,
                "combination":name, "tools":members,
                "tool_parameters":members, "weights_pct":{m:100/len(members) for m in members},
                "composite_score_max":100, "acceptance_threshold":threshold,
                **result
            })
    return rows


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--symbols", nargs="*", default=None)
    p.add_argument("--timeframes", nargs="*", default=TIMEFRAMES)
    p.add_argument("--max-combinations-per-scope", type=int, default=4000)
    p.add_argument("--output", default="data/research/candle_portfolio_backtest")
    args=p.parse_args()
    universe=json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols=[str(s).upper() for s in (args.symbols or universe["symbols"])]
    reader=CanonicalCandleReader("data/historical/binance_vision_100_all",
        market="CRYPTO",asset_class="CRYPTO",provider="BINANCE_SPOT")
    all_rows=[]; coverage=[]
    for symbol in symbols:
        for tf in args.timeframes:
            try:
                raw=reader.load_candles(symbol,tf,validate_gaps=True)
                df=pd.DataFrame(raw).sort_values("timestamp").reset_index(drop=True)
                if len(df)<250:
                    coverage.append({"symbol":symbol,"timeframe":tf,"status":"INSUFFICIENT_HISTORY","candles":len(df)})
                    continue
                for direction in ("BUY","SELL"):
                    results=evaluate_scope(df,symbol,tf,direction)
                    # Preserve full sweep, cap only the number of combination
                    # rows after ranking, never cap single-indicator evidence.
                    singles=[r for r in results if len(r["tools"])==1]
                    combos=[r for r in results if len(r["tools"])>1]
                    combos.sort(key=lambda r:(r["final_equity"],r["profit_factor"]=="INF"),reverse=True)
                    all_rows.extend(singles+combos[:args.max_combinations_per_scope])
                coverage.append({"symbol":symbol,"timeframe":tf,"status":"VALID","candles":len(df)})
            except Exception as exc:
                coverage.append({"symbol":symbol,"timeframe":tf,"status":"REJECTED","error":f"{type(exc).__name__}: {exc}"})
    # Robustness ranking uses validation/OOS in later refinement; current
    # full-history table is explicitly exploratory and not a final selection.
    all_rows.sort(key=lambda r:(r["final_equity"],r["profit_factor"]=="INF"),reverse=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    payload={
        "run_id":f"candle-portfolio-{stamp}",
        "created_at":datetime.now(timezone.utc).isoformat(),
        "execution_mode":"HISTORICAL_CANDLE_SIMULATION_NO_ORDERS",
        "scope":{"symbols":symbols,"timeframes":args.timeframes,"directions":["BUY","SELL"]},
        "initial_equity_usd":INITIAL_EQUITY,"fees":0,"slippage":0,
        "position_policy":"one concurrent position per independent scope; 1% equity risk per trade; no leverage",
        "entry_policy":"next candle open after signal candle close",
        "ambiguous_bar_policy":"stop first; ambiguous events counted",
        "score_policy":"research-only composite 0..100; equal weights baseline; no operational scoring change",
        "limitations":["OHLCV does not reveal intrabar path","full-history ranking is exploratory and may overfit",
                       "funding, leverage and liquidation not modelled"],
        "coverage":coverage,"result_count":len(all_rows),"results":all_rows,
    }
    gz=out/f"{payload['run_id']}.json.gz"
    with gzip.open(gz,"wt",encoding="utf-8") as f: json.dump(payload,f,allow_nan=False)
    # Inline-chat-ready compact summary is committed to development.
    top=all_rows[:200]
    summary={"run_id":payload["run_id"],"created_at":payload["created_at"],
             "scope":payload["scope"],"coverage":coverage,
             "initial_equity_usd":INITIAL_EQUITY,"fees":0,"slippage":0,
             "result_count":len(all_rows),"top_200_exploratory":top,
             "important":"Exploratory only; requires chronological OOS validation before strong findings."}
    (out/"latest_summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False))
    print(json.dumps({"run_id":payload["run_id"],"coverage_valid":sum(x["status"]=="VALID" for x in coverage),
                      "coverage_total":len(coverage),"result_count":len(all_rows),"report":str(gz)},indent=2))


if __name__=="__main__": main()
