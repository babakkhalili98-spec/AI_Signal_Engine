"""BTCUSDT Binance USD-M Futures staged indicator R&D. Research only; never trades or edits production DNA."""
from __future__ import annotations
import argparse, itertools, json, time, zipfile, io, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta
import requests
import numpy as np
import pandas as pd

BASE="https://data.binance.vision/data/futures/um"
TFS=("15m","30m","1h","2h","4h","6h","8h","12h","1d")
HORIZONS=(1,3,6,12)
MIN_EVENTS=30
FEE_SLIPPAGE_PCT=0.12
BEAM=60
COLS=["open_time","open","high","low","close","volume","close_time","quote_volume","trades","taker_base","taker_quote","ignore"]

def month_iter(start,end):
    x=pd.Timestamp(start).replace(day=1)
    z=pd.Timestamp(end).replace(day=1)
    while x<=z:
        yield x
        x=x+pd.offsets.MonthBegin(1)

def fetch_zip(url, session):
    r=session.get(url,timeout=60)
    if r.status_code==404: return None
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".csv")]
        if not names: raise RuntimeError(f"No CSV in archive {url}")
        with z.open(names[0]) as f:
            d=pd.read_csv(f,header=None)
    if d.shape[1] < 6: raise RuntimeError(f"Malformed archive: {url}")
    if d.shape[1] >= 12: d=d.iloc[:,:12]; d.columns=COLS
    else:
        d=d.iloc[:,:6]; d.columns=COLS[:6]
    return d

def load_candles(tf,start,end,cache,symbol="BTCUSDT"):
    cache.mkdir(parents=True,exist_ok=True)
    path=cache/f"{symbol}_{tf}.csv"
    start_ms=int(pd.Timestamp(start,tz="UTC").timestamp()*1000)
    end_ms=int(pd.Timestamp(end,tz="UTC").timestamp()*1000)
    if path.exists():
        d=pd.read_csv(path)
        ms={"15m":900000,"30m":1800000,"1h":3600000,"2h":7200000,
            "4h":14400000,"6h":21600000,"8h":28800000,"12h":43200000,"1d":86400000}[tf]
        now_ms=int(time.time()*1000)
        # Cache is reusable only when it covers the requested start and reaches
        # the latest completed market interval. The requested end is tomorrow,
        # so comparing max(open_time) with end_ms would force a full refetch daily.
        cache_ok=(len(d)>0 and int(d.open_time.min())<=start_ms
                  and int(d.open_time.max())>=now_ms-2*ms)
        if cache_ok:
            cached=d[(d.open_time>=start_ms)&(d.open_time<end_ms)].copy()
            gaps=np.diff(cached.open_time.to_numpy(dtype=np.int64))
            if len(gaps)==0 or np.all(gaps==ms):
                return cached
    s=requests.Session(); s.headers.update({"User-Agent":"AI_Signal_Engine-RnD/1.0"})
    pieces=[]
    months=list(month_iter(start,end))
    current=pd.Timestamp.now(tz="UTC").replace(day=1).tz_localize(None)
    for m in months:
        monthly_url=f"{BASE}/monthly/klines/{symbol}/{tf}/{symbol}-{tf}-{m:%Y-%m}.zip"
        d=fetch_zip(monthly_url,s)
        if d is None:
            # Current month is published as daily archives.
            day=m
            last=min(pd.Timestamp(end).normalize(),pd.Timestamp.now(tz="UTC").tz_localize(None).normalize())
            while day<=last:
                u=f"{BASE}/daily/klines/{symbol}/{tf}/{symbol}-{tf}-{day:%Y-%m-%d}.zip"
                q=fetch_zip(u,s)
                if q is not None: pieces.append(q)
                day+=pd.Timedelta(days=1)
        else: pieces.append(d)
    if not pieces: raise RuntimeError(f"No archive candles for {tf}")
    d=pd.concat(pieces,ignore_index=True)
    for c in ("open_time","close_time","trades"):
        if c in d: d[c]=pd.to_numeric(d[c],errors="coerce")
    for c in ("open","high","low","close","volume"):
        d[c]=pd.to_numeric(d[c],errors="coerce")
    d=d.dropna(subset=["open_time","open","high","low","close"]).drop_duplicates("open_time").sort_values("open_time")
    now=int(time.time()*1000)
    d=d[(d.open_time>=start_ms)&(d.open_time<end_ms)&(d.close_time<now)].reset_index(drop=True)
    # Strict timestamp continuity check for fixed-duration intervals.
    ms={"15m":900000,"30m":1800000,"1h":3600000,"2h":7200000,"4h":14400000,"6h":21600000,"8h":28800000,"12h":43200000,"1d":86400000}[tf]
    gaps=np.diff(d.open_time.to_numpy(dtype=np.int64))
    if len(gaps) and np.any(gaps!=ms):
        bad=int(np.sum(gaps!=ms))
        raise RuntimeError(f"{tf}: {bad} missing/irregular candle intervals; refusing silent gap fill")
    d.to_csv(path,index=False)
    return d

