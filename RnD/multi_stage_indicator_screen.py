"""Sequential stages 3-8 indicator research with bounded beam search and helper filters.
Validation selects; OOS is report-only. Research only: no orders or DNA/production changes.
"""
import argparse, gzip, json
from pathlib import Path
import numpy as np
import pandas as pd
from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.candle_research_runner import _event_sets, TIMEFRAMES, HORIZONS, MIN_EVENTS
from RnD.pair_indicator_screen import helper_masks, family

BEAM_WIDTH = 12
HELPER_BEAM = 8
MIN_STAGE_EVENTS = MIN_EVENTS

def split_stats(mask, signed, bounds):
    out = {}
    for split, (left, right) in bounds.items():
        vals = signed.iloc[left:right][mask.iloc[left:right]].dropna()
        out[split] = {
            "samples": int(len(vals)),
            "mean_forward_return": float(vals.mean()) if len(vals) else None,
            "median_forward_return": float(vals.median()) if len(vals) else None,
            "hit_rate": float((vals > 0).mean()) if len(vals) else None,
        }
    return out

def rank_key(row):
    m = row["metrics"]["validation"]
    return (m["median_forward_return"] is not None,
            m["median_forward_return"] if m["median_forward_return"] is not None else -1,
            m["samples"])

def eligible(m):
    return min(m["train"]["samples"], m["validation"]["samples"]) >= MIN_STAGE_EVENTS

