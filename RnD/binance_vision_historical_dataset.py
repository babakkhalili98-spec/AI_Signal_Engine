"""Resumable Binance Vision Spot archive collector for historical research."""
from __future__ import annotations
import argparse, csv, gzip, hashlib, io, json, time, zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SYMBOLS = ["BTCUSDT","ETHUSDT","BNBUSDT","XRPUSDT","SOLUSDT","DOGEUSDT","ADAUSDT","TRXUSDT","LINKUSDT","LTCUSDT"]
STEP = 900
TF = {"30m":"30min","1h":"1h","2h":"2h","4h":"4h","6h":"6h","8h":"8h","12h":"12h","1d":"1D"}
COLS = ["timestamp","open","high","low","close","volume"]
VISION = "https://data.binance.vision"
PROVIDER = "Binance Vision public Spot monthly/daily archives"

def utc_ts(d):
    return int(datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc).timestamp())

def session():
    s=requests.Session()
    retry=Retry(total=6,connect=6,read=6,backoff_factor=1,status_forcelist=(408,429,500,502,503,504),allowed_methods=frozenset(["GET"]),respect_retry_after_header=True)
    s.mount("https://",HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"]="AI-Signal-Engine-Historical-RnD/1.0"
    return s

def parse_csv_bytes(raw):
    text=raw.decode("utf-8-sig")
    reader=csv.reader(io.StringIO(text))
    rows=[]
    for row in reader:
        if not row: continue
        try:
            stamp=int(float(row[0]))
            vals=[float(x) for x in row[1:6]]
        except (ValueError,IndexError):
            continue
        if stamp>10**14: stamp//=10**6
        elif stamp>10**11: stamp//=1000
        if stamp%STEP: continue
        rows.append([stamp,*vals])
    frame=pd.DataFrame(rows,columns=COLS)
    if not frame.empty:
        frame=frame.drop_duplicates("timestamp",keep="last").sort_values("timestamp")
    return frame

def save_frame(frame,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with gzip.open(tmp,"wt",encoding="utf-8",newline="") as f: frame.to_csv(f,index=False)
    tmp.replace(path)

def fetch_archive(s,symbol,kind,period):
    if kind=="monthly":
        name=f"{symbol}-15m-{period}.zip"
        url=f"{VISION}/data/spot/monthly/klines/{symbol}/15m/{name}"
    else:
        name=f"{symbol}-15m-{period}.zip"
        url=f"{VISION}/data/spot/daily/klines/{symbol}/15m/{name}"
    r=s.get(url,timeout=60)
    if r.status_code==404: return None,"MISSING_ARCHIVE"
    r.raise_for_status()
    zbytes=r.content
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        bad=z.testzip()
        if bad: raise RuntimeError(f"Corrupt ZIP member: {bad}")
        csv_names=[n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(csv_names)!=1: raise RuntimeError(f"Unexpected CSV members: {csv_names}")
        raw=z.read(csv_names[0])
    # Binance checksum files are optional; ZIP integrity and structural validation are mandatory.
    try:
        cr=s.get(url+".CHECKSUM",timeout=20)
        if cr.status_code==200:
            expected=cr.text.strip().split()[0].lower()
            actual=hashlib.sha256(zbytes).hexdigest()
            if expected!=actual: raise RuntimeError(f"SHA256 mismatch for {name}")
    except requests.RequestException:
        pass
    return parse_csv_bytes(raw),None

def manifest_load(root,start,end,symbols):
    p=root/"progress.json"
    if p.exists():
        m=json.loads(p.read_text())
        if m.get("provider")!=PROVIDER:
            raise RuntimeError("Provider mismatch; refusing to mix exchange datasets.")
        if m.get("symbols")!=symbols or m.get("start_date")!=start:
            raise RuntimeError("Dataset parameters differ from existing manifest.")
        return m
    return {"provider":PROVIDER,"market":"spot","source_interval":"15m","start_date":start,"end_date_inclusive":end,"symbols":symbols,"timeframes":list(TF),"data_only_no_orders":True,"status":"COLLECTING","files_done":[],"missing_archives":[],"errors":[],"updated_at":None}

def save_manifest(root,m):
    m["updated_at"]=datetime.now(timezone.utc).isoformat()
    p=root/"progress.json"; t=root/"progress.json.tmp"
    t.write_text(json.dumps(m,indent=2)); t.replace(p)

def tasks(symbols,start,end):
    first=date.fromisoformat(start); last=date.fromisoformat(end)
    out=[]
    for sym in symbols:
        cur=date(first.year,first.month,1)
        while cur<date(last.year,last.month,1):
            out.append((sym,"monthly",cur.strftime("%Y-%m")))
            cur=(date(cur.year+1,1,1) if cur.month==12 else date(cur.year,cur.month+1,1))
        # daily files only for the final partial month
        day=date(last.year,last.month,1)
        while day<last:
            out.append((sym,"daily",day.isoformat())); day+=timedelta(days=1)
    return out

def build(root,m,symbols,start_ts,end_ts):
    ds=root/"datasets"; ds.mkdir(exist_ok=True)
    quality=m.get("datasets",{})
    total_duplicates_removed=0
    total_raw_rows=0
    history_coverage={}
    for sym in symbols:
        paths=sorted((root/"raw"/sym).glob("*.csv.gz"))
        frames=[pd.read_csv(p,compression="gzip") for p in paths]
        if not frames:
            history_coverage[sym]={
                "history_start_utc": None,
                "history_start_date": None,
                "history_end_utc": None,
                "history_end_date": None,
                "actual_15m_rows": 0,
                "expected_15m_rows_from_listing": 0,
                "history_type": "INCOMPLETE",
                "source_coverage_ok": False,
            }
            continue
        raw=pd.concat(frames,ignore_index=True)
        duplicate_rows=int(raw.duplicated("timestamp").sum())
        total_duplicates_removed+=duplicate_rows
        raw=raw.drop_duplicates("timestamp",keep="last").sort_values("timestamp")
        total_raw_rows+=len(raw)
        raw=raw[(raw.timestamp>=start_ts)&(raw.timestamp<end_ts)]
        timestamp_alignment_ok=bool((raw.timestamp.mod(STEP)==0).all())
        idx=pd.to_datetime(raw.pop("timestamp"),unit="s",utc=True)
        base=raw.set_axis(idx).sort_index()
        delta=base.index.to_series().diff().dropna()
        gaps=int((delta!=pd.Timedelta(minutes=15)).sum())
        first=int(base.index[0].timestamp()) if len(base) else None
        last=int(base.index[-1].timestamp()) if len(base) else None
        # A later-listed asset is a valid partial-history cohort, not a missing-data
        # failure. Require uninterrupted 15m coverage from its first available candle
        # through the common end boundary.
        expected_from_listing=((end_ts-first)//STEP) if first is not None else 0
        aligned_history_window=(
            first is not None
            and first >= start_ts
            and (end_ts-first) % STEP == 0
        )
        coverage=bool(
            aligned_history_window
            and len(base)==expected_from_listing
            and last==end_ts-STEP
            and gaps==0
        )
        history_coverage[sym]={
            "history_start_utc": first,
            "history_start_date": datetime.fromtimestamp(first,timezone.utc).date().isoformat() if first is not None else None,
            "history_end_utc": last,
            "history_end_date": datetime.fromtimestamp(last,timezone.utc).date().isoformat() if last is not None else None,
            "actual_15m_rows": int(len(base)),
            "expected_15m_rows_from_listing": int(expected_from_listing),
            "history_type": "FULL" if first==start_ts and coverage else ("PARTIAL" if coverage else "INCOMPLETE"),
            "source_coverage_ok": coverage,
        }
        vals=base[["open","high","low","close","volume"]]
        numeric=vals.apply(pd.to_numeric,errors="coerce")
        invalid=bool(numeric.isna().any().any() or not numeric.map(lambda x: abs(float(x))!=float("inf")).all().all() or (numeric[["open","high","low","close"]]<=0).any().any() or (numeric.volume<0).any() or (numeric.high<numeric[["open","close","low"]].max(axis=1)).any() or (numeric.low>numeric[["open","close","high"]].min(axis=1)).any())
        for tf,rule in TF.items():
            n=int(pd.Timedelta(rule)/pd.Timedelta(minutes=15))
            counts=base.close.resample(rule,origin="epoch",label="left",closed="left").count()
            agg=base.resample(rule,origin="epoch",label="left",closed="left").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
            eligible=counts[(counts.index>=pd.to_datetime(start_ts,unit="s",utc=True)) & ((counts.index+pd.Timedelta(rule))<=pd.to_datetime(end_ts,unit="s",utc=True))]
            out=agg.loc[eligible[eligible==n].index].dropna()
            f=out.copy(); f.insert(0,"timestamp",f.index)
            save_frame(f.reset_index(drop=True),ds/f"{sym}_{tf}.csv.gz")
            quality[f"{sym}_{tf}"]={"rows":int(len(out)),"source_15m_gaps":gaps,"source_coverage_ok":bool(coverage),"history_is_partial":bool(first is not None and first>start_ts),"timestamp_alignment_ok":timestamp_alignment_ok,"duplicate_source_rows_removed":duplicate_rows,"invalid_ohlcv":invalid,"file":f"datasets/{sym}_{tf}.csv.gz"}
        old_15m=ds/f"{sym}_15m.csv.gz"
        if old_15m.exists(): old_15m.unlink()
        quality.pop(f"{sym}_15m",None)
    m["datasets"]=quality
    m["timeframes"]=list(TF)
    m["total_raw_15m_rows"]=total_raw_rows
    m["total_source_duplicate_rows_removed"]=total_duplicates_removed
    m["history_coverage"]=history_coverage
    m["full_history_symbols"]=sorted(
        sym for sym,info in history_coverage.items() if info["history_type"]=="FULL"
    )
    m["partial_history_symbols"]=sorted(
        sym for sym,info in history_coverage.items() if info["history_type"]=="PARTIAL"
    )
    m["incomplete_history_symbols"]=sorted(
        sym for sym,info in history_coverage.items() if info["history_type"]=="INCOMPLETE"
    )
    expected_keys={f"{s}_{t}" for s in symbols for t in TF}
    complete=expected_keys.issubset(quality)
    quality_failure=bool(m["incomplete_history_symbols"]) or any(
        v["source_15m_gaps"]
        or not v["source_coverage_ok"]
        or not v.get("timestamp_alignment_ok",True)
        or v["invalid_ohlcv"]
        for key,v in quality.items() if key in expected_keys
    )
    m["quality_status"]="REVIEW_REQUIRED" if quality_failure else ("STRUCTURAL_CHECKS_PASSED" if complete else "IN_PROGRESS")
    m["expected_15m_rows_per_symbol"]=(end_ts-start_ts)//STEP
    m["effective_start_utc"]=start_ts
    m["effective_end_exclusive_utc"]=end_ts
    m["effective_end_inclusive_utc"]=end_ts-STEP
    m["effective_end_inclusive_date"]=datetime.fromtimestamp(end_ts-STEP,timezone.utc).date().isoformat()
    m["note"]="Structural validation only; explicit anti-lookahead and strategy-level validation are still required before backtesting."

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--start",default="2024-01-01"); ap.add_argument("--end",default=None,help="Optional inclusive end date; by default collect through the last complete UTC day.")
    ap.add_argument("--output",default="data/historical/binance_vision"); ap.add_argument("--symbols",default=",".join(SYMBOLS))
    ap.add_argument("--max-files",type=int,default=40); ap.add_argument("--pause",type=float,default=.05)
    a=ap.parse_args(); symbols=[x.strip().upper() for x in a.symbols.split(",") if x.strip()]
    root=Path(a.output); root.mkdir(parents=True,exist_ok=True)
    start_ts=utc_ts(date.fromisoformat(a.start))
    today_start=utc_ts(datetime.now(timezone.utc).date())
    requested_end=utc_ts(date.fromisoformat(a.end)+timedelta(days=1)) if a.end else today_start
    end_ts=min(requested_end,today_start)
    effective_day=datetime.fromtimestamp(end_ts,timezone.utc).date()
    effective_end_inclusive_date=datetime.fromtimestamp(end_ts-STEP,timezone.utc).date().isoformat()
    m=manifest_load(root,a.start,effective_end_inclusive_date,symbols)
    m["end_date_inclusive"]=effective_end_inclusive_date
    m["requested_end_date_inclusive"]=a.end; s=session()
    todo=tasks(symbols,a.start,effective_day.isoformat())
    done=set(m.get("files_done",[])); missing=set(m.get("missing_archives",[]))
    # Remove obsolete live-REST errors from the earlier blocked endpoint attempt.
    m["errors"]=[e for e in m.get("errors",[]) if not str(e.get("file","")).endswith("|REST_CURRENT_DAY") and str(e.get("file",""))!="REST_CURRENT_DAY"]
    attempted_missing=set()
    count=0
    for sym,kind,period in todo:
        key=f"{sym}|{kind}|{period}"
        if key in done or key in attempted_missing: continue
        try:
            frame,miss=fetch_archive(s,sym,kind,period)
            if miss:
                # Monthly 404 means this symbol had no published archive for that month
                # (commonly because it was not listed yet); resolve it permanently.
                # Daily 404 can mean the latest archive is not published yet, so retry
                # on the next scheduled run instead of marking it complete.
                missing.add(key)
                if kind=="monthly":
                    done.add(key)
                m["files_done"]=sorted(done); m["missing_archives"]=sorted(missing)
                save_manifest(root,m)
                disposition="resolved as unavailable (pre-listing/no monthly archive)" if kind=="monthly" else "not yet published; will retry on next scheduled run"
                print(f"{key}: {miss}; {disposition}",flush=True)
                count+=1
                if count>=a.max_files: break
                continue
            if frame.empty: raise RuntimeError("Archive contains no valid 15m rows")
            if kind=="monthly":
                y,mo=map(int,period.split("-")); left=utc_ts(date(y,mo,1)); right=utc_ts(date(y+1,1,1) if mo==12 else date(y,mo+1,1))
            else:
                d=date.fromisoformat(period); left=utc_ts(d); right=left+86400
            frame=frame[(frame.timestamp>=left)&(frame.timestamp<right)]
            if frame.empty: raise RuntimeError("No candles inside expected archive period")
            save_frame(frame,root/"raw"/sym/f"{period}.csv.gz")
            done.add(key); missing.discard(key); m["files_done"]=sorted(done); m["missing_archives"]=sorted(missing)
            m["errors"]=[e for e in m.get("errors",[]) if e.get("file")!=key]
            save_manifest(root,m); print(f"{key}: saved {len(frame)} candles",flush=True)
        except Exception as e:
            m.setdefault("errors",[]).append({"file":key,"error":f"{type(e).__name__}: {e}","at":datetime.now(timezone.utc).isoformat()})
            save_manifest(root,m); print(f"{key}: ERROR {e}",flush=True)
            break
        count+=1
        if count>=a.max_files: break
        time.sleep(a.pause)
    expected_tasks=len(todo)
    task_keys={f"{x[0]}|{x[1]}|{x[2]}" for x in todo}
    finished=len(done.intersection(task_keys))
    if finished==expected_tasks:
        build(root,m,symbols,start_ts,end_ts)
        m["status"]="VALIDATION_REQUIRED"
    else: m["status"]="SOURCE_BLOCKED" if any("403" in str(e.get("error","")) for e in m.get("errors",[])) else ("RETRY_REQUIRED" if missing or m.get("errors") else "COLLECTING")
    m["archive_tasks_total"]=expected_tasks; m["archive_tasks_done"]=finished
    save_manifest(root,m)
    print(f"Binance Vision status={m['status']} archives={finished}/{expected_tasks} quality={m.get('quality_status')}",flush=True)
    if m["status"]=="RETRY_REQUIRED": raise SystemExit(2)

if __name__=="__main__": main()
