"""Isolated BTCUSDT USD-M Futures R&D. No production imports, orders, or DNA writes."""
import argparse, itertools, json, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests

BASE="https://fapi.binance.com/fapi/v1/klines"
TFS={"15m":"15m","30m":"30m","1h":"1h","2h":"2h","4h":"4h","6h":"6h","8h":"8h","12h":"12h","1d":"1d"}
HORIZONS=(1,3,6,12)
FEE_SLIPPAGE_PCT=0.12
MIN_EVENTS=30
FAMILIES=("EMA","SMA","RSI","MACD","ROC","CCI","BOLL","ADX")
def candles(tf,start,end):
    p=Path("data/usdm_futures/BTCUSDT"); p.mkdir(parents=True,exist_ok=True)
    f=p/(tf+".csv")
    if f.exists():
        d=pd.read_csv(f)
        if len(d) and int(d.open_time.iloc[0])<=start and int(d.open_time.iloc[-1])>=end-1:
            return d
    rows=[]; cur=start; sess=requests.Session()
    while cur<end:
        r=sess.get(BASE,params={"symbol":"BTCUSDT","interval":tf,"startTime":cur,"endTime":end,"limit":1500},timeout=30)
        r.raise_for_status(); a=r.json()
        if not a: break
        rows.extend(a); nxt=int(a[-1][0])+1
        if nxt<=cur: raise RuntimeError("Pagination did not advance")
        cur=nxt
        if len(a)<1500: break
        time.sleep(.08)
    cols=["open_time","open","high","low","close","volume","close_time","quote_volume","trades","taker_base","taker_quote","ignore"]
    d=pd.DataFrame(rows,columns=cols)
    if d.empty: raise RuntimeError("No futures candles returned")
    for c in ("open","high","low","close","volume"): d[c]=pd.to_numeric(d[c],errors="coerce")
    now=int(time.time()*1000); d=d[d.close_time<now].drop_duplicates("open_time").sort_values("open_time")
    d.to_csv(f,index=False); return d
def catalog(d):
    c,h,l,v=d.close,d.high,d.low,d.volume
    out={}
    def cross(a,b,up=True):
        return (a>b)&(a.shift(1)<=b.shift(1)) if up else (a<b)&(a.shift(1)>=b.shift(1))
    for fast,slow in ((5,20),(10,30),(20,50)):
        a=c.ewm(span=fast,adjust=False).mean(); b=c.ewm(span=slow,adjust=False).mean()
        out[f"EMA_{fast}_{slow}"]=(cross(a,b),cross(a,b,False))
    for fast,slow in ((10,30),(20,50)):
        a=c.rolling(fast).mean(); b=c.rolling(slow).mean()
        out[f"SMA_{fast}_{slow}"]=(cross(a,b),cross(a,b,False))
    delta=c.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    out["RSI_cross30"]=(cross(rsi,30),cross(rsi,70,False))
    for fast,slow,sig in ((12,26,9),(8,21,5)):
        m=c.ewm(span=fast,adjust=False).mean()-c.ewm(span=slow,adjust=False).mean(); s=m.ewm(span=sig,adjust=False).mean()
        out[f"MACD_{fast}_{slow}_{sig}"]=(cross(m,s),cross(m,s,False))
    for n in (10,20,40):
        roc=c.pct_change(n)
        out[f"ROC_{n}"]=(cross(roc,0),cross(roc,0,False))
    tp=(h+l+c)/3
    for n in (14,20):
        ma=tp.rolling(n).mean(); md=(tp-ma).abs().rolling(n).mean(); cci=(tp-ma)/(0.015*md.replace(0,np.nan))
        out[f"CCI_{n}"]=(cross(cci,-100),cross(cci,100,False))
    for n,k in ((20,2.0),(20,2.5)):
        ma=c.rolling(n).mean(); sd=c.rolling(n).std()
        out[f"BOLL_{n}_{k}"]=(cross(c,ma-k*sd),cross(c,ma+k*sd,False))
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()
    up=h.diff(); dn=-l.diff(); pdm=up.where((up>dn)&(up>0),0); mdm=dn.where((dn>up)&(dn>0),0)
    pdi=100*pdm.ewm(alpha=1/14,adjust=False).mean()/atr
    mdi=100*mdm.ewm(alpha=1/14,adjust=False).mean()/atr
    dx=100*(pdi-mdi).abs()/(pdi+mdi).replace(0,np.nan); adx=dx.ewm(alpha=1/14,adjust=False).mean()
    out["ADX20"]=(cross(adx,20)&(pdi>mdi),cross(adx,20)&(mdi>pdi))
    return {k:(a.fillna(False).to_numpy(bool),b.fillna(False).to_numpy(bool)) for k,(a,b) in out.items()}
def helpers(d):
    c,h,l,v=d.close,d.high,d.low,d.volume
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()/c
    rank=atr.rolling(100,min_periods=50).rank(pct=True)
    e=c.ewm(span=50,adjust=False).mean(); slope=e.pct_change(5)
    vm=v/v.rolling(20).mean()
    return {
      "EMA50_uptrend":((c>e)&(slope>0)).to_numpy(bool),
      "EMA50_downtrend":((c<e)&(slope<0)).to_numpy(bool),
      "ATR_top30pct":(rank>=.70).to_numpy(bool),
      "ATR_bottom30pct":(rank<=.30).to_numpy(bool),
      "Volume_1p5x":(vm>=1.5).to_numpy(bool),
      "Volume_2x":(vm>=2).to_numpy(bool),
      "ADX_regime_20":(adx_calc(h,l,c)>=20).to_numpy(bool),
    }
