"""Research-only broad BTC indicator sweep."""
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import numpy as np
import pandas as pd
from RnD.usdm_futures_btc_research import load_candles, make_returns, metric, FEE_SLIPPAGE_PCT
from RnD.chart_pullback_rules import chart_events
from RnD.causal_patterns_v4 import harmonic, classic, fan, smc
from RnD.research_quality_v3 import deduplicate, equity_stats, nonoverlap_indices

START=(pd.Timestamp.now(tz="UTC").normalize()-pd.DateOffset(years=3)).strftime("%Y-%m-%d")
END=(pd.Timestamp.now(tz="UTC").normalize()+pd.Timedelta(days=1)).strftime("%Y-%m-%d")
TFS=("15m","30m","1h","2h","4h","6h","8h","12h","1d")
HORIZONS=(3,6)
FIB=(.236,.382,.5,.618,.786,.888,1.,1.272,1.44,1.618)

def cu(a,b): return ((a>b)&(a.shift(1)<=b.shift(1))).fillna(False)
def cd(a,b): return ((a<b)&(a.shift(1)>=b.shift(1))).fillna(False)
def mk(x): return x.fillna(False).to_numpy(bool)

def swings(d,left,right):
    """Confirmed pivots: evaluate the full left+right window at confirmation bar.
    At row t, the candidate is t-right and all right-side candles are already closed.
    """
    width=left+right+1
    high_window=d.high.rolling(width,min_periods=width).max()
    low_window=d.low.rolling(width,min_periods=width).min()
    ph=d.high.shift(right); pl=d.low.shift(right)
    sh=ph.where(ph.eq(high_window)).ffill()
    sl=pl.where(pl.eq(low_window)).ffill()
    return sh,sl

def pivots(d):
    x=d.copy(); x["day"]=pd.to_datetime(x.open_time,unit="ms",utc=True).dt.floor("D")
    q=x.groupby("day").agg(H=("high","max"),L=("low","min"),C=("close","last"))
    q["P"]=(q.H+q.L+q.C)/3; q["R1"]=2*q.P-q.L; q["S1"]=2*q.P-q.H
    q["R2"]=q.P+(q.H-q.L); q["S2"]=q.P-(q.H-q.L); q=q.shift(1)
    days=pd.Index(x.day)
    return {k:pd.Series(days.map(q[k]),index=x.index,dtype=float) for k in ("P","R1","S1","R2","S2")}

