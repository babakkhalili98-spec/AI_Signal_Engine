"""Research only: causal chart breakout/retest events, not production DNA."""
from pathlib import Path
from datetime import datetime, timezone
import json
import numpy as np
from RnD.usdm_futures_btc_research import load_candles, make_returns, metric, FEE_SLIPPAGE_PCT

def events(d, lookback, window):
    # Levels use only completed candles before the breakout.
    high=d.high.shift(1).rolling(lookback).max().to_numpy()
    low=d.low.shift(1).rolling(lookback).min().to_numpy()
    c=d.close.to_numpy(); h=d.high.to_numpy(); l=d.low.to_numpy()
    out={k:np.zeros(len(d),dtype=bool) for k in ("BUY_break","SELL_break","BUY_retest","SELL_retest")}
    for side in (1,-1):
        level=None; born=-1
        for i in range(lookback,len(d)):
            if level is not None:
                if i-born>window or (side==1 and c[i]<level) or (side==-1 and c[i]>level):
                    level=None
                elif i>born and ((side==1 and l[i]<=level and c[i]>level) or (side==-1 and h[i]>=level and c[i]<level)):
                    out[("BUY" if side==1 else "SELL")+"_retest"][i]=True
                    level=None
            boundary=high[i] if side==1 else low[i]
            if (side==1 and c[i]>boundary) or (side==-1 and c[i]<boundary):
                out[("BUY" if side==1 else "SELL")+"_break"][i]=True
                level=boundary; born=i
    return out

def main():
    end=datetime.now(timezone.utc).date().isoformat()
    result={"research_only":True,"symbol":"BTCUSDT","method":"causal prior-range breakout and subsequent retest; next open entry; 3-bar exit; costs illustrative","rows":[]}
    for tf in ("1h","4h","1d"):
        d=load_candles(tf,"2024-01-01",end,Path("data/usdm_futures/BTCUSDT"))
        n=len(d); a=int(n*.6); b=int(n*.8); horizon=3
        ret=make_returns(d,horizon)
        for lookback in (20,50):
            for window in (3,5,10):
                masks=events(d,lookback,window)
                for name,mask in masks.items():
                    r=(ret if name.startswith("BUY") else -ret)-FEE_SLIPPAGE_PCT
                    result["rows"].append({"tf":tf,"lookback":lookback,"window":window,"event":name,
                        "train":metric(mask,r,0,a-horizon),
                        "validation":metric(mask,r,a+horizon,b-horizon),
                        "oos":metric(mask,r,b+horizon,n-horizon)})
    p=Path("data/research/usdm_btc/chart_structure_pilot.json")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,indent=2,allow_nan=False))
    print("Research report:",p)
if __name__=="__main__": main()
