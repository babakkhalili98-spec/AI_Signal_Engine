"""Exhaustive variant-level candidate evaluation for one research scope.

Family and parameter combinations are streamed lazily; every outcome is archived.
Validation ranks finalists; OOS is report-only. PnL is replayed only for finalists.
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
from RnD.variant_combinations import apply_causal_age, iter_variant_search, variant_combination_count

HORIZONS=("TP_SL",)
EXIT_POLICY_VERSION="STRUCTURAL_TP_SL_VARIANT_V2"
MIN_SPLIT_EVENTS=30

def _family_variant_masks(frame,direction,events):
    grouped={f:{} for f in (*MAIN_FAMILIES,*HELPER_FAMILIES)}
    for name,sides in events.items():
        fam=family_for_event(name)
        if fam in grouped:
            grouped[fam][name]=sides[direction].fillna(False).to_numpy(bool)
    helpers=helper_masks(frame)
    for name,series in helpers.items():
        fam=family_for_event(name)
        if fam not in grouped: continue
        bullish = ("_buy" in name or "bullish" in name or "uptrend" in name)
        bearish = ("_sell" in name or "bearish" in name or "downtrend" in name)
        if direction == "BUY" and bearish and not bullish: continue
        if direction == "SELL" and bullish and not bearish: continue
        grouped[fam][name]=series.fillna(False).to_numpy(bool)
    return {family: variants for family,variants in grouped.items() if variants}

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
    archive_offset=0
    if checkpoint:
        fingerprint=hashlib.sha256(pd.util.hash_pandas_object(frame,index=False).values.tobytes()
            + repr((symbol,timeframe,direction,top_k,max_age,HORIZONS,EXIT_POLICY_VERSION,"VARIANT_ENUMERATION_V2")).encode()).hexdigest()
        if checkpoint.exists():
            try:
                with gzip.open(checkpoint,"rt",encoding="utf-8") as stream:
                    state=json.load(stream)
                if state.get("fingerprint")==fingerprint:
                    saved=state.get("results",{})
                    archive_offset=int(state.get("archive_offset",0))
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
    family_variants=_family_variant_masks(frame,direction,events)
    missing=[f for f in MAIN_FAMILIES if f not in family_variants]
    if missing: return {"status":"MISSING_MAIN_FAMILY_EVENTS","missing":missing}
    helpers=[f for f in HELPER_FAMILIES if f in family_variants]
    family_variants=apply_causal_age(family_variants,max_age)
    variant_catalog_by_family={fam:sorted(variants) for fam,variants in family_variants.items()}
    # OR is used only as a safe upper-bound prefilter for possible event bars.
    # Candidate masks below always use one exact variant per family and AND them.
    family_activity_masks={fam:np.logical_or.reduce(list(variants.values()))
                           for fam,variants in family_variants.items()}
    a,b=int(n*.6),int(n*.8)
    close=frame.close.to_numpy(float)
    results={}
    def persist(progress=None):
        if not checkpoint: return
        checkpoint.parent.mkdir(parents=True,exist_ok=True)
        tmp=checkpoint.with_suffix(checkpoint.suffix+".tmp")
        with gzip.open(tmp,"wt",encoding="utf-8") as stream:
            json.dump({"fingerprint":fingerprint,"results":results,"progress":progress,"archive_offset":archive_offset},stream,allow_nan=False)
        tmp.replace(checkpoint)
    progress=state.get("progress") if checkpoint and 'state' in locals() and state.get("fingerprint")==fingerprint else None
    outcome_path=(Path("data/research/unified/exhaustive")/f"{symbol}_{timeframe}_{direction}_{fingerprint[:12]}.all.jsonl" if checkpoint else
        Path("data/research/unified/exhaustive")/f"{symbol}_{timeframe}_{direction}.all.jsonl")
    outcome_path.parent.mkdir(parents=True,exist_ok=True)
    for horizon in HORIZONS:
        if str(horizon) in saved:
            results[str(horizon)]=saved[str(horizon)]
            print(f"RESUME horizon={horizon}",flush=True)
            continue
        # Rank on actual structural exits, never fixed-bar returns.
        # Unresolved positions are censored, not force-closed at data end.
        returns=np.full(n,np.nan)
        exit_indices=np.full(n,n,dtype=int)
        entry_indices=np.full(n,-1,dtype=int)
        open_at_end_mask=np.zeros(n,dtype=bool)
        no_retest_mask=np.zeros(n,dtype=bool)
        no_valid_exit_mask=np.zeros(n,dtype=bool)
        from RnD.research_risk_policy import derive_structural_exit
        opens=frame.open.to_numpy(float)
        highs=frame.high.to_numpy(float); lows=frame.low.to_numpy(float)
        # Restrict work to bars on which at least four main families and
        # one helper could jointly produce a signal.
        possible=np.zeros(n,dtype=int)
        for fam in MAIN_FAMILIES: possible+=family_activity_masks[fam]
        helper_any=np.zeros(n,dtype=bool)
        for fam in helpers: helper_any |= family_activity_masks[fam]
        for i in np.flatnonzero((possible>=4)&helper_any):
            signal_candle=frame.iloc[i]
            zone_low=min(float(signal_candle.open),float(signal_candle.close))
            zone_high=max(float(signal_candle.open),float(signal_candle.close))
            entry_i,entry=None,None
            for candidate_i in range(i+1,min(n,i+13)):
                candle=frame.iloc[candidate_i]
                touched=float(candle.low)<=zone_high and float(candle.high)>=zone_low
                confirmed=(float(candle.close)>float(candle.open) and float(candle.close)>zone_high
                           if direction=="BUY"
                           else float(candle.close)<float(candle.open) and float(candle.close)<zone_low)
                if touched and confirmed:
                    entry_i=candidate_i
                    entry=float(candle.close)
                    break
            if entry_i is None:
                no_retest_mask[i]=True
                continue
            entry_indices[i]=entry_i
            levels=derive_structural_exit(frame.iloc[max(0,entry_i-120):entry_i].to_dict("records"),entry,direction,method="SWING")
            if levels is None:
                no_valid_exit_mask[i]=True
                continue
            sl,tp=levels["sl"],levels["tp"]
            for j in range(entry_i+1,n):
                stop=lows[j]<=sl if direction=="BUY" else highs[j]>=sl
                target=highs[j]>=tp if direction=="BUY" else lows[j]<=tp
                if stop or target:
                    exit_price=sl if stop else tp
                    gross=(exit_price-entry)/entry if direction=="BUY" else (entry-exit_price)/entry
                    returns[i]=gross-0.001*(1+exit_price/entry)
                    exit_indices[i]=j
                    break
            if exit_indices[i] == n:
                open_at_end_mask[i]=True
        # Split boundaries must not leak exits into later partitions.
        # See structural exit index tracking below.
        best=[]
        evaluated=0
        pruned_combinations=0
        resume=progress if progress and progress.get("horizon")==horizon else None
        if resume:
            evaluated=resume["evaluated"]
            pruned_combinations=resume.get("pruned_combinations",0)
            best=[(tuple(x[0]),x[1],x[2]) for x in resume["best"]]
            heapq.heapify(best)
        skip=evaluated
        train_completed_mask=np.zeros(n,dtype=bool)
        train_completed_mask[:a]=np.isfinite(returns[:a]) & (exit_indices[:a]<a)
        validation_completed_mask=np.zeros(n,dtype=bool)
        validation_completed_mask[a:b]=np.isfinite(returns[a:b]) & (exit_indices[a:b]<b)
        family_sets=iter_exhaustive_family_combinations(main=MAIN_FAMILIES,helpers=helpers)
        exact_variant_total=variant_combination_count(family_sets,family_variants)
        family_sets=iter_exhaustive_family_combinations(main=MAIN_FAMILIES,helpers=helpers)
        variant_search=iter_variant_search(
            family_sets,family_variants,length=n,
            train_mask=train_completed_mask,
            validation_mask=validation_completed_mask,
            min_events=MIN_SPLIT_EVENTS,
        )
        outcome_stream=outcome_path.open("a+",encoding="utf-8")
        outcome_stream.truncate(archive_offset)
        outcome_stream.seek(0,2)
        last_checkpoint=evaluated
        for candidate in variant_search:
            weight=(candidate["pruned_descendant_count"]
                    if candidate["kind"]=="PRUNED_BRANCH" else 1)
            if skip:
                if skip < weight:
                    raise RuntimeError("checkpoint ended inside an atomic pruned branch")
                skip-=weight
                continue
            if candidate["kind"]=="PRUNED_BRANCH":
                evaluated+=weight
                pruned_combinations+=weight
                archive_row={
                    "record_type":"PRUNED_BRANCH",
                    "main_families":list(candidate["main_families"]),
                    "helper_families":list(candidate["helper_families"]),
                    "variant_prefix":candidate["variant_prefix"],
                    "pruned_descendant_count":weight,
                    "train_completed_upper_bound":candidate["train_completed_upper_bound"],
                    "validation_completed_upper_bound":candidate["validation_completed_upper_bound"],
                    "reason":candidate["reason"],
                }
                outcome_stream.write(json.dumps(archive_row,allow_nan=False,separators=(",",":"))+"\n")
            else:
                main_set,helper_set=candidate["main_families"],candidate["helper_families"]
                mask=candidate["mask"]
                train=_metrics(mask & (exit_indices<a),returns,0,a)
                validation=_metrics(mask & (exit_indices<b),returns,a,b)
                oos=_metrics(mask & (exit_indices<n),returns,b,n)
                evaluated+=1
                row={"record_type":"CANDIDATE","main_families":list(main_set),
                     "helper_families":list(helper_set),"variant_ids":candidate["variant_ids"],
                     "main_count":len(main_set),"helper_count":len(helper_set),
                     "train":train,"validation":validation,"oos_report_only":oos,
                     "completed_trade_count":int(np.sum(mask & np.isfinite(returns))),
                     "open_at_end_count":int(np.sum(mask & open_at_end_mask)),
                     "no_retest_count":int(np.sum(mask & no_retest_mask)),
                     "no_valid_structural_exit_count":int(np.sum(mask & no_valid_exit_mask)),
                     "eligible":True,"rejection_reason":None}
                outcome_stream.write(json.dumps(row,allow_nan=False,separators=(",",":"))+"\n")
                score=(validation["median"],validation["win_rate"],validation["samples"])
                item=(score,evaluated,row)
                if len(best)<top_k: heapq.heappush(best,item)
                elif score>best[0][0]: heapq.heapreplace(best,item)
            if evaluated-last_checkpoint>=10000:
                outcome_stream.flush()
                archive_offset=outcome_stream.tell()
                persist({"horizon":horizon,"evaluated":evaluated,
                         "pruned_combinations":pruned_combinations,"best":best})
                last_checkpoint=evaluated
                print(f"CHECKPOINT_COMBINATIONS {horizon} {evaluated} / {exact_variant_total}",flush=True)
        if skip:
            raise RuntimeError(f"checkpoint progress exceeds deterministic search stream by {skip} combinations")
        if evaluated!=exact_variant_total:
            raise RuntimeError(f"variant enumeration mismatch: accounted={evaluated}, expected={exact_variant_total}")
        outcome_stream.flush(); archive_offset=outcome_stream.tell(); outcome_stream.close()
        ranked=[x[2] for x in sorted(best,key=lambda x:(x[0],-x[1]),reverse=True)]
        # Turn finalists into signals and run the same structural SL/TP PnL engine.
        completed=resume.get("finalists",[]) if resume else []
        for row_index,row in enumerate(ranked):
            if row_index < len(completed):
                ranked[row_index]=completed[row_index]
                continue
            mask=np.ones(n,dtype=bool)
            for fam,variant_id in row["variant_ids"].items():
                mask &= family_variants[fam][variant_id]
            signals=[{"index":int(i),"direction":direction}
                     for i in np.flatnonzero(mask[:n-1])]
            row["structural_portfolios"]={}
            for method in ("SWING","PIVOT","RANGE","FIB","CONFLUENCE"):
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
            # Cross-margin sizing is deliberately withheld until it consumes the
            # exact same retest/confirmation entry events as the structural replay.
            # Its legacy next-open entry path is not comparable and must not rank candidates.
            row["cross_margin_sizing_grid"] = {
                "status": "NOT_RUN_ENTRY_MODEL_MISMATCH",
                "reason": "cross-margin simulator still enters at next candle open; structural replay uses retest confirmation",
            }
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
        results[str(horizon)]={"exit_policy":EXIT_POLICY_VERSION,"evaluated_variant_combinations":evaluated,
            "expected_variant_combinations":exact_variant_total,
            "pruned_combinations":pruned_combinations,
            "individually_scored_combinations":evaluated-pruned_combinations,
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
            "variant_level_combinations_available":exact_variant_total,
            "variant_catalog_by_family":variant_catalog_by_family,
            "pruned_combinations":pruned_combinations,
            "all_outcomes_archive":str(outcome_path),
            "helper_families_available":helpers,"results":results,
            "exit_policy":EXIT_POLICY_VERSION,"accounting":"STRUCTURAL_TP_SL; FEES_INCLUDED; LIQUIDATION_NOT_MODELLED","research_only":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data/historical/binance_usdm_futures")
    p.add_argument("--symbol",default="BTCUSDT",choices=("BTCUSDT",))
    p.add_argument("--timeframe",default="4h",choices=("4h",))
    p.add_argument("--direction",choices=("BUY","SELL","BOTH"),default="BOTH")
    p.add_argument("--output",default="data/research/unified/exhaustive")
    p.add_argument("--top-k",type=int,default=100)
    args=p.parse_args()
    reader=CanonicalCandleReader(args.root,market="CRYPTO",asset_class="CRYPTO",provider="BINANCE_USDM_FUTURES")
    raw=pd.DataFrame(reader.load_candles(args.symbol,"4h",validate_gaps=False))
    if raw.empty:
        raise RuntimeError("NO_BINANCE_USDM_FUTURES_CANDLES")
    timestamps=pd.to_datetime(raw["timestamp"],unit="s",utc=True)
    frame=raw[(timestamps >= "2026-01-01T00:00:00Z") &
              (timestamps < "2027-01-01T00:00:00Z")].copy().reset_index(drop=True)
    expected=365*24*60//240
    if len(frame)!=expected:
        raise RuntimeError(f"INCOMPLETE_2026_4H_COVERAGE: expected={expected}, actual={len(frame)}")
    diffs=frame["timestamp"].diff().dropna()
    if not diffs.eq(TIMEFRAME_SECONDS["4h"]).all():
        raise RuntimeError("GAPPED_OR_MISALIGNED_2026_4H_COVERAGE")
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    directions=("BUY","SELL") if args.direction=="BOTH" else (args.direction,)
    summary=[]
    for direction in directions:
        checkpoint=out/f"{args.symbol}_4h_{direction}.checkpoint.json.gz"
        result=run_scope(frame,args.symbol,"4h",direction,top_k=args.top_k,checkpoint_path=checkpoint)
        path=out/f"{args.symbol}_4h_{direction}.json.gz"
        with gzip.open(path,"wt",encoding="utf-8") as stream:
            json.dump(result,stream,allow_nan=False)
        summary.append({"direction":direction,"status":result["status"],"output":str(path),
            "family_level_combinations":result.get("family_level_combinations_available"),
            "variant_level_combinations":result.get("variant_level_combinations_available")})
    print(json.dumps({"symbol":args.symbol,"timeframe":"4h","year":2026,
        "data_provider":"BINANCE_USDM_FUTURES","results":summary},indent=2))

if __name__=="__main__": main()
