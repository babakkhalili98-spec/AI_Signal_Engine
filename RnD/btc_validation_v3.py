"""Research-only validation of BTC family combinations; no live orders."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from RnD import btc_fourplus_3y as v2
from RnD.usdm_futures_btc_research import load_candles, make_returns, FEE_SLIPPAGE_PCT
from RnD.research_quality_v3 import nonoverlap_indices, equity_stats

def summarize(indices, returns, times):
    ix=np.asarray(indices,dtype=int)
    r=returns[ix]
    stats=equity_stats(r)
    stats["mean_pct"]=float(r.mean()) if len(r) else None
    stats["win_pct"]=float((r>0).mean()*100) if len(r) else None
    gain=float(r[r>0].sum()); loss=float(-r[r<0].sum())
    stats["profit_factor"]=gain/loss if loss else None
    def periods(freq):
        result={}
        if not len(ix): return result
        labels=times.iloc[ix].dt.strftime(freq).to_numpy()
        for label in sorted(set(labels)):
            result[label]=equity_stats(r[labels==label])
        return result
    stats["monthly"]=periods("%Y-%m")
    stats["yearly"]=periods("%Y")
    return stats

def main():
    # Rebuild the screen on this run; OOS is not used to select candidates.
    v2.main()
    path=Path("data/research/usdm_btc")
    report=json.loads((path/"btc_fourplus_3y.json").read_text())
    out={"research_only":True,"selection":"validation median, then sample size; top 3 per direction/horizon/size; OOS untouched by ranking",
         "method":"non-overlapping sequential full-equity trades, no leverage; entry next open; exit horizon close; cost deducted per trade; not a portfolio simulation",
         "limitations":["Funding and liquidation not modeled","No intratrade drawdown or stop loss modeled","Monthly/yearly returns attributed to signal month, not mark-to-market","Annualized results are not forecasts","Multiple testing and family OR aggregation can overfit","OOS is only final 20% and previously inspected; not a fresh holdout"],"timeframes":{}}
    for tf in v2.TFS:
        d=load_candles(tf,v2.START,v2.END,Path("data/usdm_futures/BTCUSDT"))
        n=len(d); a=int(n*.6); b=int(n*.8)
        sig=v2.signals(d,tf); helpers=v2.helper_masks(d)
        times=pd.to_datetime(d.open_time,unit="ms",utc=True)
        groups={}
        for key,rows in report["timeframes"][tf]["combination_sizes"].items():
            # Base candidates only, so helpers do not duplicate families.
            candidates=[q for q in rows if q["helper"]=="NO_HELPER"]
            candidates.sort(key=lambda q:(q["validation"]["median_pct"] if q["validation"]["median_pct"] is not None else -1e9,q["validation"]["n"]),reverse=True)
            selected=candidates[:3]; results=[]
            for q in selected:
                side=q["direction"]; hor=q["horizon"]; di=0 if side=="BUY" else 1
                masks=[]
                for fam in q["families"]:
                    m=np.zeros(n,dtype=bool)
                    for z in sig.values():
                        if z[0]==fam: m |= z[1+di]
                    masks.append(m)
                mask=v2.combine_family_masks(masks,q["confirmation"]["window_bars"])
                raw=make_returns(d,hor)
                ret=(raw if di==0 else -raw)-FEE_SLIPPAGE_PCT
                row={k:q[k] for k in ("families","direction","horizon","confirmation","train","validation","oos")}
                row["nonoverlap"]={}
                for label,start,end in (("train",0,a-hor),("validation",a+hor,b-hor),("oos",b+hor,n-hor),("full_descriptive",0,n-hor)):
                    ix=np.flatnonzero(mask[start:end]&np.isfinite(ret[start:end]))+start
                    ix=nonoverlap_indices(ix,hor)
                    row["nonoverlap"][label]=summarize(ix,ret,times)
                results.append(row)
            groups[key]=results
        out["timeframes"][tf]=groups
    (path/"btc_validation_v3.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("REPORT",path/"btc_validation_v3.json",flush=True)
if __name__=="__main__": main()