def signals(d,tf):
    c,h,l,o,v=d.close,d.high,d.low,d.open,d.volume; out={}
    def add(f,n,b,s): out[n]=(f,mk(b),mk(s))
    # Confirmed structure swings; SMC is evaluated separately below.
    for a,b in ((2,2),(3,3),(5,3),(5,5),(8,5)):
        sh,sl=swings(d,a,b)
        add("Structure",f"Structure_swing_{a}_{b}",cu(c,sh),cd(c,sl))
    # Daily floor pivots from previous completed UTC day.
    pv=pivots(d)
    for k,b,s in (("P",cu(c,pv["P"]),cd(c,pv["P"])),("R1S1",cu(c,pv["S1"]),cd(c,pv["R1"])),("R2S2",cu(c,pv["S2"]),cd(c,pv["R2"]))):
        add("Pivot",f"Pivot_{k}",b,s)
    # Independent causal trend and support/resistance families.
    for fast,slow in ((10,30),(20,50),(20,100),(50,200)):
        ef=c.ewm(span=fast,adjust=False).mean(); es=c.ewm(span=slow,adjust=False).mean()
        add("Trend",f"Trend_EMA_{fast}_{slow}",cu(ef,es),cd(ef,es))
    for look in (20,50,100,200):
        resistance=h.shift(1).rolling(look).max(); support=l.shift(1).rolling(look).min()
        add("SupportResistance",f"SR_break_{look}",cu(c,resistance),cd(c,support))
        add("SupportResistance",f"SR_reject_{look}",(l<=support)&(c>support)&(c>o),(h>=resistance)&(c<resistance)&(c<o))
    # Ichimoku parameter sets; no forward-displaced spans.
    for t,k,ss in ((7,22,44),(9,26,52),(10,30,60),(12,36,72)):
        ten=(h.rolling(t).max()+l.rolling(t).min())/2
        kij=(h.rolling(k).max()+l.rolling(k).min())/2
        sa=(ten+kij)/2; sb=(h.rolling(ss).max()+l.rolling(ss).min())/2
        top=pd.concat([sa,sb],axis=1).max(axis=1); bot=pd.concat([sa,sb],axis=1).min(axis=1)
        add("Ichimoku",f"Ichimoku_{t}_{k}_{ss}",(c>top)&(ten>kij)&(c.shift(1)<=top.shift(1)),(c<bot)&(ten<kij)&(c.shift(1)>=bot.shift(1)))
    # RSI periods x threshold variants.
    delta=c.diff()
    for n in (7,9,14,21,28):
        g=delta.clip(lower=0).ewm(alpha=1/n,adjust=False).mean(); z=(-delta.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean()
        r=100-100/(1+g/z.replace(0,np.nan))
        for lo,hi in ((20,80),(25,75),(30,70),(35,65)):
            add("RSI",f"RSI_{n}_{lo}_{hi}",cu(r,pd.Series(lo,index=d.index)),cd(r,pd.Series(hi,index=d.index)))
    # AO variants.
    mid=(h+l)/2
    for f,s in ((3,21),(5,30),(5,34),(8,34),(10,50),(13,34)):
        ao=mid.rolling(f).mean()-mid.rolling(s).mean(); sig=ao.rolling(5).mean()
        add("AO",f"AO_{f}_{s}_zero",cu(ao,pd.Series(0.,index=d.index)),cd(ao,pd.Series(0.,index=d.index)))
        add("AO",f"AO_{f}_{s}_signal",cu(ao,sig),cd(ao,sig))
    # EMA touch proxies removed: only anchored five-bar chart retests qualify.
    # Chart-level breakout/retest: only retests at least five completed bars after breakout.
    for lookback in (20,50):
        ev=chart_events(d,tf,lookback)
        for event in ("BUY_break","SELL_break","BUY_retest","SELL_retest"):
            buy_mask=ev[event] if event.startswith("BUY") else np.zeros(len(d),dtype=bool)
            sell_mask=ev[event] if event.startswith("SELL") else np.zeros(len(d),dtype=bool)
            add("Pullback" if "retest" in event else "Structure",f"Chart_{lookback}_{event}",
                pd.Series(buy_mask,index=d.index),pd.Series(sell_mask,index=d.index))
    # Strong candles: engulfing, pin bars, doji reversals.
    body=(c-o).abs(); rng=(h-l).replace(0,np.nan)
    upper=h-pd.concat([o,c],axis=1).max(axis=1); lower=pd.concat([o,c],axis=1).min(axis=1)-l
    bull=(c>o)&(c.shift(1)<o.shift(1))&(o<=c.shift(1))&(c>=o.shift(1))
    bear=(c<o)&(c.shift(1)>o.shift(1))&(o>=c.shift(1))&(c<=o.shift(1))
    add("Candles","Candle_Engulfing",bull,bear)
    for w in (1.5,2.,2.5,3.):
        add("Candles",f"Candle_Pinbar_{w}",(lower>=w*body)&(upper<=body)&(c>o),(upper>=w*body)&(lower<=body)&(c<o))
    for q in (.25,.35,.45):
        add("Candles",f"Candle_DojiReversal_{q}",(body/rng<=q)&(c.shift(1)<o.shift(1))&(c>o),(body/rng<=q)&(c.shift(1)>o.shift(1))&(c<o))
    # Fibonacci: rolling swing-range support/resistance reactions, separate from retracement crossings.
    for n in (34,55,89,144,200):
        hi=h.shift(1).rolling(n).max(); lo=l.shift(1).rolling(n).min(); span=(hi-lo).replace(0,np.nan)
        for lv in FIB:
            line=lo+span*lv
            tol=(h-l).rolling(14).mean()
            buy=(l<=line+0.15*tol)&(c>line)&(c>o)
            sell=(h>=line-0.15*tol)&(c<line)&(c<o)
            add("Fibonacci",f"FibReaction_{n}_{lv}",buy,sell)
    # Rolling range retracement/extension remain separately labelled proxies.
    for n in (34,55,89,144,200):
        hi=h.shift(1).rolling(n).max(); lo=l.shift(1).rolling(n).min(); span=(hi-lo).replace(0,np.nan)
        for lv in FIB:
            line=lo+span*lv
            add("FibRetracement",f"FibRet_{n}_{lv}",cu(c,line),cd(c,line))
        for lv in (1.,1.272,1.44,1.618):
            add("FibExtension",f"FibExt_{n}_{lv}",cu(c,hi+span*(lv-1)),cd(c,lo-span*(lv-1)))
    for left,right in ((3,3),(5,3),(5,5)):
        for tol in (.03,.05):
            for name,(buy,sell) in harmonic(d,left,right,tol).items():
                add("Harmonic",f"Harmonic_{name}_{left}_{right}_{tol}",pd.Series(buy,index=d.index),pd.Series(sell,index=d.index))
        for tol in (.005,.01):
            for name,(buy,sell) in classic(d,left,right,tol).items():
                add("Classic",f"Classic_{name}_{left}_{right}_{tol}",pd.Series(buy,index=d.index),pd.Series(sell,index=d.index))
        for ratio,(buy,sell) in fan(d,left,right,FIB).items():
            add("FibFan",f"FibFan_{left}_{right}_{ratio}",pd.Series(buy,index=d.index),pd.Series(sell,index=d.index))
        for name,(buy,sell) in smc(d,left,right).items():
            add("SMC",f"SMC_{name}_{left}_{right}",pd.Series(buy,index=d.index),pd.Series(sell,index=d.index))
    return out

def combine_family_masks(family_masks, window):
    """Emit only when EVERY selected family has fired within the same trailing window.

    A family may fire on an earlier candle and another on the current candle;
    the combined event is emitted on the first candle where all are represented.
    The window is causal (current candle and preceding window-1 candles only).
    """
    if window not in (1, 3, 5):
        raise ValueError("window must be 1, 3, or 5")
    if not family_masks:
        raise ValueError("at least one family mask is required")
    arrays=[np.asarray(mask,dtype=bool) for mask in family_masks]
    n=len(arrays[0])
    if any(a.ndim != 1 or len(a) != n for a in arrays):
        raise ValueError("family masks must be equal-length 1D arrays")
    counts=np.zeros(n,dtype=np.uint16)
    for mask in arrays:
        active=mask if window==1 else pd.Series(mask).rolling(window,min_periods=1).max().to_numpy(bool)
        counts += active
    return counts == len(arrays)


def helper_masks(d):
    """Auxiliary regime filters; all masks use information available at candle close."""
    c,h,l,o,v=d.close,d.high,d.low,d.open,d.volume
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()
    e={}
    # EMA and simple moving-average direction / price regime
    for n in (9,20,50,100,200):
        ema=c.ewm(span=n,adjust=False).mean()
        sma=c.rolling(n).mean()
        e[f"EMA{n}_bull"]=(c>ema).fillna(False).to_numpy(bool)
        e[f"EMA{n}_bear"]=(c<ema).fillna(False).to_numpy(bool)
        e[f"MA{n}_bull"]=(c>sma).fillna(False).to_numpy(bool)
        e[f"MA{n}_bear"]=(c<sma).fillna(False).to_numpy(bool)
    vm=v/v.rolling(20).mean()
    up=h.diff(); dn=-l.diff()
    p=up.where((up>dn)&(up>0),0).ewm(alpha=1/14,adjust=False).mean()
    m=dn.where((dn>up)&(dn>0),0).ewm(alpha=1/14,adjust=False).mean()
    dx=100*(p-m).abs()/(p+m).replace(0,np.nan)
    adx=dx.ewm(alpha=1/14,adjust=False).mean()
    e.update({"ADX_ge20":(adx>=20).fillna(False).to_numpy(bool),
      "ADX_ge25":(adx>=25).fillna(False).to_numpy(bool),
      "ADX_lt20":(adx<20).fillna(False).to_numpy(bool),
      "Volume_ge1.2x":(vm>=1.2).fillna(False).to_numpy(bool),
      "Volume_ge1.5x":(vm>=1.5).fillna(False).to_numpy(bool),
      "Volume_ge2x":(vm>=2).fillna(False).to_numpy(bool),
      "ATR_above_median":(atr>=atr.rolling(100,min_periods=50).median()).fillna(False).to_numpy(bool)})
    # Stochastic Oscillator (SO): K/D regimes
    for n,sm in ((9,3),(14,3),(21,5)):
        lo=l.rolling(n).min(); hi=h.rolling(n).max()
        k=100*(c-lo)/(hi-lo).replace(0,np.nan); dline=k.rolling(sm).mean()
        e[f"SO_{n}_{sm}_bull"]=((k>dline)&(k<80)).fillna(False).to_numpy(bool)
        e[f"SO_{n}_{sm}_bear"]=((k<dline)&(k>20)).fillna(False).to_numpy(bool)
    # Momentum levels and direction
    for n in (5,10,14,20):
        mom=c-c.shift(n)
        e[f"Momentum{n}_bull"]=(mom>0).fillna(False).to_numpy(bool)
        e[f"Momentum{n}_bear"]=(mom<0).fillna(False).to_numpy(bool)
    # CCI regimes
    tp=(h+l+c)/3
    for n in (14,20,30):
        ma=tp.rolling(n).mean()
        md=tp.rolling(n).apply(lambda x: np.mean(np.abs(x-np.mean(x))),raw=True)
        cci=(tp-ma)/(0.015*md.replace(0,np.nan))
        e[f"CCI{n}_bull"]=(cci>0).fillna(False).to_numpy(bool)
        e[f"CCI{n}_bear"]=(cci<0).fillna(False).to_numpy(bool)
        e[f"CCI{n}_strong_bull"]=(cci>100).fillna(False).to_numpy(bool)
        e[f"CCI{n}_strong_bear"]=(cci< -100).fillna(False).to_numpy(bool)
    # MACD regimes
    for fast,slow,signal in ((12,26,9),(8,21,5),(5,35,5)):
        macd=c.ewm(span=fast,adjust=False).mean()-c.ewm(span=slow,adjust=False).mean()
        sig=macd.ewm(span=signal,adjust=False).mean()
        e[f"MACD_{fast}_{slow}_{signal}_bull"]=((macd>sig)&(macd>0)).fillna(False).to_numpy(bool)
        e[f"MACD_{fast}_{slow}_{signal}_bear"]=((macd<sig)&(macd<0)).fillna(False).to_numpy(bool)
    # Elliott-wave-inspired trend phase proxy, not a discretionary wave count:
    # use only confirmed 5/5 pivots, then classify higher-high/higher-low vs lower-high/lower-low.
    ph=h.shift(5).where(h.shift(5).eq(h.rolling(11).max()))
    pl=l.shift(5).where(l.shift(5).eq(l.rolling(11).min()))
    last_h=ph.ffill(); last_l=pl.ffill()
    prior_h=ph.ffill().shift(1); prior_l=pl.ffill().shift(1)
    # Compare newly confirmed pivots with the preceding confirmed pivot.
    hh=(ph.notna()&(ph>prior_h)); hl=(pl.notna()&(pl>prior_l))
    lh=(ph.notna()&(ph<prior_h)); ll=(pl.notna()&(pl<prior_l))
    bull=(hh|hl).rolling(8,min_periods=1).max().astype(bool)&(last_h>prior_h)&(last_l>prior_l)
    bear=(lh|ll).rolling(8,min_periods=1).max().astype(bool)&(last_h<prior_h)&(last_l<prior_l)
    e["Elliott_proxy_bull"]=bull.fillna(False).to_numpy(bool)
    e["Elliott_proxy_bear"]=bear.fillna(False).to_numpy(bool)
    return e

def trade_summary(mask, ret, raw, start, end, horizon):
    """OOS, sequential non-overlapping trades. Gross excludes costs; net includes them."""
    ix=np.flatnonzero(mask[start:end] & np.isfinite(ret[start:end]) & np.isfinite(raw[start:end]))+start
    ix=nonoverlap_indices(ix,horizon)
    net=ret[ix]; gross=raw[ix]
    n=len(ix)
    return {"trades":n,"wins":int((net>0).sum()),"losses":int((net<0).sum()),"breakeven":int((net==0).sum()),
      "win_pct":float((net>0).mean()*100) if n else None,
      "loss_pct":float((net<0).mean()*100) if n else None,
      "gross_profit_pct":float(gross[gross>0].sum()),
      "gross_loss_pct":float(-gross[gross<0].sum()),
      "gross_compounded_pct":equity_stats(gross)["return_pct"],
      "net_compounded_pct":equity_stats(net)["return_pct"],
      "net_max_drawdown_pct":equity_stats(net)["max_drawdown_pct"],
      "initial_usd":1000,"gross_final_usd":1000*(1+equity_stats(gross)["return_pct"]/100),
      "net_final_usd":1000*(1+equity_stats(net)["return_pct"]/100)}

def main():
    symbol=os.environ.get("SYMBOL","BTCUSDT").upper()
    report={"research_only":True,"symbol":symbol,"market":"Binance USD-M perpetual","start":START,"end_exclusive":END,
      "timeframes":{},"cost_round_trip_pct":FEE_SLIPPAGE_PCT,"horizons_bars":list(HORIZONS),
      "split":"chronological 60/20/20; horizon-purged","entry":"signal at close, entry next candle open","exit":"close after 3 or 6 bars",
      "minimum_train_validation_events":30,"selection":"validation only; OOS never used for selection",
      "caveats":["Pattern detectors use confirmed pivots and heuristic tolerances; not all variants are covered.","Fibonacci retracement and extension use rolling-range proxies; fan uses confirmed swing rays.","SMC order blocks are heuristic; Ichimoku spans are unshifted.","Daily floor pivots use previous completed UTC day.","Funding, liquidation, account-specific fees and market impact are not modeled."]}
    for tf in TFS:
        d=load_candles(tf,START,END,Path(f"data/usdm_futures/{symbol}"),symbol=symbol)
        if len(d)<500: raise RuntimeError(f"{tf}: insufficient candles {len(d)}")
        n=len(d); a=int(n*.6); b=int(n*.8)
        sig, aliases=deduplicate(signals(d,tf),a-6); helpers=helper_masks(d)
        res={"candles":n,"first":pd.to_datetime(d.open_time.iloc[0],unit="ms",utc=True).isoformat(),
          "last":pd.to_datetime(d.open_time.iloc[-1],unit="ms",utc=True).isoformat(),"independent":{},"with_helpers":{},"combination_sizes":{},"top_combinations":[]}
        res["duplicate_aliases"]=[{"signal":k[0],"side":k[1],"canonical":v} for k,v in aliases.items()]
        for hor in HORIZONS:
            raw=make_returns(d,hor)
            for direction,di in (("BUY",0),("SELL",1)):
                ret=(raw if di==0 else -raw)-FEE_SLIPPAGE_PCT
                rows=[]
                for name,(fam,buy,sell) in sig.items():
                    mask=buy if di==0 else sell
                    tr=metric(mask,ret,0,a-hor); va=metric(mask,ret,a+hor,b-hor); oo=metric(mask,ret,b+hor,n-hor)
                    row={"name":name,"family":fam,"direction":direction,"horizon":hor,"train":tr,"validation":va,"oos":oo,
                      "eligible":tr["n"]>=30 and va["n"]>=30}
                    ix=np.flatnonzero(mask[b+hor:n-hor] & np.isfinite(ret[b+hor:n-hor]))+(b+hor)
                    ix=nonoverlap_indices(ix,hor)
                    row["oos_nonoverlap_equity"]=equity_stats(ret[ix])
                    row["oos_trade_summary"]=trade_summary(mask,ret,raw if di==0 else -raw,b+hor,n-hor,hor)
                    rows.append(row)
                    for hn,hm in helpers.items():
                        mm=mask&hm
                        key=f"{direction}_H{hor}_{name}_{hn}"
                        res["with_helpers"][key]={"signal":name,"family":fam,"helper":hn,"direction":direction,"horizon":hor,
                          "train":metric(mm,ret,0,a-hor),"validation":metric(mm,ret,a+hor,b-hor),"oos":metric(mm,ret,b+hor,n-hor)}
                res["independent"][f"{direction}_H{hor}"]=rows
                # V2: family-level combination search. Do not require every indicator to fire
                # on the exact same candle. Each family contributes an event mask (OR across
                # its parameter variants); confirmation can be synchronous or recent-window
                # voting. Small samples may survive intermediate stages; the 30/30 threshold
                # is enforced only on reported final candidates.
                family_masks={}
                for fam in sorted({z[0] for z in sig.values()}):
                    variants=[z[1+di] for z in sig.values() if z[0]==fam]
                    if variants:
                        fm=np.zeros(n,dtype=bool)
                        for vm in variants: fm |= vm
                        if fm.any(): family_masks[fam]=fm
                fams=list(family_masks)
                windows=(1,3,5)
                beam=[]; size_results={}
                beam_width=1000
                for size in range(4,len(fams)+1):
                    pool=[]
                    if size==4:
                        parents=[{"families":(),"window":None,"threshold":None}]
                        import itertools
                        family_sets=itertools.combinations(fams,4)
                    else:
                        family_sets=None
                    if size==4:
                        for subset in family_sets:
                            modes=[]
                            for win in windows:
                                modes.append((win,size))
                            for win,threshold in modes:
                                mm=combine_family_masks([family_masks[fam] for fam in subset],win)
                                tr=metric(mm,ret,0,a-hor); va=metric(mm,ret,a+hor,b-hor)
                                if tr["n"]>=5 and tr["median_pct"] is not None:
                                    pool.append({"families":list(subset),"window":win,"threshold":threshold,
                                      "mask":mm,"train":tr,"validation":va})
                    else:
                        for parent in beam:
                            last=fams.index(parent["families"][-1])
                            for j in range(last+1,len(fams)):
                                fam=fams[j]
                                subset=parent["families"]+[fam]
                                win=parent["window"]
                                # Keep the confirmation rule fixed while adding families.
                                threshold=size
                                mm=combine_family_masks([family_masks[z] for z in subset],win)
                                tr=metric(mm,ret,0,a-hor); va=metric(mm,ret,a+hor,b-hor)
                                if tr["n"]>=5 and tr["median_pct"] is not None:
                                    pool.append({"families":subset,"window":win,"threshold":threshold,
                                      "mask":mm,"train":tr,"validation":va})
                    # Beam pruning is TRAIN-only. Validation is reserved for final
                    # qualification/ranking to reduce repeated validation-set overfitting.
                    def train_rank(q):
                        ntr=q["train"]["n"]
                        med=q["train"]["median_pct"] or 0.0
                        return med*(ntr/(ntr+30.0))**0.5
                    pool.sort(key=lambda q:(train_rank(q),q["train"]["n"]),reverse=True)
                    chosen=[]; per_window={}
                    for item in pool:
                        w=item["window"]
                        if per_window.get(w,0)>=beam_width//len(windows): continue
                        chosen.append(item); per_window[w]=per_window.get(w,0)+1
                        if len(chosen)>=beam_width: break
                    beam=chosen
                    if beam:
                        saved=[]
                        for item in beam:
                            base={"families":item["families"],"signals":[f"FAMILY:{z}" for z in item["families"]],
                              "helper":"NO_HELPER","confirmation":{"window_bars":item["window"],"minimum_families":item["threshold"]},
                              "direction":direction,"horizon":hor,"size":size,"train":item["train"],
                              "validation":item["validation"],"oos":metric(item["mask"],ret,b+hor,n-hor),
                              "oos_trade_summary":trade_summary(item["mask"],ret,raw if di==0 else -raw,b+hor,n-hor,hor)}
                            if item["train"]["n"]>=30 and item["validation"]["n"]>=30:
                                saved.append(base)
                                # Optional helper filters are evaluated after the base candidate
                                # survives the full sample threshold; helpers cannot kill its parent.
                                for hn,hm in helpers.items():
                                    mm=item["mask"] & hm
                                    trh=metric(mm,ret,0,a-hor); vah=metric(mm,ret,a+hor,b-hor)
                                    if trh["n"]>=30 and vah["n"]>=30 and vah["median_pct"] is not None:
                                        saved.append({"families":item["families"],"signals":base["signals"],
                                          "helper":hn,"confirmation":base["confirmation"],"direction":direction,
                                          "horizon":hor,"size":size,"train":trh,"validation":vah,
                                          "oos":metric(mm,ret,b+hor,n-hor),
                                          "oos_trade_summary":trade_summary(mm,ret,raw if di==0 else -raw,b+hor,n-hor,hor)})
                        saved.sort(key=lambda q:(q["validation"]["median_pct"],q["validation"]["n"]),reverse=True)
                        size_results[f"{direction}_H{hor}_K{size}"]=saved[:100]
                        res["top_combinations"].extend(saved[:100])
                    print(json.dumps({"tf":tf,"direction":direction,"horizon":hor,"combination_size":size,
                      "family_masks":len(fams),"candidate_pool":len(pool),"beam_kept":len(beam),
                      "final_qualified":len(size_results.get(f"{direction}_H{hor}_K{size}",[]))}),flush=True)
                res.setdefault("combination_sizes",{}).update(size_results)
        res["top_combinations"].sort(key=lambda z:z["validation"]["median_pct"] if z["validation"]["median_pct"] is not None else -1e9,reverse=True)
        res["top_combinations"]=res["top_combinations"][:100]
        report["timeframes"][tf]=res
        print(json.dumps({"tf":tf,"candles":n,"variants":len(sig),"families":len(set(x[0] for x in sig.values())),"helpers":len(helpers)}),flush=True)
    out=Path(f"data/research/usdm_crypto/{symbol.lower()}_nine_tf.json"); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False))
    lines=[f"# {symbol} main tools — three-year R&D (combination engine v2)","",f"Period: {START} to {END} (end exclusive)",
      "Timeframes: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d; BUY/SELL; 3- and 6-bar horizons.",
      f"Round-trip cost deduction: {FEE_SLIPPAGE_PCT:.3f}%. Chronological 60/20/20, purged splits.",
      "Combinations of 4 or more distinct families use family-level OR masks; every selected family must fire, synchronously or within the same trailing 3/5-bar window. Intermediate stages retain candidates from 5 events; final candidates require 30 Train and 30 Validation events. Helpers are applied only after a base candidate qualifies. OOS is never used for selection.",""]
    for tf,x in report["timeframes"].items():
        lines += [f"## {tf} — {x['candles']} candles",""]
        for key,rows in x["independent"].items():
            elig=[r for r in rows if r["eligible"]]
            elig.sort(key=lambda r:r["validation"]["median_pct"] if r["validation"]["median_pct"] is not None else -1e9,reverse=True)
            lines += [f"### {key}: {len(elig)} eligible of {len(rows)} variants"]
            for r in elig[:12]:
                oo=r["oos"]
                lines += [f"- {r['name']}: VAL median {r['validation']['median_pct']:.4f}% (n={r['validation']['n']}); OOS median {oo['median_pct'] if oo['median_pct'] is not None else 'n/a'} (n={oo['n']}), win {oo['win_rate_pct']}%, PF {oo['profit_factor']}"]
            if not elig: lines += ["- No variant passed the minimum sample threshold."]
            lines += [""]
        lines += ["### Best cross-family combinations (4+ signals, one or more helpers)"]
        for r in x["top_combinations"][:100]:
            oo=r["oos"]; lines += [f"- {(' + '.join(r['signals']) or 'NO_SIGNAL')} + {r['helper']} / {r['direction']} H{r['horizon']}: VAL {r['validation']['median_pct']:.4f}% n={r['validation']['n']}; OOS {oo['median_pct'] if oo['median_pct'] is not None else 'n/a'} n={oo['n']}, win {oo['win_rate_pct']}%, PF {oo['profit_factor']}"]
        lines += [""]
    lines += ["## OOS trade table (best validation-ranked candidate per direction and horizon)",
      "Sequential non-overlapping trades, 1000 USD initial equity, full equity compounded, no leverage. Gross excludes costs; net includes the fixed round-trip cost. Win/loss based on net returns. Gross profit is sum of positive gross trade percentages (not compounded).",
      "| TF | Side | Horizon | Trades | Win % | Loss % | Gross profit % | Gross compounded % | Net compounded % | Gross final USD | Net final USD |",
      "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for tf,x in report["timeframes"].items():
        for side in ("BUY","SELL"):
            for hor in HORIZONS:
                candidates=[z for z in x["combination_sizes"].get(f"{side}_H{hor}_K4",[]) ]
                candidates=[z for k,rows in x["combination_sizes"].items() if k.startswith(f"{side}_H{hor}_K") for z in rows]
                if not candidates:
                    lines.append(f"| {tf} | {side} | {hor} | no eligible candidate | | | | | | | |")
                    continue
                z=max(candidates,key=lambda q:(q["validation"]["median_pct"],q["validation"]["n"]))
                t=z["oos_trade_summary"]
                def fmt(v): return "n/a" if v is None else f"{v:.2f}"
                lines.append(f"| {tf} | {side} | {hor} | {t['trades']} | {fmt(t['win_pct'])} | {fmt(t['loss_pct'])} | {fmt(t['gross_profit_pct'])} | {fmt(t['gross_compounded_pct'])} | {fmt(t['net_compounded_pct'])} | {fmt(t['gross_final_usd'])} | {fmt(t['net_final_usd'])} |")
                lines.append(f"<!-- {tf} {side} H{hor}: {', '.join(z['families'])}; window {z['confirmation']['window_bars']}; helper {z['helper']} -->")
    lines += ["", "## Interpretation and limitations","Combination engine v2 aggregates parameter variants within each family, tests synchronous confirmation and 3/5-bar recent-family voting, and uses a bounded validation-ranked beam. Intermediate pruning uses a 5-event floor; final reports require 30 Train and 30 Validation events. This is not exhaustive and may introduce selection bias, so OOS is confirmation only. Family-level OR aggregation means this phase tests family participation, not every parameter tuple; promising family sets require a separate parameter-level refinement. This is a research screen, not an execution-grade backtest. Pattern definitions are heuristic; validate against annotated charts before operational use. Positive OOS alone is not proof of edge. Funding, liquidation, realistic spread and account-tier fees are not modeled. No production DNA, live signal logic, capital allocation or orders are changed."]
    (out.parent/f"{symbol.lower()}_nine_tf.md").write_text("\n".join(lines)+"\n")
    print("REPORT",out)
if __name__=="__main__": main()
