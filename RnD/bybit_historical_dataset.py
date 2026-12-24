"""Download Bybit Spot 15m candles and derive the requested UTC research timeframes.

This is public market-data collection only. No account credentials or order endpoints.
"""
from __future__ import annotations
import argparse, gzip, json, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.bybit.com/v5/market/kline"
SYMBOLS = ["BTCUSDT","ETHUSDT","BNBUSDT","XRPUSDT","SOLUSDT","DOGEUSDT","ADAUSDT","TRXUSDT","LINKUSDT","LTCUSDT"]
TIMEFRAMES = {"15m":"15min","30m":"30min","1h":"1h","2h":"2h","4h":"4h","6h":"6h","8h":"8h","12h":"12h","1d":"1D"}
BASE_MS = 15 * 60 * 1000

def utc_ms(day: str, next_day: bool = False) -> int:
    d = date.fromisoformat(day) + (timedelta(days=1) if next_day else timedelta())
    return int(datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)

def session_factory():
    s = requests.Session()
    retry = Retry(total=6, connect=6, read=6, backoff_factor=1,
                  status_forcelist=(429,500,502,503,504), allowed_methods=frozenset(["GET"]))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = "AI-Signal-Engine-RnD/1.0"
    return s

def fetch_15m(s: requests.Session, symbol: str, start_ms: int, end_ms: int) -> pd.DataFrame:
    # Bybit returns newest-first; page backwards to avoid gaps at the right boundary.
    end_cursor = end_ms - 1
    rows = {}
    while end_cursor >= start_ms:
        params = {"category":"spot","symbol":symbol,"interval":"15","start":start_ms,
                  "end":end_cursor,"limit":1000}
        response = s.get(BASE_URL, params=params, timeout=45)
        response.raise_for_status()
        payload = response.json()
        if payload.get("retCode") != 0:
            raise RuntimeError(f"Bybit API {payload.get('retCode')}: {payload.get('retMsg')}")
        batch = payload.get("result",{}).get("list",[])
        if not batch:
            break
        oldest = None
        for item in batch:
            ts = int(item[0])
            oldest = ts if oldest is None else min(oldest,ts)
            if start_ms <= ts < end_ms:
                rows[ts] = [float(item[1]),float(item[2]),float(item[3]),float(item[4]),float(item[5])]
        if oldest is None or oldest <= start_ms or oldest >= end_cursor:
            break
        end_cursor = oldest - 1
        time.sleep(0.08)
    if not rows:
        return pd.DataFrame(columns=["open","high","low","close","volume"])
    frame = pd.DataFrame.from_dict(rows, orient="index", columns=["open","high","low","close","volume"])
    frame.index = pd.to_datetime(frame.index, unit="ms", utc=True)
    return frame.sort_index()

def validate(frame: pd.DataFrame, rule: str, expected_start: int, expected_end: int) -> dict[str,Any]:
    if frame.empty:
        return {"status":"FAILED","reason":"EMPTY_DATA","rows":0,"gaps":0}
    bad = (frame[["open","high","low","close","volume"]].isna().any().any()
           or (frame.high < frame.low).any() or (frame.open > frame.high).any()
           or (frame.open < frame.low).any() or (frame.close > frame.high).any()
           or (frame.close < frame.low).any() or (frame.volume < 0).any())
    step = pd.Timedelta(rule)
    gaps = int((frame.index.to_series().diff().dropna() > step).sum())
    dupes = int(frame.index.duplicated().sum())
    first_ms, last_ms = int(frame.index[0].timestamp()*1000), int(frame.index[-1].timestamp()*1000)
    boundary_bad = first_ms != expected_start or last_ms + int(step.total_seconds()*1000) != expected_end
    reason = "INVALID_OHLCV" if bad else ("TIME_GAPS" if gaps else ("DUPLICATES" if dupes else ("INCOMPLETE_BOUNDARIES" if boundary_bad else None)))
    return {"status":"FAILED" if reason else "VALID","reason":reason,"rows":len(frame),"gaps":gaps,"duplicates":dupes,
            "first_timestamp":frame.index[0].isoformat(),"last_timestamp":frame.index[-1].isoformat()}

def collect(out: Path, start: str, end: str):
    start_ms, end_ms = utc_ms(start), utc_ms(end, True)
    # Exclude the current incomplete UTC day, consistently across all timeframes.
    today_ms = utc_ms(datetime.now(timezone.utc).date().isoformat())
    effective_end = min(end_ms, today_ms)
    out.mkdir(parents=True, exist_ok=True)
    s = session_factory()
    manifest = {"provider":"Bybit V5 public Spot market data","market":"spot","source_interval":"15m",
                "start_date":start,"end_date_inclusive":end,"symbols":SYMBOLS,
                "timeframes":list(TIMEFRAMES),"derived_timeframes":["30m","2h","4h","6h","8h","12h","1d"],
                "data_only_no_orders":True,"datasets":{}}
    for symbol in SYMBOLS:
        try:
            base = fetch_15m(s,symbol,start_ms,effective_end)
            for tf, rule in TIMEFRAMES.items():
                frame = base if tf == "15m" else base.resample(rule,origin="epoch",label="left",closed="left").agg(
                    {"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()
                # Drop partial candles at either requested boundary.
                step_ms = int(pd.Timedelta(rule).total_seconds()*1000)
                frame = frame[(frame.index.view("int64")//1_000_000 >= start_ms) &
                              ((frame.index.view("int64")//1_000_000 + step_ms) <= effective_end)]
                quality = validate(frame,rule,start_ms,effective_end) if not frame.empty else {"status":"FAILED","reason":"EMPTY_DATA","rows":0,"gaps":0}
                key=f"{symbol}_{tf}"
                target=out/f"{key}.csv.gz"
                if not frame.empty:
                    export=frame.copy(); export.insert(0,"timestamp",export.index)
                    with gzip.open(target,"wt",encoding="utf-8",newline="") as f: export.to_csv(f,index=False)
                    quality["file"]=target.name
                manifest["datasets"][key]=quality
                print(f"{key}: {quality['status']} ({quality['rows']} candles, {quality['gaps']} gaps)",flush=True)
                (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        except Exception as exc:
            for tf in TIMEFRAMES:
                key=f"{symbol}_{tf}"
                manifest["datasets"][key]={"status":"FAILED","reason":str(exc),"rows":0,"gaps":0}
                print(f"{key}: FAILED ({exc})",flush=True)
                (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    manifest["overall_status"]="VALID" if len(manifest["datasets"])==len(SYMBOLS)*len(TIMEFRAMES) and all(x["status"]=="VALID" for x in manifest["datasets"].values()) else "REVIEW_REQUIRED"
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start",default="2024-01-01")
    p.add_argument("--end",default=date.today().isoformat())
    p.add_argument("--output",default="artifacts/bybit_history")
    a=p.parse_args()
    result=collect(Path(a.output),a.start,a.end)
    print("Dataset status:",result["overall_status"])
    if result["overall_status"]!="VALID": raise SystemExit(2)

if __name__=="__main__": main()
