"""Exhaustive family-level candidate evaluation for one symbol/timeframe/direction scope.

This is deliberately streaming: 2,669,160 family combinations are not materialized.
Validation ranks candidates; OOS is report-only. PnL is simulated only for finalists.
"""
from __future__ import annotations
import argparse, gzip, heapq, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from RnD.canonical_candle_reader import CanonicalCandleReader, TIMEFRAME_SECONDS
from RnD.exhaustive_combination_search import iter_exhaustive_family_combinations, exhaustive_family_combination_count
from RnD.research_catalog import MAIN_FAMILIES, HELPER_FAMILIES, family_for_event
from RnD.research_events import _event_sets
from RnD.pair_indicator_screen import helper_masks
from RnD.structural_portfolio_simulator import simulate_portfolio, _utc
from RnD.cross_margin_portfolio_simulator import simulate_cross_portfolio
from RnD.research_risk_policy import MARGIN_FRACTIONS, LEVERAGES
from RnD.research_sizing_grid import yearly_sizing

HORIZONS=("TP_SL",)
EXIT_POLICY_VERSION="STRUCTURAL_TP_SL_V1"
MIN_SPLIT_EVENTS=30

def _family_masks(frame,direction,events):
    grouped={f:[] for f in (*MAIN_FAMILIES,*HELPER_FAMILIES)}
    for name,sides in events.items():
        fam=family_for_event(name)
        if fam in grouped: grouped[fam].append(sides[direction].fillna(False).to_numpy(bool))
    helpers=helper_masks(frame)
    for name,series in helpers.items():
        fam=family_for_event(name)
        if fam not in grouped: continue
        bullish = ("_buy" in name or "bullish" in name or "uptrend" in name)
        bearish = ("_sell" in name or "bearish" in name or "downtrend" in name)
        if direction == "BUY" and bearish and not bullish: continue
        if direction == "SELL" and bullish and not bearish: continue
        grouped[fam].append(series.fillna(False).to_numpy(bool))
    result={}
    for fam,variants in grouped.items():
        if variants: result[fam]=np.logical_or.reduce(variants)
    return result

def _metrics(mask,returns,left,right):
    selected=returns[left:right][mask[left:right]]
    selected=selected[np.isfinite(selected)]
    if len(selected)==0:
        return {"samples":0,"mean":None,"median":None,"win_rate":None}
    return {"samples":int(len(selected)),"mean":float(selected.mean()),
            "median":float(np.median(selected)),"win_rate":float((selected>0).mean())}