def cross_up(a,b):
    bp=b.shift(1) if hasattr(b,"shift") else b
    return (a>b)&(a.shift(1)<=bp)
def cross_dn(a,b):
    bp=b.shift(1) if hasattr(b,"shift") else b
    return (a<b)&(a.shift(1)>=bp)

def indicators(d):
    c,h,l,v=d.close,d.high,d.low,d.volume
    out={}
    for f,s in ((5,20),(10,30),(20,50)):
        a=c.ewm(span=f,adjust=False).mean(); b=c.ewm(span=s,adjust=False).mean()
        out[f"EMA{f}_{s}"]=(cross_up(a,b),cross_dn(a,b))
    for f,s in ((10,30),(20,50)):
        a=c.rolling(f).mean(); b=c.rolling(s).mean()
        out[f"SMA{f}_{s}"]=(cross_up(a,b),cross_dn(a,b))
    delta=c.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    out["RSI14_30_70"]=(cross_up(rsi,30),cross_dn(rsi,70))
    for f,s,g in ((12,26,9),(8,21,5)):
        m=c.ewm(span=f,adjust=False).mean()-c.ewm(span=s,adjust=False).mean()
        sig=m.ewm(span=g,adjust=False).mean()
        out[f"MACD{f}_{s}_{g}"]=(cross_up(m,sig),cross_dn(m,sig))
    for n in (10,20,40):
        r=c.pct_change(n)
        out[f"ROC{n}"]=(cross_up(r,0),cross_dn(r,0))
    tp=(h+l+c)/3
    for n in (14,20):
        ma=tp.rolling(n).mean(); md=(tp-ma).abs().rolling(n).mean()
        z=(tp-ma)/(0.015*md.replace(0,np.nan))
        out[f"CCI{n}"]=(cross_up(z,-100),cross_dn(z,100))
    for n,k in ((20,2.0),(20,2.5)):
        ma=c.rolling(n).mean(); sd=c.rolling(n).std()
        out[f"BB{n}_{k}"]=(cross_up(c,ma-k*sd),cross_dn(c,ma+k*sd))
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()
    up=h.diff(); dn=-l.diff()
    p=100*up.where((up>dn)&(up>0),0).ewm(alpha=1/14,adjust=False).mean()/atr
    m=100*dn.where((dn>up)&(dn>0),0).ewm(alpha=1/14,adjust=False).mean()/atr
    dx=100*(p-m).abs()/(p+m).replace(0,np.nan)
    adx=dx.ewm(alpha=1/14,adjust=False).mean()
    out["ADX20"]=(cross_up(adx,20)&(p>m),cross_up(adx,20)&(m>p))
    return {k:(a.fillna(False).to_numpy(bool),b.fillna(False).to_numpy(bool)) for k,(a,b) in out.items()}

