"""Small BTC parameter sweep; research only. No production changes."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import numpy as np
from RnD.usdm_futures_btc_research import load_candles, make_returns, metric, cross_up, cross_dn, FEE_SLIPPAGE_PCT

def signals(d):
    c=d.close
    out={}
    for n in (10,14,21):
        delta=c.diff()
        gain=delta.clip(lower=0).ewm(alpha=1/n,adjust=False).mean()
        loss=(-delta.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean()
        r=100-100/(1+gain/loss.replace(0,np.nan))
        for low,high in ((25,75),(30,70),(35,65)):
            out[f"RSI_{n}_{low}_{high}"]=(cross_up(r,low),cross_dn(r,high))
    median=(d.high+d.low)/2
    for fast,slow in ((5,34),(5,30),(8,34),(10,50)):
        ao=median.rolling(fast).mean()-median.rolling(slow).mean()
        out[f"AO_{fast}_{slow}"]=(cross_up(ao,0),cross_dn(ao,0))
    for fast,slow in ((5,20),(10,30),(20,50),(8,21)):
        a=c.ewm(span=fast,adjust=False).mean()
        b=c.ewm(span=slow,adjust=False).mean()
        out[f"EMA_{fast}_{slow}"]=(cross_up(a,b),cross_dn(a,b))
    return {k:tuple(x.fillna(False).to_numpy(bool) for x in v) for k,v in out.items()}

def main():
    end=datetime.now(timezone.utc).date().isoformat()
    result={"symbol":"BTCUSDT","market":"USD-M","horizon_bars":3,"fee_slippage_pct":FEE_SLIPPAGE_PCT,"split":"60/20/20 chronological; 3-bar purge","selection":"validation median, min 30 train and validation events; OOS not used for selection","timeframes":{}}
    for tf in ("1h","4h","1d"):
        d=load_candles(tf,"2024-01-01",end,Path("data/usdm_futures/BTCUSDT"))
        n=len(d); a=int(n*.6); b=int(n*.8); sig=signals(d); ret=make_returns(d,3)
        rows=[]
        for direction in (0,1):
            r=(ret if direction==0 else -ret)-FEE_SLIPPAGE_PCT
            for name,masks in sig.items():
                m=masks[direction]
                tr=metric(m,r,0,a-3); va=metric(m,r,a+3,b-3)
                rows.append({"name":name,"family":name.split("_")[0],"direction":("BUY","SELL")[direction],"train":tr,"validation":va,"eligible":tr["n"]>=30 and va["n"]>=30})
        # Select one per family and direction using validation only, then evaluate OOS.
        for direction in ("BUY","SELL"):
            for family in ("RSI","AO","EMA"):
                eligible=[x for x in rows if x["direction"]==direction and x["family"]==family and x["eligible"]]
                if not eligible: continue
                best=max(eligible,key=lambda x:x["validation"]["median_pct"])
                idx=0 if direction=="BUY" else 1
                r=(ret if idx==0 else -ret)-FEE_SLIPPAGE_PCT
                best["selected"]=True
                best["oos"]=metric(sig[best["name"]][idx],r,b+3,n-3)
        result["timeframes"][tf]={"candles":n,"first":str(d.open_time.iloc[0]),"last":str(d.open_time.iloc[-1]),"rows":rows}
    out=Path("data/research/usdm_btc/parameter_pilot.json")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__": main()
