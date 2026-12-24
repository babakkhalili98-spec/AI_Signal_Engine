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
TF = {"15m":"15min","30m":"30min","1h":"1h","2h":"2h","4h":"4h","6h":"6h","8h":"8h","12h":"12h","1d":"1D"}
COLS = ["timestamp","open","high","low","close","volume"]
VISION = "https://data.binance.vision"
REST = "https://api.binance.com/api/v3/klines"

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

def fetch_current_day(s,symbol,start_ms,end_ms):
    r=s.get(REST,params={"symbol":symbol,"interval":"15m","startTime":start_ms,"endTime":end_ms,"limit":1000},timeout=45)
    r.raise_for_status()
    data=r.json()
    frame=pd.DataFrame([[int(x[0])//1000,*[float(v) for v in x[1:6]]] for x in data],columns=COLS)
    if not frame.empty: frame=frame.drop_duplicates("timestamp").sort_values("timestamp")
    return frame

def manifest_load(root,start,end,symbols):
    p=root/"progress.json"
    if p.exists():
        m=json.loads(p.read_text())
        if m.get("provider")!="Binance Vision public Spot archives + Binance Spot REST":
            raise RuntimeError("Provider mismatch; refusing to mix exchange datasets.")
        if m.get("symbols")!=symbols or m.get("start_date")!=start:
            raise RuntimeError("Dataset parameters differ from existing manifest.")
        return m
    return {"provider":"Binance Vision public Spot archives + Binance Spot REST","market":"spot","source_interval":"15m","start_date":start,"end_date_inclusive":end,"symbols":symbols,"timeframes":list(TF),"data_only_no_orders":True,"status":"COLLECTING","files_done":[],"missing_archives":[],"errors":[],"updated_at":None}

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
    for sym in symbols:
        paths=sorted((root/"raw"/sym).glob("*.csv.gz"))
        frames=[pd.read_csv(p,compression="gzip") for p in paths]
        if not frames: continue
        raw=pd.concat(frames,ignore_index=True).drop_duplicates("timestamp",keep="last").sort_values("timestamp")
        raw=raw[(raw.timestamp>=start_ts)&(raw.timestamp<end_ts)]
        idx=pd.to_datetime(raw.pop("timestamp"),unit="s",utc=True)
        base=raw.set_axis(idx).sort_index()
        delta=base.index.to_series().diff().dropna()
        gaps=int((delta!=pd.Timedelta(minutes=15)).sum())
        expected=(end_ts-start_ts)//STEP
        first=int(base.index[0].timestamp()) if len(base) else None
        last=int(base.index[-1].timestamp()) if len(base) else None
        coverage=(len(base)==expected and first==start_ts and last==end_ts-STEP and gaps==0)
        vals=base[["open","high","low","close","volume"]]
        numeric=vals.apply(pd.to_numeric,errors="coerce")
        invalid=bool(numeric.isna().any().any() or not numeric.map(lambda x: abs(float(x))!=float("inf")).all().all() or (numeric[["open","high","low","close"]]<=0).any().any() or (numeric.volume<0).any() or (numeric.high<numeric[["open","close","low"]].max(axis=1)).any() or (numeric.low>numeric[["open","close","high"]].min(axis=1)).any())
        for tf,rule in TF.items():
            if tf=="15m": out=base.copy()
            else:
                n=int(pd.Timedelta(rule)/pd.Timedelta(minutes=15))
                counts=base.close.resample(rule,origin="epoch",label="left",closed="left").count()
                agg=base.resample(rule,origin="epoch",label="left",closed="left").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
                eligible=counts[(counts.index>=pd.to_datetime(start_ts,unit="s",utc=True)) & ((counts.index+pd.Timedelta(rule))<=pd.to_datetime(end_ts,unit="s",utc=True))]
                out=agg.loc[eligible[eligible==n].index].dropna()
            f=out.copy(); f.insert(0,"timestamp",f.index)
            save_frame(f.reset_index(drop=True),ds/f"{sym}_{tf}.csv.gz")
            quality[f"{sym}_{tf}"]={"rows":int(len(out)),"source_15m_gaps":gaps,"source_coverage_ok":bool(coverage),"invalid_ohlcv":invalid,"file":f"datasets/{sym}_{tf}.csv.gz"}
    m["datasets"]=quality
    expected_keys={f"{s}_{t}" for s in symbols for t in TF}
    complete=expected_keys.issubset(quality)
    m["quality_status"]="REVIEW_REQUIRED" if any(v["source_15m_gaps"] or not v["source_coverage_ok"] or v["invalid_ohlcv"] for v in quality.values()) else ("STRUCTURAL_CHECKS_PASSED" if complete else "IN_PROGRESS")
    m["expected_15m_rows_per_symbol"]=(end_ts-start_ts)//STEP
    m["effective_end_utc"]=end_ts
    m["note"]="Structural validation only; coverage and anti-lookahead review required before backtesting."

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--start",default="2024-01-01"); ap.add_argument("--end",default="2026-12-24")
    ap.add_argument("--output",default="data/historical/binance_vision"); ap.add_argument("--symbols",default=",".join(SYMBOLS))
    ap.add_argument("--max-files",type=int,default=40); ap.add_argument("--pause",type=float,default=.05)
    a=ap.parse_args(); symbols=[x.strip().upper() for x in a.symbols.split(",") if x.strip()]
    root=Path(a.output); root.mkdir(parents=True,exist_ok=True)
    start_ts=utc_ts(date.fromisoformat(a.start))
    now=int(datetime.now(timezone.utc).timestamp()); end_ts=(now//STEP)*STEP
    end_date=datetime.fromtimestamp(end_ts,timezone.utc).date()
    if end_date.isoformat()<a.end: effective_day=end_date
    else: effective_day=date.fromisoformat(a.end)
    m=manifest_load(root,a.start,a.end,symbols); s=session()
    todo=tasks(symbols,a.start,effective_day.isoformat())
    done=set(m.get("files_done",[])); missing=set(m.get("missing_archives",[]))
    count=0
    for sym,kind,period in todo:
        key=f"{sym}|{kind}|{period}"
        if key in done or key in missing: continue
        try:
            frame,miss=fetch_archive(s,sym,kind,period)
            if miss:
                missing.add(key); m["missing_archives"]=sorted(missing); save_manifest(root,m)
                print(f"{key}: {miss}",flush=True); continue
            if frame.empty: raise RuntimeError("Archive contains no valid 15m rows")
            if kind=="monthly":
                y,mo=map(int,period.split("-")); left=utc_ts(date(y,mo,1)); right=utc_ts(date(y+1,1,1) if mo==12 else date(y,mo+1,1))
            else:
                d=date.fromisoformat(period); left=utc_ts(d); right=left+86400
            frame=frame[(frame.timestamp>=left)&(frame.timestamp<right)]
            if frame.empty: raise RuntimeError("No candles inside expected archive period")
            save_frame(frame,root/"raw"/sym/f"{period}.csv.gz")
            done.add(key); m["files_done"]=sorted(done); m["missing_archives"]=sorted(missing)
            m["errors"]=[e for e in m.get("errors",[]) if e.get("file")!=key]
            save_manifest(root,m); print(f"{key}: saved {len(frame)} candles",flush=True)
        except Exception as e:
            m.setdefault("errors",[]).append({"file":key,"error":f"{type(e).__name__}: {e}","at":datetime.now(timezone.utc).isoformat()})
            save_manifest(root,m); print(f"{key}: ERROR {e}",flush=True)
            break
        count+=1
        if count>=a.max_files: break
        time.sleep(a.pause)
    # Fetch today's still-open date only after archive work for the current symbol set.
    day_start=utc_ts(end_date)
    current_keys={f"REST_CURRENT_DAY|{sym}" for sym in symbols}
    if effective_day==end_date and now-day_start>0:
        for sym in symbols:
            current_key=f"REST_CURRENT_DAY|{sym}"
            if current_key in done: continue
            try:
                f=fetch_current_day(s,sym,day_start*1000,(end_ts-1)*1000)
                if f.empty: raise RuntimeError("Binance REST returned no current-day candles")
                save_frame(f,root/"raw"/sym/f"{end_date.isoformat()}_rest.csv.gz")
                done.add(current_key)
                m["errors"]=[e for e in m.get("errors",[]) if e.get("file")!=current_key]
                m["files_done"]=sorted(done); save_manifest(root,m)
            except Exception as e:
                m.setdefault("errors",[]).append({"file":current_key,"error":f"{type(e).__name__}: {e}"})
                save_manifest(root,m)
    expected_tasks=len(todo)
    task_keys={f"{x[0]}|{x[1]}|{x[2]}" for x in todo}
    finished=len((done|missing).intersection(task_keys))
    current_ready=(effective_day<end_date or current_keys.issubset(done))
    if finished==expected_tasks and current_ready:
        build(root,m,symbols,start_ts,end_ts)
        m["status"]="VALIDATION_REQUIRED"
    else: m["status"]="SOURCE_BLOCKED" if any("403" in str(e.get("error","")) for e in m.get("errors",[])) else ("COLLECTING" if not m.get("errors") else "RETRY_REQUIRED")
    m["archive_tasks_total"]=expected_tasks; m["archive_tasks_done"]=finished
    save_manifest(root,m)
    print(f"Binance Vision status={m['status']} archives={finished}/{expected_tasks} quality={m.get('quality_status')}",flush=True)
    if m["status"]=="RETRY_REQUIRED": raise SystemExit(2)

if __name__=="__main__": main()