def helper_filters(d):
    c,h,l,v=d.close,d.high,d.low,d.volume
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()/c
    ar=atr.rolling(100,min_periods=50).rank(pct=True)
    e=c.ewm(span=50,adjust=False).mean(); slope=e.pct_change(5)
    vm=v/v.rolling(20).mean()
    adx=indicators(d)["ADX20"]
    # Regime helper uses ADX level, not the ADX entry signal.
    up=h.diff(); dn=-l.diff()
    p=up.where((up>dn)&(up>0),0).ewm(alpha=1/14,adjust=False).mean()
    m=dn.where((dn>up)&(dn>0),0).ewm(alpha=1/14,adjust=False).mean()
    dx=100*(p-m).abs()/(p+m).replace(0,np.nan)
    adx_level=dx.ewm(alpha=1/14,adjust=False).mean()
    raw={
      "EMA50_uptrend":(c>e)&(slope>0),
      "EMA50_downtrend":(c<e)&(slope<0),
      "ATR_high_volatility":ar>=.70,
      "ATR_low_volatility":ar<=.30,
      "Volume_1p5x":vm>=1.5,
      "Volume_2x":vm>=2.0,
      "ADX_regime_ge20":adx_level>=20,
      "ADX_regime_lt20":adx_level<20,
    }
    return {k:x.fillna(False).to_numpy(bool) for k,x in raw.items()}

def make_returns(d,h):
    # Signal is known at candle i close; enter at candle i+1 open; exit at close of i+h.
    o=d.open.to_numpy(float); c=d.close.to_numpy(float); n=len(d)
    r=np.full(n,np.nan)
    valid=np.arange(n-h)>=0
    idx=np.arange(n-h)
    r[idx]=(c[idx+h]/o[idx+1]-1)*100
    return r

def metric(mask,ret,lo,hi):
    m=mask[lo:hi]&np.isfinite(ret[lo:hi]); x=ret[lo:hi][m]
    if not len(x): return {"n":0,"mean_pct":None,"median_pct":None,"win_rate_pct":None,"profit_factor":None}
    pos=x[x>0].sum(); neg=-x[x<0].sum()
    return {"n":int(len(x)),"mean_pct":float(x.mean()),"median_pct":float(np.median(x)),
            "win_rate_pct":float((x>0).mean()*100),
            "profit_factor":float(pos/neg) if neg>0 else None}

def rank_metric(m):
    if m["median_pct"] is None: return -1e9
    return m["median_pct"]

def evaluate(mask,ret,a,b,h):
    # Purge horizon-adjacent observations at both split boundaries.
    tr=metric(mask,ret,0,max(0,a-h))
    va=metric(mask,ret,min(len(mask),a+h),max(min(len(mask),a+h),b-h))
    oo=metric(mask,ret,min(len(mask),b+h),max(min(len(mask),b+h),len(mask)-h))
    return tr,va,oo

