"""One independent R&D combination stage per invocation (stages 3-8).
Each run consumes only the immediately preceding stage artifact.
Validation ranks; OOS is report-only. No DNA/production changes or orders.
"""
import argparse, gzip, json
from pathlib import Path
import pandas as pd
from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.candle_research_runner import _event_sets, TIMEFRAMES, HORIZONS, MIN_EVENTS
from RnD.pair_indicator_screen import helper_masks, family

BEAM_WIDTH = 12
HELPER_BEAM = 8

def split_stats(mask, signed, bounds):
    out={}
    for split,(left,right) in bounds.items():
        vals=signed.iloc[left:right][mask.iloc[left:right]].dropna()
        out[split]={"samples":int(len(vals)),
          "mean_forward_return":float(vals.mean()) if len(vals) else None,
          "median_forward_return":float(vals.median()) if len(vals) else None,
          "hit_rate":float((vals>0).mean()) if len(vals) else None}
    return out

def rank_key(row, stage):
    # Validation is touched only once, at the final stage.
    m=row["metrics"]["validation" if stage == 8 else "train"]
    return (m["median_forward_return"] is not None,
      m["median_forward_return"] if m["median_forward_return"] is not None else -1,
      m["samples"])

def eligible(metrics, stage):
    if metrics["train"]["samples"] < MIN_EVENTS:
        return False
    return stage != 8 or metrics["validation"]["samples"] >= MIN_EVENTS

