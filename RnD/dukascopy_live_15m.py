"""Incremental Dukascopy 15m bid candles, research only; no trading."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
from RnD.dukascopy_historical_dataset import load_catalog, run_download, atomic_gzip_csv, save_json

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data/historical/dukascopy")
    p.add_argument("--start",default="2026-12-24")
    a=p.parse_args()
    root=Path(a.root)
    _, instruments=load_catalog(Path("RnD/dukascopy_market_universe.json"))
    now=datetime.now(timezone.utc)
    cutoff=int(now.timestamp())//900*900
    start=datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc)
    end=(now+timedelta(days=1)).date().isoformat()
    cache=root/".cache"; cache.mkdir(parents=True,exist_ok=True)
    status={"updated_at":now.isoformat(),"closed_before_utc":cutoff,"results":[]}
    for item in instruments:
        inst=item["instrument"]; cat=item["category"]
        try:
            frame=run_download(inst,a.start,end,root,cache,1800)
            required=["timestamp","open","high","low","close","volume"]
            frame=frame[required].copy()
            for col in required: frame[col]=pd.to_numeric(frame[col],errors="coerce")
            frame=frame.dropna()
            if len(frame) and frame.timestamp.max()>10**14: frame.timestamp=frame.timestamp//1000
            elif len(frame) and frame.timestamp.max()>10**11: frame.timestamp=frame.timestamp//1000
            frame.timestamp=frame.timestamp.astype("int64")
            frame=frame[(frame.timestamp>=int(start.timestamp())) & (frame.timestamp<cutoff)]
            frame=frame.drop_duplicates("timestamp").sort_values("timestamp")
            if len(frame) and ((frame.timestamp%900!=0).any() or
                (frame[["open","high","low","close"]]<=0).any().any() or
                (frame.high<frame[["open","low","close"]].max(axis=1)).any() or
                (frame.low>frame[["open","high","close"]].min(axis=1)).any()):
                raise ValueError("Invalid OHLC or timestamp")
            # Daily delta files are merged, never replace historical base.
            dates=pd.to_datetime(frame.timestamp,unit="s",utc=True).dt.strftime("%Y-%m-%d")
            for day, group in frame.groupby(dates):
                path=root/"live"/cat/inst/(day+".csv.gz")
                if path.exists():
                    old=pd.read_csv(path)
                    group=pd.concat([old,group]).drop_duplicates("timestamp",keep="last").sort_values("timestamp")
                atomic_gzip_csv(group,path)
            status["results"].append({"instrument":inst,"category":cat,"status":"OK" if len(frame) else "NO_CLOSED_BARS","rows":len(frame)})
        except Exception as exc:
            status["results"].append({"instrument":inst,"category":cat,"status":"ERROR","error":str(exc)})
        save_json(root/"live_status.json",status)
    print("Completed",len(status["results"]),"instruments; errors",sum(x["status"]=="ERROR" for x in status["results"]))
if __name__=="__main__": main()
