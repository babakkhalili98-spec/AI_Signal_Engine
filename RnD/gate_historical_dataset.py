""""Resumable Gate.io Spot history collector; public candles only."""
from __future__ import annotations
import argparse, gzip, json, time
from datetime import date, datetime, timezone
from pathlib import Path
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.bybit.com/v5/market/kline"
SYMBOLS = ["BTC_USDT","ETH_USDT","BNB_USDT","XRP_USDT","SOL_USDT","DOGE_USDT","ADA_USDT","TRX_USDT","LINK_USDT","LTC_USDT"]
SOURCE_INTERVAL, STEP_SECONDS, BATCH_CANDLES = "15m", 900, 1000
TARGET_INTERVALS = {"15m":"15min","30m":"30min","1h":"1h","2h":"2h","4h":"4h","6h":"6h","8h":"8h","12h":"12h","1d":"1D"}
COLUMNS = ["timestamp","open","high","low","close","volume"]

def utc_start(day):
    return int(datetime.combine(date.fromisoformat(day), datetime.min.time(), tzinfo=timezone.utc).timestamp())

def effective_end(end_day):
    requested = utc_start(end_day) + 86400
    now = int(datetime.now(timezone.utc).timestamp())
    return min(requested, (now // STEP_SECONDS) * STEP_SECONDS)

def make_session():
    session = requests.Session()
    retry = Retry(total=5, connect=5, read=5, backoff_factor=1, status_forcelist=(429,500,502,503,504), allowed_methods=frozenset(["GET"]))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-RnD/1.1"
    session.headers["Accept"] = "application/json"
    return session

def fetch_batch(session, symbol, left, right, batch_candles):
    started = time.perf_counter()
    # Bybit V5 supports timestamp-bounded Spot kline queries with up to 1000 rows.
    params = {
        "category": "spot",
        "symbol": symbol.replace("_", ""),
        "interval": "15",
        "start": left * 1000,
        "end": right * 1000,
        "limit": min(batch_candles, 1000),
    }
    response = session.get(BASE_URL, params=params, timeout=40)
    http_seconds = response.elapsed.total_seconds()
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise RuntimeError(f"Bybit API HTTP {response.status_code}: {response.text[:500]}") from exc
    payload = response.json()
    if payload.get("retCode") != 0:
        raise RuntimeError(f"Bybit API retCode={payload.get('retCode')}: {payload.get('retMsg')}")
    items = payload.get("result", {}).get("list", [])
    rows = []
    for item in items:
        if len(item) < 6:
            raise RuntimeError(f"Unexpected Bybit candle shape for {symbol}: {item}")
        ts_ms = int(item[0])
        ts = ts_ms // 1000
        if left <= ts <= right and ts % STEP_SECONDS == 0:
            rows.append([ts, float(item[1]), float(item[2]), float(item[3]), float(item[4]), float(item[5])])
    frame = pd.DataFrame(rows, columns=COLUMNS)
    if not frame.empty:
        frame = frame.drop_duplicates("timestamp").sort_values("timestamp")
    total_seconds = time.perf_counter() - started
    print(f"{symbol}: HTTP={http_seconds:.3f}s | total_parse={total_seconds:.3f}s | returned={len(frame)} | requested_limit={batch_candles}", flush=True)
    return frame

def load_manifest(root, start_day, end_day, start_ts, end_ts, symbols, batch_candles):
    path = root / "progress.json"
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("provider") != "Bybit V5 public Spot API":
            raise RuntimeError("Existing dataset belongs to a different exchange; refusing to mix candles. Use a clean provider-specific output directory.")
        if (manifest.get("start_date") != start_day or manifest.get("end_date_inclusive") != end_day or manifest.get("symbols") != symbols or manifest.get("batch_size_candles") != batch_candles):
            raise RuntimeError("Existing Bybit dataset has different date bounds; refusing to mix datasets.")
        return manifest
    return {"provider":"Bybit V5 public Spot API","market":"spot","source_interval":SOURCE_INTERVAL,"batch_size_candles":batch_candles,"start_date":start_day,"end_date_inclusive":end_day,"requested_start_utc":start_ts,"effective_end_utc":end_ts,"symbols":symbols,"timeframes":list(TARGET_INTERVALS),"data_only_no_orders":True,"status":"COLLECTING","symbols_progress":{s:{"cursor_to_utc":end_ts,"complete":False,"batches":0,"candles":0,"error":None,"timeframes_built":[]} for s in symbols},"updated_at":datetime.now(timezone.utc).isoformat()}

def save_manifest(root, manifest):
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    target=root/"progress.json"
    temporary=root/"progress.json.tmp"
    temporary.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    temporary.replace(target)

def collect_cycle(root, start_day, end_day, batches_per_symbol, pause, symbols, batch_candles):
    start_ts, end_ts = utc_start(start_day), effective_end(end_day)
    if end_ts <= start_ts: raise ValueError("No complete 15m candles exist in the requested date range.")
    root.mkdir(parents=True,exist_ok=True); chunks_root=root/"chunks"; chunks_root.mkdir(exist_ok=True)
    manifest=load_manifest(root,start_day,end_day,start_ts,end_ts,symbols,batch_candles); end_ts=int(manifest["effective_end_utc"])
    session=make_session()
    for symbol in symbols:
        state=manifest["symbols_progress"][symbol]
        if state.get("error"):
            print(f"{symbol}: retrying after previous error: {state['error']}",flush=True)
            state["error"]=None
        if state["complete"]:
            if not set(TARGET_INTERVALS).issubset(set(state.get("timeframes_built",[]))):
                build_timeframes(root,manifest,[symbol])
                state["timeframes_built"]=list(TARGET_INTERVALS)
                save_manifest(root,manifest)
            continue
        symbol_dir=chunks_root/symbol; symbol_dir.mkdir(parents=True,exist_ok=True)
        for _ in range(batches_per_symbol):
            cursor=int(state["cursor_to_utc"])
            if cursor<=start_ts: state["complete"]=True; break
            left=max(start_ts,cursor-batch_candles*STEP_SECONDS); right=cursor-1
            try:
                frame=fetch_batch(session,symbol,left,right,batch_candles)
                if frame.empty: state["error"]=f"EMPTY_BATCH at [{left}, {right}]"; break
                first_ts,last_ts=int(frame["timestamp"].min()),int(frame["timestamp"].max())
                if last_ts<cursor-STEP_SECONDS: state["error"]=f"RIGHT_EDGE_GAP expected {cursor-STEP_SECONDS}, got {last_ts}"; break
                chunk_path=symbol_dir/f"{first_ts}_{last_ts}.csv.gz"
                # Repeated chunks are upserts: newer exchange snapshots replace old candles.
                tmp_path=chunk_path.with_suffix(chunk_path.suffix+".tmp")
                with gzip.open(tmp_path,"wt",encoding="utf-8",newline="") as stream:
                    frame.to_csv(stream,index=False)
                tmp_path.replace(chunk_path)
                state["cursor_to_utc"]=first_ts; state["batches"]+=1; state["candles"]+=len(frame)
                if first_ts<=start_ts: state["complete"]=True
                print(f"{symbol}: batch {state['batches']} | {len(frame)} candles | cursor={first_ts} | complete={state['complete']}",flush=True)
                save_manifest(root,manifest); time.sleep(pause)
            except Exception as exc:
                state["error"]=f"{type(exc).__name__}: {exc}"; print(f"{symbol}: ERROR {state['error']}",flush=True); break
        # Advance this symbol immediately; do not wait for the other symbols.
        if state["complete"]:
            build_timeframes(root,manifest,[symbol])
            state["timeframes_built"]=list(TARGET_INTERVALS)
            save_manifest(root,manifest)
        save_manifest(root,manifest)
    all_complete=all(v["complete"] for v in manifest["symbols_progress"].values())
    any_errors=any(v.get("error") for v in manifest["symbols_progress"].values())
    source_blocked=any("HTTP 403" in str(v.get("error","")) for v in manifest["symbols_progress"].values())
    manifest["status"]="VALIDATION_REQUIRED" if all_complete else ("SOURCE_BLOCKED" if source_blocked else ("BLOCKED_REVIEW_REQUIRED" if any_errors else "COLLECTING"))
    # Each symbol's timeframes are built as soon as its raw history completes;
    # avoid rebuilding every dataset again at the end of the full collection.
    save_manifest(root,manifest); return manifest

def build_timeframes(root,manifest,symbols=None):
    final_root=root/"datasets"; final_root.mkdir(exist_ok=True)
    quality=dict(manifest.get("datasets",{}))
    start_ts,end_ts=int(manifest["requested_start_utc"]),int(manifest["effective_end_utc"])
    for symbol in (symbols or manifest["symbols"]):
        files=sorted((root/"chunks"/symbol).glob("*.csv.gz"))
        if not files:
            raise RuntimeError("No raw 15m chunks found for " + symbol)
        frames=[pd.read_csv(p,compression="gzip") for p in files]
        # Later snapshots win when the same timestamp appears in multiple chunks.
        base=pd.concat(frames,ignore_index=True).drop_duplicates("timestamp",keep="last").sort_values("timestamp")
        base["timestamp"]=pd.to_datetime(base["timestamp"],unit="s",utc=True); base=base.set_index("timestamp")
        delta=base.index.to_series().diff().dropna()
        irregular=int((delta!=pd.Timedelta(minutes=15)).sum())
        expected_source_rows=max(0,(end_ts-start_ts)//STEP_SECONDS)
        first_ts=int(base.index[0].timestamp()) if len(base) else None
        last_ts=int(base.index[-1].timestamp()) if len(base) else None
        raw_rows=sum(len(frame) for frame in frames)
        duplicate_rows=raw_rows-len(base)
        source_coverage_ok=(len(base)==expected_source_rows and first_ts==start_ts and last_ts==end_ts-STEP_SECONDS and irregular==0)
        values=base[["open","high","low","close","volume"]]
        finite_ok=bool(values.apply(lambda col: pd.to_numeric(col,errors="coerce").map(lambda x: pd.notna(x) and abs(float(x))!=float("inf")).all()).all()) if len(base) else False
        bad=(not finite_ok or (values["high"]<values[["open","close","low"]].max(axis=1)).any() or (values["low"]>values[["open","close","high"]].min(axis=1)).any() or (values[["open","high","low","close"]]<=0).any().any() or (values["volume"]<0).any())
        for tf,rule in TARGET_INTERVALS.items():
            incomplete_buckets=0
            if tf=="15m":
                result=base.copy()
                expected_rows=expected_source_rows
            else:
                expected_bars=int(pd.Timedelta(rule)/pd.Timedelta(minutes=15))
                counts=base["close"].resample(rule,origin="epoch",label="left",closed="left").count()
                aggregated=base.resample(rule,origin="epoch",label="left",closed="left").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
                step=pd.Timedelta(rule)
                start_dt=pd.to_datetime(start_ts,unit="s",utc=True)
                end_dt=pd.to_datetime(end_ts,unit="s",utc=True)
                eligible=counts[(counts.index>=start_dt)&((counts.index+step)<=end_dt)]
                valid_index=eligible[eligible==expected_bars].index
                result=aggregated.loc[valid_index].dropna()
                incomplete_buckets=int(((eligible>0)&(eligible<expected_bars)).sum())
                expected_rows=max(0,(end_ts-start_ts)//int(step.total_seconds()))
            key=f"{symbol}_{tf}"; output=result.copy(); output.insert(0,"timestamp",output.index)
            target=final_root/f"{key}.csv.gz"
            temporary=target.with_suffix(target.suffix+".tmp")
            with gzip.open(temporary,"wt",encoding="utf-8",newline="") as stream:
                output.to_csv(stream,index=False)
            temporary.replace(target)
            quality[key]={"rows":int(len(result)),"expected_rows":int(expected_rows),"gaps_in_15m_source":irregular,"duplicate_source_rows":int(duplicate_rows),"incomplete_buckets":incomplete_buckets,"source_coverage_ok":bool(source_coverage_ok),"invalid_ohlcv":bool(bad),"file":str(target.relative_to(root))}
    manifest["datasets"]=quality
    expected_keys={f"{s}_{tf}" for s in manifest["symbols"] for tf in TARGET_INTERVALS}
    all_built=expected_keys.issubset(quality)
    manifest["quality_status"]=("REVIEW_REQUIRED" if any(x["invalid_ohlcv"] or x["gaps_in_15m_source"] or not x.get("source_coverage_ok",False) or x.get("incomplete_buckets",0)>0 for x in quality.values()) else ("STRUCTURAL_CHECKS_PASSED" if all_built else "IN_PROGRESS"))
    manifest["note"]="Structural checks only; research anti-lookahead and coverage review remain required."

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",default="2024-01-01"); parser.add_argument("--end",default="2026-12-24")
    parser.add_argument("--output",default="data/historical/gate"); parser.add_argument("--batches-per-symbol",type=int,default=4)
    parser.add_argument("--pause",type=float,default=0.15); parser.add_argument("--batch-candles",type=int,default=1000)
    parser.add_argument("--symbols",default=",".join(SYMBOLS)); args=parser.parse_args()
    if not 1<=args.batches_per_symbol<=20: raise ValueError("batches-per-symbol must be between 1 and 20")
    if not 1<=args.batch_candles<=1000: raise ValueError("batch-candles must be between 1 and 1000")
    symbols=[s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    result=collect_cycle(Path(args.output),args.start,args.end,args.batches_per_symbol,args.pause,symbols,args.batch_candles)
    print("Gate history status:",result["status"])
    if result["status"]=="BLOCKED_REVIEW_REQUIRED": raise SystemExit(2)

if __name__=="__main__": main()