def read_inputs(root):
    data={}
    for p in Path(root).glob("*.json.gz"):
        with gzip.open(p,"rt",encoding="utf-8") as f: data[p.name]=json.load(f)
    if not data: raise RuntimeError(f"No input gzip JSON files in {root}")
    return data

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stage",type=int,required=True,choices=range(3,9))
    ap.add_argument("--root",default="data/historical/binance_vision_100_all")
    ap.add_argument("--input",required=True)
    ap.add_argument("--output",required=True)
    ap.add_argument("--symbols",nargs="*")
    ap.add_argument("--start",default="2024-01-01")
    ap.add_argument("--end",default=None)
    args=ap.parse_args()
    inputs=read_inputs(args.input)
    manifest=json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols=[str(x).upper() for x in (args.symbols or manifest["symbols"])]
    reader=CanonicalCandleReader(args.root,market="CRYPTO",asset_class="CRYPTO",provider="BINANCE_SPOT")
    outdir=Path(args.output); outdir.mkdir(parents=True,exist_ok=True)
    statuses=[]; totals={"input_candidates":0,"eligible_candidates":0,"no_input_groups":0,"no_parent_candidate_groups":0,"no_remaining_family_variant_groups":0,"candidate_evaluations":0,"insufficient_sample_candidates":0}
    for symbol in symbols:
      for tf in TIMEFRAMES:
        filename=f"{symbol}_{tf}.json.gz"
        try:
          if filename not in inputs: raise RuntimeError("Missing previous-stage scope artifact")
          prev=inputs[filename]
          if prev.get("status")!="DONE": raise RuntimeError("Previous-stage scope not DONE")
          frame=pd.DataFrame(reader.load_candles(symbol,tf,start=args.start,end=args.end,validate_gaps=True))
          frame=frame.sort_values("timestamp",kind="stable").reset_index(drop=True); n=len(frame)
          if n<250: raise RuntimeError("Insufficient candles")
          a,b=int(n*.6),int(n*.8)
          events=_event_sets(frame); helpers=helper_masks(frame)
          masks={name:{d:x[d].fillna(False).astype(bool) for d in ("BUY","SELL")} for name,x in events.items()}
          close=frame["close"]; results={}
          prev_results=prev.get("results",{})
          for direction in ("BUY","SELL"):
            for horizon in HORIZONS:
              sk=f"{direction}_{horizon}"; prev_group=prev_results.get(sk,{})
              if args.stage==3:
                selected=prev_group.get("selected_single_variants_by_family",{})
                seeds=[]
                for p in prev_group.get("pairs",[]):
                  inds=p.get("indicators",[])
                  if len(inds)==2: seeds.append({"indicators":sorted(inds),"helper_filter":None})
                for p in prev_group.get("pair_plus_helpers",[]):
                  inds=p.get("indicators",[]); h=p.get("helper_filter")
                  if len(inds)==2 and h in helpers: seeds.append({"indicators":sorted(inds),"helper_filter":h})
              else:
                selected=prev_group.get("selected_single_variants_by_family",{})
                seeds=prev_group.get("top_candidates",[])
              variants={fam:[v for v in vals if v in masks] for fam,vals in selected.items()}
              variants={k:v for k,v in variants.items() if v}
              if not seeds or not variants:
                reason="NO_PARENT_CANDIDATES" if not seeds else "NO_REMAINING_FAMILY_VARIANTS"
                results[sk]={"status":reason,"stage":args.stage,"candidate_count":0,"top_candidates":[],
                  "input_candidate_count":len(seeds),"available_family_count":len(variants),
                  "used_families":sorted({family(x) for c in seeds for x in c.get("indicators",[])})}
                totals["no_input_groups"]+=1
                totals["no_parent_candidate_groups"]+=int(not seeds)
                totals["no_remaining_family_variant_groups"]+=int(bool(seeds) and not variants)
                continue
              totals["input_candidates"]+=len(seeds)
              signed=close.shift(-horizon)/close-1
              if direction=="SELL": signed=-signed
              bounds={"train":(0,max(0,a-horizon)),"validation":(a,max(a,b-horizon)),"oos":(b,max(b,n-horizon))}
              def evaluate(c):
                totals["candidate_evaluations"]+=1
                inds=c["indicators"]
                if len(inds)!=args.stage or any(x not in masks for x in inds): return None
                mask=masks[inds[0]][direction].copy()
                for ind in inds[1:]: mask &= masks[ind][direction]
                helper=c.get("helper_filter")
                if helper:
                  if helper not in helpers: return None
                  mask &= helpers[helper].fillna(False).astype(bool)
                m=split_stats(mask,signed,bounds)
                if not eligible(m,args.stage):
                  totals["insufficient_sample_candidates"]+=1
                  return None
                return {**c,"indicators":sorted(inds),"stage":args.stage,"families":[family(x) for x in sorted(inds)],"metrics":m}
              expanded=[]; seen=set()
              for parent in seeds:
                inds=parent.get("indicators",[])
                if len(inds)!=args.stage-1: continue
                used={family(x) for x in inds}
                for fam,names in variants.items():
                  if fam in used: continue
                  for name in names:
                    newinds=sorted(inds+[name])
                    sig=(tuple(newinds),parent.get("helper_filter"))
                    if sig not in seen:
                      seen.add(sig); row=evaluate({"indicators":newinds,"helper_filter":parent.get("helper_filter")})
                      if row: expanded.append(row)
                    # Helper filters are independent branches; never stack helpers.
                    if parent.get("helper_filter") is None:
                      for hn in helpers:
                        hs=(tuple(sorted(newinds)),hn)
                        if hs in seen: continue
                        seen.add(hs); row=evaluate({"indicators":newinds,"helper_filter":hn})
                        if row: expanded.append(row)
              unique={}
              for row in expanded:
                sig=(tuple(row["indicators"]),row.get("helper_filter"))
                if sig not in unique or rank_key(row,args.stage)>rank_key(unique[sig],args.stage): unique[sig]=row
              ranked=sorted(unique.values(),key=lambda row:rank_key(row,args.stage),reverse=True)
              base=[x for x in ranked if not x.get("helper_filter")][:BEAM_WIDTH]
              helper=[x for x in ranked if x.get("helper_filter")][:HELPER_BEAM]
              beam=base+helper
              totals["eligible_candidates"]+=len(ranked)
              results[sk]={"status":"DONE" if ranked else "NO_ELIGIBLE_CANDIDATES",
                "stage":args.stage,"selected_single_variants_by_family":selected,
                "input_candidate_count":len(seeds),"candidate_count":len(ranked),
                "top_candidates":beam,"selection":"VALIDATION_ONLY; OOS_REPORT_ONLY",
                "minimum_events_each_train_validation":MIN_EVENTS}
          with gzip.open(outdir/filename,"wt",encoding="utf-8") as f:
            json.dump({"status":"DONE","stage":args.stage,"symbol":symbol,"timeframe":tf,
              "candle_count":n,"first_timestamp":int(frame["timestamp"].iloc[0]),"last_timestamp":int(frame["timestamp"].iloc[-1]),"date_range":{"start_inclusive":args.start,"end_exclusive":args.end},"results":results},f,allow_nan=False)
          statuses.append({"symbol":symbol,"timeframe":tf,"status":"DONE","candles":n})
        except Exception as e:
          statuses.append({"symbol":symbol,"timeframe":tf,"status":"ERROR","error":f"{type(e).__name__}: {e}"})
    (outdir/"status.json").write_text(json.dumps(statuses,indent=2))
    summary={"stage":args.stage,"input_stage":args.stage-1,"execution":"ONE_STAGE_PER_JOB",
      "scopes_processed":sum(x["status"]=="DONE" for x in statuses),"scope_errors":sum(x["status"]!="DONE" for x in statuses),
      **totals,"beam_width":BEAM_WIDTH,"helper_beam":HELPER_BEAM,
      "helpers":"10 helper filters tested independently; max one helper per candidate",
      "selection_policy":"Train-only screening/ranking in stages 3-7; validation gate/ranking only at stage 8; OOS held out", 
      "date_range":{"start_inclusive":args.start,"end_exclusive":args.end},
      "indicator_variants":"Only Stage-2 selected single-indicator variants (from standalone-qualified families) are expanded",
      "research_only":True,"dna_transfer":"Requires explicit user approval; none performed",
      "orders_or_production_changes":False,"data_source":"Canonical Binance Spot archive only"}
    (outdir/"summary.json").write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2))

if __name__=="__main__": main()
