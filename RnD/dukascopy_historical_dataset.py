"""Resumable Dukascopy 15m historical collector for FX, commodities, indices and equities."""
from __future__ import annotations
import argparse, gzip, json, math, subprocess, time
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import pandas as pd

TIMEFRAMES = {
    "30m": ("30min", 2),
    "1h": ("1h", 4),
    "2h": ("2h", 8),
    "4h": ("4h", 16),
    "6h": ("6h", 24),
    "8h": ("8h", 32),
    "12h": ("12h", 48),
    "1d": ("1D", None),
}
PROVIDER = "Dukascopy public data via dukascopy-node v1.52.0"
STEP_SECONDS = 900

def load_catalog(path: Path):
    d=json.loads(path.read_text())
    instruments=[]
    for category,items in d["instruments"].items():
        for instrument in items:
            instruments.append({"category":category,"instrument":instrument})
    return d,instruments

def save_json(path: Path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,indent=2))
    tmp.replace(path)

def load_manifest(root: Path,catalog,instruments,start,end):
    p=root/"progress.json"
    if p.exists():
        m=json.loads(p.read_text())
        if m.get("provider")!=PROVIDER:
            raise RuntimeError("Provider mismatch; refusing to mix sources.")
        if m.get("start_date")!=start or m.get("instrument_ids")!=[x["instrument"] for x in instruments]:
            raise RuntimeError("Catalog or date range differs from the existing checkpoint.")
        return m
    return {
        "provider":PROVIDER,
        "source_interval":"15m",
        "derived_timeframes":list(TIMEFRAMES),
        "price_side":"bid",
        "volume_units":"units",
        "volume_semantics":"Provider-reported volume; for FX and CFDs this is tick/provider volume, not consolidated exchange volume.",
        "start_date":start,
        "requested_end_date_inclusive":end,
        "instrument_ids":[x["instrument"] for x in instruments],
        "categories":catalog["instruments"],
        "files_done":[],
        "errors":[],
        "instrument_quality":{},
        "status":"COLLECTING",
        "data_only_no_orders":True,
    }