def adx_calc(h,l,c):
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean(); u=h.diff(); dn=-l.diff()
    p=100*u.where((u>dn)&(u>0),0).ewm(alpha=1/14,adjust=False).mean()/atr
    m=100*dn.where((dn>u)&(dn>0),0).ewm(alpha=1/14,adjust=False).mean()/atr
    return (100*(p-m).abs()/(p+m).replace(0,np.nan)).ewm(alpha=1/14,adjust=False).mean()
def stat(mask,ret,lo,hi):
    x=ret[lo:hi][mask[lo:hi]]; x=x[np.isfinite(x)]
    return {"n":int(len(x)),"mean":float(x.mean()) if len(x) else None,"median":float(np.median(x)) if len(x) else None,"win":float((x>0).mean()) if len(x) else None}
def run_scope(d,tf,stage):
    n=len(d); a=int(n*.6); b=int(n*.8); sig=catalog(d); helpm=helpers(d)
    fam={k:k.split("_")[0] for k in sig}
    close=d.close.to_numpy(float); out=[]
    prev=[]
    # Stage 2 generates pairs; later stages expand the prior-stage train-ranked beam.
    for direction,di in (("BUY",0),("SELL",1)):
      for horizon in HORIZONS:
        ret=np.full(n,np.nan); ret[:-horizon]=(close[horizon:]/close[:-horizon]-1)*(1 if di==0 else -1)*100-FEE_SLIPPAGE_PCT
        if stage==2:
          parents=[]
          for x,y in itertools.combinations(sig,2):
            if fam[x]==fam[y]: continue
            mask=sig[x][di]&sig[y][di]
            tr=stat(mask,ret,0,a-horizon)
            if tr["n"]>=MIN_EVENTS and tr["median"] is not None and tr["median"]>0:
              parents.append({"inds":[x,y],"helper":None,"train":tr["median"]})
              for hn,hm in helpm.items():
                m=mask&hm; z=stat(m,ret,0,a-horizon)
                if z["n"]>=MIN_EVENTS and z["median"] is not None and z["median"]>0:
                  parents.append({"inds":[x,y],"helper":hn,"train":z["median"]})
        else:
          parents=prev.get((direction,horizon),[])
        expanded=[]; seen=set()
        for p in parents:
          used={fam[x] for x in p["inds"]}
          for x in sig:
            if fam[x] in used: continue
            inds=sorted(p["inds"]+[x]); key=(tuple(inds),p["helper"])
            if key in seen: continue
            seen.add(key); mask=np.ones(n,dtype=bool)
            for z in inds: mask &= sig[z][di]
            if p["helper"]: mask &= helpm[p["helper"]]
            tr=stat(mask,ret,0,a-horizon)
            if tr["n"]<MIN_EVENTS or tr["median"] is None or tr["median"]<=0: continue
            expanded.append({"inds":inds,"helper":p["helper"],"train":tr["median"]})
            if p["helper"] is None:
              for hn,hm in helpm.items():
                mk=mask&hm; st=stat(mk,ret,0,a-horizon)
                k2=(tuple(inds),hn)
                if k2 not in seen and st["n"]>=MIN_EVENTS and st["median"] is not None and st["median"]>0:
                  seen.add(k2); expanded.append({"inds":inds,"helper":hn,"train":st["median"]})
        expanded.sort(key=lambda z:z["train"],reverse=True)
        beam=expanded[:80]
        prev[(direction,horizon)]=beam
        final=[]
        for p in beam:
          mask=np.ones(n,dtype=bool)
          for z in p["inds"]: mask &= sig[z][di]
          if p["helper"]: mask &= helpm[p["helper"]]
          final.append({**p,"train":stat(mask,ret,0,a-horizon),"validation":stat(mask,ret,a,b-horizon),"oos":stat(mask,ret,b,n-horizon)})
        out.append({"direction":direction,"horizon":horizon,"input_parent_count":len(parents),"evaluated_count":len(expanded),"retained_count":len(final),"top":final[:80]})
    return out
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--stage",type=int,default=2,choices=range(2,8)); ap.add_argument("--start",default="2024-01-01"); ap.add_argument("--end",default=None); args=ap.parse_args()
    start=int(pd.Timestamp(args.start,tz="UTC").timestamp()*1000); end=int(pd.Timestamp(args.end,tz="UTC").timestamp()*1000) if args.end else int(time.time()*1000)
    results={"symbol":"BTCUSDT","market":"BINANCE_USDM_FUTURES","stage":args.stage,"start":args.start,"timeframes":{},"cost_assumption":{"round_trip_pct":FEE_SLIPPAGE_PCT,"note":"illustrative only; funding excluded"},"selection":"Train-only screening; validation/OOS reported, not used to select","research_only":True}
    for tf in TFS:
      d=candles(tf,start,end)
      if len(d)<500: raise RuntimeError(f"{tf}: insufficient candles {len(d)}")
      results["timeframes"][tf]={"candles":len(d),"first":pd.to_datetime(d.open_time.iloc[0],unit="ms",utc=True).isoformat(),"last":pd.to_datetime(d.open_time.iloc[-1],unit="ms",utc=True).isoformat(),"results":run_scope(d,tf,args.stage)}
    p=Path("data/research/usdm_btc"); p.mkdir(parents=True,exist_ok=True)
    (p/f"stage{args.stage}.json").write_text(json.dumps(results,indent=2,allow_nan=False))
    print(json.dumps({"stage":args.stage,"symbol":"BTCUSDT","timeframes":{k:v["candles"] for k,v in results["timeframes"].items()},"artifact":str(p/f"stage{args.stage}.json")},indent=2))
if __name__=="__main__": main()