def read_stage2(root):
    result = {}
    for p in Path(root).glob("*.json.gz"):
        try:
            with gzip.open(p, "rt", encoding="utf-8") as f: result[p.name] = json.load(f)
        except Exception as e:
            raise RuntimeError(f"Cannot read stage-2 file {p}: {e}")
    if not result: raise RuntimeError(f"No stage-2 gzip JSON files in {root}")
    return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/historical/binance_vision_100_all")
    ap.add_argument("--stage2", default="data/research/stage2")
    ap.add_argument("--output", default="data/research/multi_stage")
    args = ap.parse_args()
    stage2 = read_stage2(args.stage2)
    manifest = json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols = [str(x).upper() for x in manifest["symbols"]]
    reader = CanonicalCandleReader(args.root, market="CRYPTO", asset_class="CRYPTO", provider="BINANCE_SPOT")
    outdir = Path(args.output); outdir.mkdir(parents=True, exist_ok=True)
    status, global_counts = [], {str(s): {"scopes_done":0,"errors":0} for s in range(3,9)}

    for symbol in symbols:
      for tf in TIMEFRAMES:
        key = f"{symbol}_{tf}.json.gz"
        try:
          if key not in stage2: raise RuntimeError("Missing matching stage-2 artifact file")
          base = stage2[key]
          if base.get("status") != "DONE": raise RuntimeError("Stage-2 scope not DONE")
          frame = pd.DataFrame(reader.load_candles(symbol, tf, validate_gaps=True))
          frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
          n=len(frame)
          if n < 250: raise RuntimeError("Insufficient candles")
          a,b=int(n*.6),int(n*.8)
          events=_event_sets(frame)
          helpers=helper_masks(frame)
          masks={name: {d: x[d].fillna(False).astype(bool) for d in ("BUY","SELL")} for name,x in events.items()}
          close=frame["close"]
          scope_result={}
          for direction in ("BUY","SELL"):
            for horizon in HORIZONS:
              sk=f"{direction}_{horizon}"
              seed=base["results"].get(sk,{})
              selected=seed.get("selected_single_variants_by_family",{})
              variants={fam:[v for v in vals if v in masks] for fam,vals in selected.items()}
              variants={k:v for k,v in variants.items() if v}
              if not variants: 
                scope_result[sk]={"status":"NO_SELECTED_SINGLE_VARIANTS"}; continue
              signed=close.shift(-horizon)/close-1
              if direction=="SELL": signed=-signed
              bounds={"train":(0,max(0,a-horizon)),"validation":(a,max(a,b-horizon)),"oos":(b,max(b,n-horizon))}
              seeds=[]
              for p in seed.get("pairs",[]):
                inds=p.get("indicators",[])
                if len(inds)==2 and all(x in masks for x in inds):
                  seeds.append({"indicators":inds,"helper_filter":None})
              # Carry the strongest helper-enriched pair candidates forward as independent branches.
              for p in seed.get("pair_plus_helpers",[]):
                inds=p.get("indicators",[]); h=p.get("helper_filter")
                if len(inds)==2 and all(x in masks for x in inds) and h in helpers:
                  seeds.append({"indicators":inds,"helper_filter":h})
              def evaluate(c):
                mask=masks[c["indicators"][0]][direction].copy()
                for ind in c["indicators"][1:]: mask &= masks[ind][direction]
                if c.get("helper_filter"): mask &= helpers[c["helper_filter"]].fillna(False).astype(bool)
                m=split_stats(mask,signed,bounds)
                return {**c,"metrics":m}
              seed_rows=[evaluate(c) for c in seeds]
              seed_rows=[x for x in seed_rows if eligible(x["metrics"])]
              seed_rows.sort(key=rank_key,reverse=True)
              # Stage 3 begins from validation-ranked pairs; cap to keep search tractable.
              beam=seed_rows[:BEAM_WIDTH] + [x for x in seed_rows if x.get("helper_filter")][:HELPER_BEAM]
              stage_outputs={}
              for stage in range(3,9):
                expanded=[]
                seen=set()
                for parent in beam:
                  used={family(x) for x in parent["indicators"]}
                  for fam, names in variants.items():
                    if fam in used: continue
                    for name in names:
                      inds=parent["indicators"]+[name]
                      signature=(tuple(inds),parent.get("helper_filter"))
                      if signature in seen: continue
                      seen.add(signature)
                      candidate={"indicators":inds,"families":[family(x) for x in inds],
                                 "helper_filter":parent.get("helper_filter"),"stage":stage}
                      row=evaluate(candidate)
                      if eligible(row["metrics"]): expanded.append(row)
                      # Test each helper independently; never stack arbitrary helpers.
                      if parent.get("helper_filter") is None:
                        for hn,hmask in helpers.items():
                          hc={**candidate,"helper_filter":hn}
                          hr=evaluate(hc)
                          if eligible(hr["metrics"]): expanded.append(hr)
                # deduplicate and rank strictly on validation; OOS is not part of rank.
                unique={}
                for row in expanded:
                  sig=(tuple(row["indicators"]),row.get("helper_filter"))
                  if sig not in unique or rank_key(row)>rank_key(unique[sig]): unique[sig]=row
                ranked=sorted(unique.values(),key=rank_key,reverse=True)
                stage_outputs[str(stage)]={
                  "candidate_count":len(ranked),
                  "top_candidates":ranked[:max(BEAM_WIDTH,HELPER_BEAM)],
                  "selection":"VALIDATION_ONLY; OOS_REPORT_ONLY",
                  "beam_width":BEAM_WIDTH,
                }
                # Keep best base and helper candidates in a bounded beam for the next stage.
                base_rows=[x for x in ranked if not x.get("helper_filter")][:BEAM_WIDTH]
                helper_rows=[x for x in ranked if x.get("helper_filter")][:HELPER_BEAM]
                beam=base_rows+helper_rows
                if not beam: break
              scope_result[sk]={"stages":stage_outputs}
          with gzip.open(outdir/f"{symbol}_{tf}.json.gz","wt",encoding="utf-8") as f:
            json.dump({"status":"DONE","symbol":symbol,"timeframe":tf,"candle_count":n,"results":scope_result},f,allow_nan=False)
          status.append({"symbol":symbol,"timeframe":tf,"status":"DONE","candles":n})
        except Exception as e:
          status.append({"symbol":symbol,"timeframe":tf,"status":"ERROR","error":f"{type(e).__name__}: {e}"})
    for s in range(3,9):
      done=sum(x["status"]=="DONE" for x in status)
      global_counts[str(s)]={"stage":s,"scopes_processed":done,"total_scopes":len(status)}
    (outdir/"status.json").write_text(json.dumps(status,indent=2))
    summary={"pipeline":"SEQUENTIAL_STAGES_3_TO_8","scope":{"symbols":symbols,"timeframes":TIMEFRAMES,"directions":["BUY","SELL"],"horizons":HORIZONS},
      "stages":[3,4,5,6,7,8],"execution_order":"3 then 4 then 5 then 6 then 7 then 8; each stage waits for prior stage in same job",
      "beam_width":BEAM_WIDTH,"helper_filters":"10 helpers tested independently; one helper per candidate; no arbitrary helper stacking",
      "selection_policy":"Train/validation minimum sample gate; validation-only ranking; OOS held out from selection",
      "valid_symbol_timeframe_scopes":sum(x["status"]=="DONE" for x in status),"rejected_scopes":sum(x["status"]!="DONE" for x in status),
      "stage_scope_counts":global_counts,"research_only":True,"dna_transfer":"Requires explicit user approval; no automatic transfer",
      "orders_or_production_changes":False,"data_source":"Canonical Binance Spot crypto archive only; no synthetic/backfilled candles"}
    (outdir/"summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
