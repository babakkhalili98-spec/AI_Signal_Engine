"""Compare locally aggregated OHLCV with official Binance Spot archives."""
import io, json, zipfile
from pathlib import Path
import pandas as pd
import requests

ROOT=Path("data/historical/binance_vision_100_all")
TFS=["30m","1h","2h","4h","6h","8h","12h","1d"]
SYMS=["BTCUSDT","ETHUSDT","SOLUSDT"]
START=pd.Timestamp("2025-01-01",tz="UTC").timestamp()
END=pd.Timestamp("2025-02-01",tz="UTC").timestamp()
report=[]
for sym in SYMS:
    for tf in TFS:
        row={"symbol":sym,"timeframe":tf}
        try:
            url=f"https://data.binance.vision/data/spot/monthly/klines/{sym}/{tf}/{sym}-{tf}-2025-01.zip"
            response=requests.get(url,timeout=90)
            response.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(response.content)) as z:
                name=next(n for n in z.namelist() if n.endswith(".csv"))
                raw=pd.read_csv(z.open(name),header=None)
            official=raw.iloc[:,:6].copy()
            official.columns=["timestamp","open","high","low","close","volume"]
            official=official.apply(pd.to_numeric,errors="coerce").dropna()
            ts=official.timestamp
            official["timestamp"]=ts.map(lambda x: int(x//1000000 if x>1e14 else x//1000 if x>1e11 else x))
            local=pd.read_csv(ROOT/"datasets"/f"{sym}_{tf}.csv.gz")
            local["timestamp"]=pd.to_numeric(local.timestamp)
            a=local[(local.timestamp>=START)&(local.timestamp<END)]
            b=official[(official.timestamp>=START)&(official.timestamp<END)]
            cols=["open","high","low","close","volume"]
            merged=a.merge(b,on="timestamp",suffixes=("_local","_official"),how="outer",indicator=True,validate="one_to_one")
            import numpy as np
            mismatch=merged["_merge"].ne("both")
            for c in cols:
                mismatch |= ~np.isclose(merged[c+"_local"],merged[c+"_official"],rtol=1e-8,atol=1e-8,equal_nan=False)
            row.update(local_rows=len(a),official_rows=len(b),mismatches=int(mismatch.sum()),pass_test=bool(len(b)>0 and not mismatch.any()))
        except Exception as e:
            row.update(pass_test=False,error=str(e))
        report.append(row)
out=Path("data/historical/binance_aggregation_validation.json")
out.write_text(json.dumps({"period":"2025-01","results":report,"passed":all(x["pass_test"] for x in report)},indent=2))
print(out.read_text())
if not all(x["pass_test"] for x in report):
    raise SystemExit(1)