def run_tf(d,tf):
    n=len(d); a=int(n*.6); b=int(n*.8)
    sig=indicators(d); helpers=helper_filters(d)
    family={k:k.split("_")[0].split("0")[0] for k in sig}
    # Explicit family map to ensure parameter variants from the same family never stack.
    family={k:("EMA" if k.startswith("EMA") else "SMA" if k.startswith("SMA") else "RSI" if k.startswith("RSI") else "MACD" if k.startswith("MACD") else "ROC" if k.startswith("ROC") else "CCI" if k.startswith("CCI") else "BB" if k.startswith("BB") else "ADX") for k in sig}
    scopes=[]
    for di,direction in enumerate(("BUY","SELL")):
      for h in HORIZONS:
        ret=make_returns(d,h)
        ret=(ret if direction=="BUY" else -ret)-FEE_SLIPPAGE_PCT
        # Each seed is 2 distinct indicator families; helper is an independent optional filter.
        seed_candidates=[]; seen=set(); evaluated2=0
        names=list(sig)
        for x,y in itertools.combinations(names,2):
          if family[x]==family[y]: continue
          base=sig[x][di]&sig[y][di]; evaluated2+=1
          variants=[(None,base)]+[(hn,base&hm) for hn,hm in helpers.items()]
          for hn,mask in variants:
            key=((x,y),hn)
            if key in seen: continue
            seen.add(key); tr,va,oo=evaluate(mask,ret,a,b,h)
            if tr["n"]>=MIN_EVENTS and rank_metric(tr)>0:
              seed_candidates.append({"indicators":[x,y],"helper":hn,"train_score":rank_metric(tr)})
        seed_candidates.sort(key=lambda z:z["train_score"],reverse=True)
        beam=seed_candidates[:BEAM]
        stage_summaries=[{"stage":2,"evaluated":evaluated2,"eligible":len(seed_candidates),"retained":len(beam)}]
        stage_beams={2:beam}
        for stage in range(3,9):
          expanded=[]; dedup=set(); eval_count=0
          for p in beam:
            used={family[z] for z in p["indicators"]}
            for x in names:
              if family[x] in used: continue
              inds=tuple(sorted(p["indicators"]+[x]))
              key=(inds,p["helper"])
              if key in dedup: continue
              dedup.add(key); eval_count+=1
              mask=np.ones(n,dtype=bool)
              for z in inds: mask &= sig[z][di]
              if p["helper"]: mask &= helpers[p["helper"]]
              tr,va,oo=evaluate(mask,ret,a,b,h)
              if tr["n"]>=MIN_EVENTS and rank_metric(tr)>0:
                expanded.append({"indicators":list(inds),"helper":p["helper"],"train_score":rank_metric(tr)})
          expanded.sort(key=lambda z:z["train_score"],reverse=True)
          beam=expanded[:BEAM]; stage_beams[stage]=beam
          stage_summaries.append({"stage":stage,"evaluated":eval_count,"eligible":len(expanded),"retained":len(beam)})
          if not beam: break
        # Final selection is validation-only among stage-8 train beam; OOS remains untouched.
        final=[]
        for p in stage_beams.get(8,[]):
          mask=np.ones(n,dtype=bool)
          for z in p["indicators"]: mask &= sig[z][di]
          if p["helper"]: mask &= helpers[p["helper"]]
          tr,va,oo=evaluate(mask,ret,a,b,h)
          if va["n"]>=MIN_EVENTS:
            final.append({"indicators":p["indicators"],"helper":p["helper"],"train":tr,"validation":va,"oos":oo})
        final.sort(key=lambda z:(z["validation"]["median_pct"] if z["validation"]["median_pct"] is not None else -1e9),reverse=True)
        scopes.append({"direction":direction,"horizon":h,"stage_counts":stage_summaries,"stage8_validation_qualified":len(final),"top_validation":final[:20]})
    return {"candles":n,"first_open_utc":pd.to_datetime(d.open_time.iloc[0],unit="ms",utc=True).isoformat(),
            "last_open_utc":pd.to_datetime(d.open_time.iloc[-1],unit="ms",utc=True).isoformat(),"scopes":scopes}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--start",default="2024-01-01")
    ap.add_argument("--end",default=None)
    ap.add_argument("--timeframes",nargs="*",default=list(TFS),choices=TFS)
    ap.add_argument("--smoke",action="store_true",help="limit archive retrieval to one month and one timeframe")
    args=ap.parse_args()
    end=args.end or (datetime.now(timezone.utc).date()+timedelta(days=1)).strftime("%Y-%m-%d")
    start=args.start
    tfs=args.timeframes
    if args.smoke:
      end=(pd.Timestamp(start)+pd.Timedelta(days=31)).strftime("%Y-%m-%d")
      tfs=tfs[:1]
    cache=Path("data/usdm_futures/BTCUSDT")
    result={"symbol":"BTCUSDT","market":"Binance USDⓈ-M perpetual futures","data_source":"Binance Public Data archive (futures/um/klines)","start":start,"end_exclusive":end,"timeframes":{},"method":{"splits":"chronological 60/20/20; horizon-purged","signal":"candle-close signal, next-candle-open entry, close exit at horizon","horizons":list(HORIZONS),"cost_round_trip_pct":FEE_SLIPPAGE_PCT,"cost_note":"illustrative fee+slippage estimate; user fee tier, funding, liquidation, spread and market impact not modeled","min_events_per_train_validation":MIN_EVENTS,"selection":"Train-only beam expansion stages 2-8; Validation-only final qualification; OOS reported, never used for selection","combination":"strict AND; at most one variant from each of eight indicator families; independent helper filter carried as separate candidate dimension","beam_width":BEAM},"research_only":True}
    for tf in tfs:
      d=load_candles(tf,start,end,cache)
      if len(d)<500: raise RuntimeError(f"{tf}: only {len(d)} candles; require >=500")
      result["timeframes"][tf]=run_tf(d,tf)
      print(json.dumps({"timeframe":tf,"candles":len(d),"scope_count":len(result["timeframes"][tf]["scopes"])}),flush=True)
    out=Path("data/research/usdm_btc"); out.mkdir(parents=True,exist_ok=True)
    target=out/"btc_usdm_futures_stages2to8.json"
    target.write_text(json.dumps(result,indent=2,allow_nan=False))
    lines=["# BTCUSDT Binance USD-M Futures R&D — stages 2 to 8","",
      f"- Data: Binance Public Data USD-M Futures klines; {start} through {end} (end exclusive)",
      f"- Timeframes completed: {', '.join(result['timeframes'])}",
      "- Directions: BUY and SELL; horizons: 1, 3, 6, 12 candles",
      "- Candidate construction: strict AND; one variant per indicator family; optional independent helper filter",
      "- Selection: Train-only beam; Validation-only final qualification; OOS never used for selection",
      f"- Illustrative round-trip cost deduction: {FEE_SLIPPAGE_PCT:.3f}% (funding, liquidation, market impact and account-specific fees not modeled)",
      f"- Beam width: {BEAM}; minimum events per Train/Validation: {MIN_EVENTS}", "",
      "## Stage-8 validation-qualified candidates",""]
    qualified=0
    for tf,td in result["timeframes"].items():
      lines += [f"### {tf}",""]
      for scope in td["scopes"]:
        counts=" | ".join(f"S{z['stage']}: eval {z['evaluated']}, eligible {z['eligible']}, retained {z['retained']}" for z in scope["stage_counts"])
        lines += [f"**{scope['direction']} / horizon {scope['horizon']}** — {counts}",
                  f"Validation-qualified: {scope['stage8_validation_qualified']}",""]
        for rank,c in enumerate(scope["top_validation"][:5],1):
          qualified+=1
          lines += [f"{rank}. `{', '.join(c['indicators'])}`; helper: `{c['helper'] or 'none'}`",
            f"   - Train: n={c['train']['n']}, mean={c['train']['mean_pct']}, median={c['train']['median_pct']}, win={c['train']['win_rate_pct']}%",
            f"   - Validation: n={c['validation']['n']}, mean={c['validation']['mean_pct']}, median={c['validation']['median_pct']}, win={c['validation']['win_rate_pct']}%",
            f"   - OOS (report-only): n={c['oos']['n']}, mean={c['oos']['mean_pct']}, median={c['oos']['median_pct']}, win={c['oos']['win_rate_pct']}%",""]
    lines += ["## Interpretation","",
      f"Number of top-five candidate records shown: {qualified}. A candidate is not considered robust solely because its OOS return is positive; Train and Validation consistency, sample size, costs and independent follow-up are required.",
      "This is a research screen, not a complete futures execution backtest. No operational DNA, live signal logic, capital allocation or orders are changed."]
    report=out/"btc_usdm_futures_stages2to8.md"
    report.write_text("\n".join(lines)+"\n")
    print(json.dumps({"completed_timeframes":list(result["timeframes"]),"report":str(target),"markdown":str(report),"validation_qualified_top5_records":qualified},indent=2),flush=True)

if __name__=="__main__": main()
