"""Independent BTC chart structure pilot, rolling 3 years, 1h and 4h."""
from pathlib import Path
from datetime import datetime, timezone
import json
import pandas as pd
from RnD.btc_chart_structure_pilot import events
from RnD.usdm_futures_btc_research import load_candles, make_returns, metric, FEE_SLIPPAGE_PCT

def main():
    end=pd.Timestamp(datetime.now(timezone.utc).date())
    start=end-pd.DateOffset(years=3)
    result={"research_only":True,"symbol":"BTCUSDT","start":str(start.date()),"end_exclusive":str(end.date()),"timeframes":{},"cost_pct":FEE_SLIPPAGE_PCT,"horizon_bars":3,"split":"60/20/20 chronological, 3-bar purge","selection":"all configurations reported; OOS not used for selection"}
    for tf in ("1h","4h"):
        d=load_candles(tf,str(start.date()),str(end.date()),Path("data/usdm_futures/BTCUSDT"))
        n=len(d); a=int(n*.6); b=int(n*.8); horizon=3
        ret=make_returns(d,horizon); rows=[]
        for lookback in (20,50):
            for window in (3,5,10):
                for name,mask in events(d,lookback,window).items():
                    r=(ret if name.startswith("BUY") else -ret)-FEE_SLIPPAGE_PCT
                    rows.append({"lookback":lookback,"window":window,"event":name,
                        "train":metric(mask,r,0,a-horizon),
                        "validation":metric(mask,r,a+horizon,b-horizon),
                        "oos":metric(mask,r,b+horizon,n-horizon)})
        result["timeframes"][tf]={"candles":n,"first_open":str(pd.to_datetime(d.open_time.iloc[0],unit="ms",utc=True)),"last_open":str(pd.to_datetime(d.open_time.iloc[-1],unit="ms",utc=True)),"rows":rows}
    p=Path("data/research/usdm_btc/chart_structure_3y.json")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,indent=2,allow_nan=False))
    print("Research report:",p)
if __name__=="__main__": main()