def run_scope(frame,symbol,timeframe,direction,*,top_k=100,max_age=3,finer_frame=None,finer_timeframe=None,checkpoint_path=None):
    checkpoint=Path(checkpoint_path) if checkpoint_path else None
    saved={}
    fingerprint=None
    if checkpoint:
        fingerprint=hashlib.sha256(pd.util.hash_pandas_object(frame,index=False).values.tobytes()
            + repr((symbol,timeframe,direction,top_k,max_age,HORIZONS,EXIT_POLICY_VERSION)).encode()).hexdigest()
        if checkpoint.exists():
            try:
                with gzip.open(checkpoint,"rt",encoding="utf-8") as stream:
                    state=json.load(stream)
                if state.get("fingerprint")==fingerprint:
                    saved=state.get("results",{})
            except (OSError,EOFError,ValueError):
                pass
    if finer_frame is not None:
        if finer_timeframe not in TIMEFRAME_SECONDS or timeframe not in TIMEFRAME_SECONDS:
            raise ValueError("valid finer and parent timeframes required")
        if not 0 < TIMEFRAME_SECONDS[finer_timeframe] < TIMEFRAME_SECONDS[timeframe] or TIMEFRAME_SECONDS[timeframe] % TIMEFRAME_SECONDS[finer_timeframe]:
            raise ValueError("finer timeframe must divide parent timeframe")
    if direction not in ("BUY","SELL"): raise ValueError("direction must be BUY or SELL")
    frame=frame.sort_values("timestamp",kind="stable").reset_index(drop=True)
    n=len(frame)
    minimum_candles = 200 if timeframe == "1d" else 500
    if n < minimum_candles:
        return {"status":"INSUFFICIENT_CANDLES","candles":n,
                "minimum_required":minimum_candles}
    events=_event_sets(frame)
    family_masks=_family_masks(frame,direction,events)
    missing=[f for f in MAIN_FAMILIES if f not in family_masks]
    if missing: return {"status":"MISSING_MAIN_FAMILY_EVENTS","missing":missing}
    helpers=[f for f in HELPER_FAMILIES if f in family_masks]
    # A family may confirm up to max_age bars before the final component.
    # Rolling windows are causal: only current and preceding closed bars are used.
    family_masks = {
        fam: pd.Series(mask).rolling(max_age + 1, min_periods=1).max().to_numpy(bool)
        for fam, mask in family_masks.items()
    }
    a,b=int(n*.6),int(n*.8)
    close=frame.close.to_numpy(float)
    results={}
    def persist(progress=None):
        if not checkpoint: return
        checkpoint.parent.mkdir(parents=True,exist_ok=True)
        tmp=checkpoint.with_suffix(checkpoint.suffix+".tmp")
        with gzip.open(tmp,"wt",encoding="utf-8") as stream:
            json.dump({"fingerprint":fingerprint,"results":results,"progress":progress},stream,allow_nan=False)
        tmp.replace(checkpoint)
    progress=state.get("progress") if checkpoint and 'state' in locals() and state.get("fingerprint")==fingerprint else None
    for horizon in HORIZONS:
        if str(horizon) in saved:
            results[str(horizon)]=saved[str(horizon)]
            print(f"RESUME horizon={horizon}",flush=True)
            continue
        # Rank on actual structural exits, never fixed-bar returns.
        # Unresolved positions are censored, not force-closed at data end.
        returns=np.full(n,np.nan)
        exit_indices=np.full(n,n,dtype=int)
        from RnD.research_risk_policy import derive_structural_exit
        opens=frame.open.to_numpy(float)
        highs=frame.high.to_numpy(float); lows=frame.low.to_numpy(float)
        # Restrict work to bars on which at least four main families and
        # one helper could jointly produce a signal.
        possible=np.zeros(n,dtype=int)
        for fam in MAIN_FAMILIES: possible+=family_masks[fam]
        helper_any=np.zeros(n,dtype=bool)
        for fam in helpers: helper_any |= family_masks[fam]
        for i in np.flatnonzero((possible>=4)&helper_any):
            signal_candle=frame.iloc[i]
            zone_low=min(float(signal_candle.open),float(signal_candle.close))
            zone_high=max(float(signal_candle.open),float(signal_candle.close))
            entry_i,entry=None,None
            for candidate_i in range(i+1,min(n,i+13)):
                candle=frame.iloc[candidate_i]
                touched=float(candle.low)<=zone_high and float(candle.high)>=zone_low
                confirmed=(float(candle.close)>float(candle.open) if direction=="BUY"
                           else float(candle.close)<float(candle.open))
                if touched and confirmed:
                    entry_i=candidate_i
                    entry=float(candle.close)
                    break
            if entry_i is None: continue
            levels=derive_structural_exit(frame.iloc[max(0,entry_i-120):entry_i].to_dict("records"),entry,direction,method="SWING")
            if levels is None: continue
            sl,tp=levels["sl"],levels["tp"]
            for j in range(entry_i,n):
                stop=lows[j]<=sl if direction=="BUY" else highs[j]>=sl
                target=highs[j]>=tp if direction=="BUY" else lows[j]<=tp
                if stop or target:
                    exit_price=sl if stop else tp
                    gross=(exit_price-entry)/entry if direction=="BUY" else (entry-exit_price)/entry
                    returns[i]=gross-0.001*(1+exit_price/entry)
                    exit_indices[i]=j
                    break
        # Split boundaries must not leak exits into later partitions.
        # See structural exit index tracking below.
        best=[]
        evaluated=0
        resume=progress if progress and progress.get("horizon")==horizon else None
        if resume:
            evaluated=resume["evaluated"]
            best=[(tuple(x[0]),x[1],x[2]) for x in resume["best"]]
            heapq.heapify(best)
        skip=evaluated
        # The complete requested catalogue count is exact; only helpers with
        # implemented directional masks can participate in a given scope.
        import itertools
        for main_set, helper_set in iter_exhaustive_family_combinations(
            main=MAIN_FAMILIES, helpers=helpers
        ):
            if skip:
                skip-=1
                continue
            if evaluated and evaluated % 10000 == 0:
                persist({"horizon":horizon,"evaluated":evaluated,"best":best})
                print(f"CHECKPOINT_COMBINATIONS {horizon} {evaluated}",flush=True)
            mask=np.ones(n,dtype=bool)
            for fam in main_set: mask &= family_masks[fam]
            for fam in helper_set: mask &= family_masks[fam]
            train=_metrics(mask & (exit_indices<a),returns,0,a)
            validation=_metrics(mask & (exit_indices<b),returns,a,b)
            oos=_metrics(mask & (exit_indices<n),returns,b,n)
            evaluated+=1
            if min(train["samples"],validation["samples"])<MIN_SPLIT_EVENTS: continue
            if train["median"] is None or validation["median"] is None: continue
            # Validation-only rank; train is a minimum quality gate; OOS never selects.
            score=(validation["median"],validation["win_rate"],validation["samples"])
            row={"main_families":list(main_set),"helper_families":list(helper_set),
                 "main_count":len(main_set),"helper_count":len(helper_set),
                 "train":train,"validation":validation,"oos_report_only":oos}
            item=(score,evaluated,row)
            if len(best)<top_k: heapq.heappush(best,item)
            elif score>best[0][0]: heapq.heapreplace(best,item)
        ranked=[x[2] for x in sorted(best,key=lambda x:(x[0],-x[1]),reverse=True)]
        # Turn finalists into signals and run the same structural SL/TP PnL engine.
        completed=resume.get("finalists",[]) if resume else []
        for row_index,row in enumerate(ranked):
            if row_index < len(completed):
                ranked[row_index]=completed[row_index]
                continue
            mask=np.ones(n,dtype=bool)
            for fam in row["main_families"]+row["helper_families"]:
                mask &= family_masks[fam]
            signals=[{"index":int(i),"direction":direction}
                     for i in np.flatnonzero(mask[:n-1])]
            row["structural_portfolios"]={}
            for method in ("SWING",):
                portfolio=simulate_portfolio(frame,signals,exit_method=method,fee_per_side=0.001,
                    finer_candles=finer_frame, bar_seconds=TIMEFRAME_SECONDS[timeframe],
                    finer_seconds=TIMEFRAME_SECONDS[finer_timeframe] if finer_frame is not None else None)
                portfolio["yearly_sizing"] = yearly_sizing(
                    portfolio["trades"], initial=100000.0, fee_per_side=0.001,
                    years=range(int(_utc(frame.timestamp.iloc[0])[:4]),
                                int(_utc(frame.timestamp.iloc[-1])[:4]) + 1))
                row["structural_portfolios"][method]=portfolio
            # Select exit method on validation only; never use OOS to select.
            validation_scores={}
            for method in ("SWING","PIVOT","RANGE","FIB","CONFLUENCE"):
                val_signals=[x for x in signals if a <= x["index"] < b-1]
                val=simulate_portfolio(frame.iloc[:b],val_signals,exit_method=method,
                    fee_per_side=0.001, finer_candles=finer_frame,
                    bar_seconds=TIMEFRAME_SECONDS[timeframe],
                    finer_seconds=TIMEFRAME_SECONDS[finer_timeframe] if finer_frame is not None else None)
                validation_scores[method]=val["final_equity"]/val["initial_equity"]-1 if val["trades"] else None
            eligible=[m for m,v in validation_scores.items() if v is not None]
            selected=max(eligible,key=lambda m:validation_scores[m]) if eligible else None
            row["exit_method_validation_returns"]=validation_scores
            row["selected_exit_method"]=selected
            # Primary portfolio comparison: all 42 sizing scenarios share one
            # concurrent cross-margin account, with zero-to-seven positions.
            row["cross_margin_sizing_grid"]=[]
            if selected is not None:
                for margin_fraction in MARGIN_FRACTIONS:
                    for leverage in LEVERAGES:
                        cross=simulate_cross_portfolio(
                            frame,signals,margin_fraction=margin_fraction,
                            leverage=leverage,max_concurrent_positions=None,
                            fee_per_side=0.001,exit_method=selected)
                        cross.pop("trades",None)
                        cross.pop("rejected",None)
                        row["cross_margin_sizing_grid"].append(cross)
            row["portfolio"]=row["structural_portfolios"][selected or "SWING"]
            # Independent OOS replay: no position carried from validation.
            # Structural levels may use preceding closed candles as warm-up.
            if selected is not None:
                oos_signals=[x for x in signals if b <= x["index"] < n-1]
                oos=simulate_portfolio(frame,oos_signals,exit_method=selected,
                    fee_per_side=0.001, finer_candles=finer_frame,
                    bar_seconds=TIMEFRAME_SECONDS[timeframe],
                    finer_seconds=TIMEFRAME_SECONDS[finer_timeframe] if finer_frame is not None else None)
                row["oos_portfolio_report_only"]=oos["returns"]
            else:
                row["oos_portfolio_report_only"]=None
            persist({"horizon":horizon,"evaluated":evaluated,"best":best,
                     "finalists":ranked[:row_index+1]})
        results[str(horizon)]={"exit_policy":EXIT_POLICY_VERSION,"evaluated_combinations":evaluated,
            "eligible_finalists":len(ranked),"top_candidates":ranked,
            "selection":"TRAIN_GATE_AND_VALIDATION_RANK_ONLY; OOS_REPORT_ONLY"}
        persist()
        progress=None
        print(f"CHECKPOINT_HORIZON {horizon}",flush=True)
    return {"status":"DONE","symbol":symbol,"timeframe":timeframe,
            "direction":direction,"candles":n,"first_timestamp":int(frame.timestamp.iloc[0]),
            "last_timestamp":int(frame.timestamp.iloc[-1]),
            "family_level_combinations_available":exhaustive_family_combination_count(
                main=MAIN_FAMILIES,helpers=helpers),
            "helper_families_available":helpers,"results":results,
            "exit_policy":EXIT_POLICY_VERSION,"accounting":"STRUCTURAL_TP_SL; FEES_INCLUDED; LIQUIDATION_NOT_MODELLED","research_only":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data/historical/binance_vision_100_all")
    p.add_argument("--symbol",default="BTCUSDT")
    p.add_argument("--timeframe",required=True)
    p.add_argument("--direction",choices=("BUY","SELL"),required=True)
    p.add_argument("--output",default="data/research/unified/exhaustive")
    p.add_argument("--top-k",type=int,default=100)
    p.add_argument("--finer-timeframe",choices=tuple(TIMEFRAME_SECONDS),default=None)
    args=p.parse_args()
    reader=CanonicalCandleReader(args.root,market="CRYPTO",asset_class="CRYPTO",provider="BINANCE_USDM_FUTURES")
    frame=pd.DataFrame(reader.load_candles(args.symbol,args.timeframe,validate_gaps=True))
    result=run_scope(frame,args.symbol,args.timeframe,args.direction,top_k=args.top_k)
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    path=out/f"{args.symbol}_{args.timeframe}_{args.direction}.json.gz"
    with gzip.open(path,"wt",encoding="utf-8") as stream: json.dump(result,stream,allow_nan=False)
    print(json.dumps({"status":result["status"],"output":str(path),
                      "family_level_combinations":result.get("family_level_combinations_available")},indent=2))

if __name__=="__main__": main()