def atomic_gzip_csv(frame: pd.DataFrame,path: Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with gzip.open(tmp,"wt",encoding="utf-8",newline="") as f:
        frame.to_csv(f,index=False)
    tmp.replace(path)

def validate_and_derive(frame: pd.DataFrame,root: Path,category: str,instrument: str,start_ts: int,end_ts: int):
    required=["timestamp","open","high","low","close","volume"]
    if any(c not in frame.columns for c in required):
        raise RuntimeError(f"CSV missing required fields: {frame.columns.tolist()}")
    frame=frame[required].copy()
    frame["timestamp"]=pd.to_numeric(frame["timestamp"],errors="coerce")
    for col in ["open","high","low","close","volume"]:
        frame[col]=pd.to_numeric(frame[col],errors="coerce")
    frame=frame.dropna(subset=required)
    frame["timestamp"]=frame["timestamp"].astype("int64")
    if len(frame) and frame["timestamp"].max()>10**14:
        frame["timestamp"]=frame["timestamp"]//1000
    elif len(frame) and frame["timestamp"].max()>10**11:
        frame["timestamp"]=frame["timestamp"]//1000
    frame=frame[(frame.timestamp>=start_ts)&(frame.timestamp<end_ts)]
    duplicate_count=int(frame.duplicated("timestamp").sum())
    frame=frame.drop_duplicates("timestamp",keep="last").sort_values("timestamp").reset_index(drop=True)
    if frame.empty:
        raise RuntimeError("No 15m candles returned in the requested date range.")
    alignment_ok=bool((frame.timestamp.mod(STEP_SECONDS)==0).all())
    vals=frame[["open","high","low","close","volume"]]
    finite=bool(vals.applymap(lambda x: math.isfinite(float(x))).all().all())
    positive=bool((frame[["open","high","low","close"]]>0).all().all())
    nonnegative_volume=bool((frame.volume>=0).all())
    ohlc_ok=bool(
        (frame.high>=frame[["open","close","low"]].max(axis=1)).all()
        and (frame.low<=frame[["open","close","high"]].min(axis=1)).all()
    )
    idx=pd.to_datetime(frame.timestamp,unit="s",utc=True)
    base=frame.drop(columns=["timestamp"]).set_axis(idx).sort_index()
    deltas=base.index.to_series().diff().dropna()
    gap_count=int((deltas!=pd.Timedelta(minutes=15)).sum())
    no_future=bool(frame.timestamp.max()<end_ts)
    raw_path=root/"raw"/category/f"{instrument}_15m.csv.gz"
    atomic_gzip_csv(frame,raw_path)
    derived={}
    for tf,(rule,expected_count) in TIMEFRAMES.items():
        counts=base.close.resample(rule,label="left",closed="left").count()
        agg=base.resample(rule,label="left",closed="left").agg({
            "open":"first","high":"max","low":"min","close":"last","volume":"sum"
        })
        if expected_count is None:
            # UTC calendar-day aggregate. Market sessions are not assumed to fill 96 bars.
            eligible=counts[counts>0].index
        else:
            eligible=counts[counts==expected_count].index
        out=agg.loc[eligible].dropna()
        output=out.copy()
        output.insert(0,"timestamp",(output.index.view("int64")//10**9).astype("int64"))
        path=root/"datasets"/category/f"{instrument}_{tf}.csv.gz"
        atomic_gzip_csv(output.reset_index(drop=True),path)
        derived[tf]={"rows":int(len(out)),"file":str(path.relative_to(root))}
    quality={
        "category":category,
        "instrument":instrument,
        "raw_15m_rows":int(len(frame)),
        "first_timestamp_utc":datetime.fromtimestamp(int(frame.timestamp.iloc[0]),timezone.utc).isoformat(),
        "last_timestamp_utc":datetime.fromtimestamp(int(frame.timestamp.iloc[-1]),timezone.utc).isoformat(),
        "duplicate_rows_removed":duplicate_count,
        "timestamp_alignment_ok":alignment_ok,
        "finite_values_ok":finite,
        "positive_prices_ok":positive,
        "nonnegative_volume_ok":nonnegative_volume,
        "ohlc_consistency_ok":ohlc_ok,
        "no_future_timestamps":no_future,
        "observed_15m_gaps":gap_count,
        "gap_policy":"Session/weekend/holiday gaps are expected for non-24/7 markets; unexplained in-session gaps require review.",
        "daily_basis":"UTC calendar day; market sessions are not assumed to contain 96 bars.",
        "derived":derived,
        "status":"STRUCTURAL_CHECKS_PASSED" if all([alignment_ok,finite,positive,nonnegative_volume,ohlc_ok,no_future]) else "REVIEW_REQUIRED",
        "raw_file":str(raw_path.relative_to(root)),
    }
    return quality

def run_download(instrument,start,end,root,cache_dir,timeout):
    temp=root/".tmp"/instrument
    temp.mkdir(parents=True,exist_ok=True)
    filename=f"{instrument}-m15-bid-{start}-{end}"
    expected=temp/f"{filename}.csv"
    if expected.exists():
        expected.unlink()
    cmd=[
        "npx","--yes","dukascopy-node@1.52.0",
        "-i",instrument,"-from",start,"-to",end,"-t","m15","-f","csv",
        "-v","-vu","units","-p","bid","-dir",str(temp),"-fn",filename,
        "--retries","3","--cache","--cache-path",str(cache_dir),
        "--batch-size","5","--batch-pause","250",
    ]
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
    print(result.stdout[-5000:],flush=True)
    if result.returncode!=0:
        raise RuntimeError(f"dukascopy-node exit={result.returncode}: {result.stderr[-3000:]}")
    if not expected.exists() or expected.stat().st_size==0:
        raise RuntimeError("Expected CSV output missing or empty.")
    return pd.read_csv(expected)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--catalog",default="RnD/dukascopy_market_universe.json")
    ap.add_argument("--start",default="2024-01-01")
    ap.add_argument("--end",default="2026-12-24",help="Exclusive end date; 2026-12-24 covers through Dec 23.")
    ap.add_argument("--output",default="data/historical/dukascopy")
    ap.add_argument("--max-instruments",type=int,default=4)
    ap.add_argument("--pause",type=float,default=.25)
    ap.add_argument("--timeout",type=int,default=7200)
    a=ap.parse_args()
    root=Path(a.output); root.mkdir(parents=True,exist_ok=True)
    cache_dir=root/".cache"; cache_dir.mkdir(parents=True,exist_ok=True)
    catalog,instruments=load_catalog(Path(a.catalog))
    start_ts=int(datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc).timestamp())
    end_ts=int(datetime.fromisoformat(a.end).replace(tzinfo=timezone.utc).timestamp())
    m=load_manifest(root,catalog,instruments,a.start,a.end)
    done=set(m.get("files_done",[]))
    errors=[]
    count=0
    for item in instruments:
        inst=item["instrument"]; category=item["category"]
        if inst in done: continue
        try:
            frame=run_download(inst,a.start,a.end,root,cache_dir,a.timeout)
            quality=validate_and_derive(frame,root,category,inst,start_ts,end_ts)
            m.setdefault("instrument_quality",{})[inst]=quality
            done.add(inst); m["files_done"]=sorted(done)
            m["errors"]=[e for e in m.get("errors",[]) if e.get("instrument")!=inst]
            m["last_completed_instrument"]=inst
            m["updated_at"]=datetime.now(timezone.utc).isoformat()
            save_json(root/"progress.json",m)
            print(f"{inst}: saved {quality['raw_15m_rows']} raw candles; {quality['status']}",flush=True)
            count+=1
            if count>=a.max_instruments: break
            time.sleep(a.pause)
        except Exception as e:
            err={"instrument":inst,"category":category,"error":f"{type(e).__name__}: {e}","at":datetime.now(timezone.utc).isoformat()}
            m.setdefault("errors",[]).append(err)
            m["status"]="RETRY_REQUIRED"
            m["updated_at"]=datetime.now(timezone.utc).isoformat()
            save_json(root/"progress.json",m)
            print(f"{inst}: ERROR {err['error']}",flush=True)
            break
    all_done=len(done)==len(instruments)
    m["tasks_total"]=len(instruments)
    m["tasks_done"]=len(done)
    m["effective_end_exclusive_utc"]=end_ts
    m["effective_end_inclusive_date"]=datetime.fromtimestamp(end_ts-1,timezone.utc).date().isoformat()
    if all_done:
        m["status"]="VALIDATION_REQUIRED"
        m["quality_status"]="STRUCTURAL_CHECKS_PASSED" if all(q.get("status")=="STRUCTURAL_CHECKS_PASSED" for q in m["instrument_quality"].values()) else "REVIEW_REQUIRED"
    elif m.get("errors"):
        m["status"]="RETRY_REQUIRED"
    else:
        m["status"]="COLLECTING"
    m["updated_at"]=datetime.now(timezone.utc).isoformat()
    save_json(root/"progress.json",m)
    print(f"Dukascopy status={m['status']} instruments={len(done)}/{len(instruments)} quality={m.get('quality_status')}",flush=True)

if __name__=="__main__":
    main()
