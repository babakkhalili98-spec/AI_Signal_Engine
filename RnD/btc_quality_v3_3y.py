"""Research-only broad BTC indicator sweep."""
from pathlib import Path
from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd
from RnD.usdm_futures_btc_research import load_candles, make_returns, metric, FEE_SLIPPAGE_PCT
from RnD.chart_pullback_rules import chart_events
from RnD.research_quality_v3 import deduplicate, equity_stats, nonoverlap_indices

START=(pd.Timestamp.now(tz="UTC").normalize()-pd.DateOffset(years=3)).strftime("%Y-%m-%d")
END=(pd.Timestamp.now(tz="UTC").normalize()+pd.Timedelta(days=1)).strftime("%Y-%m-%d")
TFS=("1h","2h","4h")
HORIZONS=(3,6)
FIB=(.236,.382,.5,.618,.786,.888,1.,1.272,1.44,1.618)

def cu(a,b): return ((a>b)&(a.shift(1)<=b.shift(1))).fillna(False)
def cd(a,b): return ((a<b)&(a.shift(1)>=b.shift(1))).fillna(False)
def mk(x): return x.fillna(False).to_numpy(bool)

def swings(d,left,right):
    ph=d.high.shift(right); pl=d.low.shift(right)
    sh=ph.where(ph.eq(d.high.shift(right).rolling(left+right+1).max())).ffill()
    sl=pl.where(pl.eq(d.low.shift(right).rolling(left+right+1).min())).ffill()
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
    # Structure and SMC: confirmed swings, BOS/CHoCH and gap/order-block proxies.
    for a,b in ((2,2),(3,3),(5,3),(5,5),(8,5)):
        sh,sl=swings(d,a,b); bu=cu(c,sh); se=cd(c,sl)
        add("Structure",f"Structure_swing_{a}_{b}",bu,se)
        add("SMC",f"SMC_BOS_CHoCH_{a}_{b}",bu,se)
        add("SMC",f"SMC_OB_{a}_{b}",bu&(c.shift(1)<o.shift(1)),se&(c.shift(1)>o.shift(1)))
        add("SMC",f"SMC_FVG_{a}_{b}",(l>h.shift(2))&(c>o),(h<l.shift(2))&(c<o))
    # Daily floor pivots from previous completed UTC day.
    pv=pivots(d)
    for k,b,s in (("P",cu(c,pv["P"]),cd(c,pv["P"])),("R1S1",cu(c,pv["S1"]),cd(c,pv["R1"])),("R2S2",cu(c,pv["S2"]),cd(c,pv["R2"]))):
        add("Pivot",f"Pivot_{k}",b,s)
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
    # Pullbacks: 5+ completed-bar lookback, reclaim/reject EMA trend.
    for trend,depth in ((20,5),(50,5),(50,8),(100,5),(100,10)):
        e=c.ewm(span=trend,adjust=False).mean()
        add("Pullback",f"Pullback_EMA{trend}_depth{depth}",(c.shift(1)>e.shift(1))&(l.rolling(depth).min()<e)&(c>e),(c.shift(1)<e.shift(1))&(h.rolling(depth).max()>e)&(c<e))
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
    # Fibonacci retracement, extension and fan level proxies from trailing ranges.
    for n in (34,55,89,144,200):
        hi=h.shift(1).rolling(n).max(); lo=l.shift(1).rolling(n).min(); span=(hi-lo).replace(0,np.nan)
        for lv in FIB:
            line=lo+span*lv
            add("FibRetracement",f"FibRet_{n}_{lv}",cu(c,line),cd(c,line))
        for lv in (1.,1.272,1.44,1.618):
            add("FibExtension",f"FibExt_{n}_{lv}",cu(c,hi+span*(lv-1)),cd(c,lo-span*(lv-1)))
        for ratio in FIB:
            add("FibFan",f"FibFan_{n}_{ratio}",cu(c,lo+span*ratio),cd(c,hi-span*ratio))
    # Classical pattern proxies: range breakout, squeeze, double top/bottom approximation.
    for n in (20,30,50,80,100):
        rh=h.shift(1).rolling(n).max(); rl=l.shift(1).rolling(n).min()
        add("Classic",f"Classic_RangeBreak_{n}",c>rh,c<rl)
        width=(rh-rl)/c; squeeze=width<width.rolling(100,min_periods=30).quantile(.25)
        add("Classic",f"Classic_TriangleSqueeze_{n}",squeeze&(c>rh),squeeze&(c<rl))
        short=max(3,n//3); nearhi=(rh-h.shift(1).rolling(short).max()).abs()/c
        nearlo=(rl-l.shift(1).rolling(short).min()).abs()/c
        add("Classic",f"Classic_DoubleTopBottom_{n}",(nearlo<.01)&(c>rh.shift(1)),(nearhi<.01)&(c<rl.shift(1)))
    # Harmonic ratio scanner is explicitly a retracement proxy, not full XABCD detection.
    for n in (34,55,89,144):
        hi=h.shift(1).rolling(n).max(); lo=l.shift(1).rolling(n).min(); ratio=(c-lo)/(hi-lo).replace(0,np.nan)
        for target in (.382,.5,.618,.786,.886):
            for tol in (.03,.06):
                near=(ratio-target).abs()<=tol
                add("HarmonicProxy",f"HarmonicProxy_{n}_{target}_{tol}",near&(c>o),near&(c<o))
    return out

def helper_masks(d):
    c,h,l,v=d.close,d.high,d.low,d.volume
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False).mean()
    e={}
    for n in (20,50,100): e[f"Trend_EMA{n}"]=(c>c.ewm(span=n,adjust=False).mean()).fillna(False).to_numpy(bool)
    vm=v/v.rolling(20).mean()
    up=h.diff(); dn=-l.diff()
    p=up.where((up>dn)&(up>0),0).ewm(alpha=1/14,adjust=False).mean()
    m=dn.where((dn>up)&(dn>0),0).ewm(alpha=1/14,adjust=False).mean()
    dx=100*(p-m).abs()/(p+m).replace(0,np.nan); adx=dx.ewm(alpha=1/14,adjust=False).mean()
    e.update({"ADX_ge20":(adx>=20).fillna(False).to_numpy(bool),"ADX_ge25":(adx>=25).fillna(False).to_numpy(bool),
      "ADX_lt20":(adx<20).fillna(False).to_numpy(bool),"Volume_ge1.2x":(vm>=1.2).fillna(False).to_numpy(bool),
      "Volume_ge1.5x":(vm>=1.5).fillna(False).to_numpy(bool),
      "ATR_above_median":(atr>=atr.rolling(100,min_periods=50).median()).fillna(False).to_numpy(bool)})
    return e

def main():
    report={"research_only":True,"symbol":"BTCUSDT","market":"Binance USD-M perpetual","start":START,"end_exclusive":END,
      "timeframes":{},"cost_round_trip_pct":FEE_SLIPPAGE_PCT,"horizons_bars":list(HORIZONS),
      "split":"chronological 60/20/20; horizon-purged","entry":"signal at close, entry next candle open","exit":"close after 3 or 6 bars",
      "minimum_train_validation_events":30,"selection":"validation only; OOS never used for selection",
      "caveats":["Ichimoku spans are unshifted to avoid look-ahead.","HarmonicProxy is not full XABCD recognition.","FibFan is a rolling-range level proxy, not a geometrically anchored swing fan.","Classic double top/bottom, triangle and SMC OB/FVG are transparent simplified proxies.","Daily floor pivots use previous completed UTC day.","Funding, liquidation, account-specific fees and market impact are not modeled."]}
    for tf in TFS:
        d=load_candles(tf,START,END,Path("data/usdm_futures/BTCUSDT"))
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
                    rows.append(row)
                    for hn,hm in helpers.items():
                        mm=mask&hm
                        key=f"{direction}_H{hor}_{name}_{hn}"
                        res["with_helpers"][key]={"signal":name,"family":fam,"helper":hn,"direction":direction,"horizon":hor,
                          "train":metric(mm,ret,0,a-hor),"validation":metric(mm,ret,a+hor,b-hor),"oos":metric(mm,ret,b+hor,n-hor)}
                res["independent"][f"{direction}_H{hor}"]=rows
                # Validation-ranked beam search, combination sizes 2 through all eligible families.
                family_options={}
                for fam in sorted({r["family"] for r in rows}):
                    cand=[r for r in rows if r["family"]==fam and r["eligible"] and r["validation"]["median_pct"] is not None]
                    cand.sort(key=lambda r:r["validation"]["median_pct"],reverse=True)
                    if cand: family_options[fam]=cand[:2]
                fams=list(family_options)
                helper_options=[("NO_HELPER",np.ones(n,dtype=bool))]
                beam=[]; size_results={}
                for size in range(1,len(fams)+1):
                    pool=[]
                    parents=beam if size>1 else [{"families":[],"signals":[],"mask":np.ones(n,dtype=bool)}]
                    for parent in parents:
                        last_idx=fams.index(parent["families"][-1])+1 if parent["families"] else 0
                        for fam_idx in range(last_idx,len(fams)):
                            fam=fams[fam_idx]
                            for variant in family_options[fam]:
                                signal_name=variant["name"]; candidate_mask=sig[signal_name][1+di]
                                if any(np.array_equal(candidate_mask[:a-hor],sig[old][1+di][:a-hor]) for old in parent["signals"]): continue
                                base_mask=parent["mask"]&candidate_mask
                                if np.array_equal(base_mask[:a-hor],parent["mask"][:a-hor]): continue
                                new_fams=parent["families"]+[fam]; new_signals=parent["signals"]+[signal_name]
                                for helper_name,helper_mask in helper_options:
                                    mm=base_mask&helper_mask
                                    tr=metric(mm,ret,0,a-hor); va=metric(mm,ret,a+hor,b-hor)
                                    if tr["n"]>=30 and va["n"]>=30 and va["median_pct"] is not None:
                                        pool.append({"families":new_fams,"signals":new_signals,"helper":helper_name,"mask":mm,"train":tr,"validation":va})
                    unique={}
                    for item in pool:
                        key=(tuple(item["signals"]),item["helper"])
                        if key not in unique or item["validation"]["median_pct"]>unique[key]["validation"]["median_pct"]: unique[key]=item
                    pool=sorted(unique.values(),key=lambda q:q["validation"]["median_pct"],reverse=True)
                    beam=pool[:100]
                    if beam and size>=2:
                        saved=[]
                        for item in beam:
                            saved.append({"families":item["families"],"signals":item["signals"],"helper":item["helper"],"direction":direction,"horizon":hor,"size":size,"train":item["train"],"validation":item["validation"],"oos":metric(item["mask"],ret,b+hor,n-hor)})
                        # Evaluate one or more distinct helper filters on each retained signal set.
                        # Helper subsets are validation-ranked with a bounded beam per signal set.
                        helped=[]
                        for item in beam:
                            assert len(item["signals"]) == size and len(set(item["families"])) == size
                            hp=[((),item["mask"],-1)]
                            names=list(helpers)
                            for count in range(1,len(names)+1):
                                candidates=[]
                                for used,base,last in hp:
                                    for j in range(last+1,len(names)):
                                        mm=base & helpers[names[j]]
                                        tr=metric(mm,ret,0,a-hor); va=metric(mm,ret,a+hor,b-hor)
                                        if tr["n"]>=30 and va["n"]>=30 and va["median_pct"] is not None:
                                            chosen=used+(names[j],)
                                            candidates.append((chosen,mm,j,tr,va))
                                candidates.sort(key=lambda z:z[4]["median_pct"],reverse=True)
                                hp=[(z[0],z[1],z[2]) for z in candidates[:10]]
                                for chosen,mm,j,tr,va in candidates[:10]:
                                    helped.append({"families":item["families"],"signals":item["signals"],"helper":" + ".join(chosen),"helper_count":count,"direction":direction,"horizon":hor,"size":size,"train":tr,"validation":va,"oos":metric(mm,ret,b+hor,n-hor)})
                                if not hp: break
                        helped.sort(key=lambda z:z["validation"]["median_pct"],reverse=True)
                        saved=helped[:100]
                        size_results[f"{direction}_H{hor}_K{size}"]=saved
                        res["top_combinations"].extend(saved)
                    print(json.dumps({"tf":tf,"direction":direction,"horizon":hor,"combination_size":size,"qualified_candidates":len(pool),"beam_kept":len(beam)}),flush=True)
                res.setdefault("combination_sizes",{}).update(size_results)
        res["top_combinations"].sort(key=lambda z:z["validation"]["median_pct"] if z["validation"]["median_pct"] is not None else -1e9,reverse=True)
        res["top_combinations"]=res["top_combinations"][:100]
        report["timeframes"][tf]=res
        print(json.dumps({"tf":tf,"candles":n,"variants":len(sig),"families":len(set(x[0] for x in sig.values())),"helpers":len(helpers)}),flush=True)
    out=Path("data/research/usdm_btc/btc_quality_v3_3y.json"); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False))
    lines=["# BTCUSDT main tools — three-year R&D","",f"Period: {START} to {END} (end exclusive)",
      "Timeframes: 1h, 2h, 4h; BUY/SELL; 3- and 6-bar horizons.",
      f"Round-trip cost deduction: {FEE_SLIPPAGE_PCT:.3f}%. Chronological 60/20/20, purged splits.",
      "Combinations of 2 or more distinct families are reported. Two- and three-family candidates are used only as search intermediates. At least one helper filter is required. Beam search is not exhaustive; OOS is never used for selection.",""]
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
        lines += ["### Best cross-family combinations (2+ signals, one or more helpers)"]
        for r in x["top_combinations"][:100]:
            oo=r["oos"]; lines += [f"- {(' + '.join(r['signals']) or 'NO_SIGNAL')} + {r['helper']} / {r['direction']} H{r['horizon']}: VAL {r['validation']['median_pct']:.4f}% n={r['validation']['n']}; OOS {oo['median_pct'] if oo['median_pct'] is not None else 'n/a'} n={oo['n']}, win {oo['win_rate_pct']}%, PF {oo['profit_factor']}"]
        lines += [""]
    lines += ["## Interpretation and limitations","Combination search uses validation-ranked beam search, not exhaustive enumeration of every mathematical subset: at most 100 candidates per size and two leading parameter variants per family. Combinations of 2+ distinct families are reported; helper filters are evaluated. It tests sizes 2 through all eligible families. This limits combinatorial explosion and introduces selection bias, so OOS is confirmation only. This is a research screen, not an execution-grade backtest. Proxy families are not full canonical pattern recognizers. Positive OOS alone is not proof of edge. Funding, liquidation, realistic spread and account-tier fees are not modeled. No production DNA, live signal logic, capital allocation or orders are changed."]
    (out.parent/"btc_quality_v3_3y.md").write_text("\n".join(lines)+"\n")
    print("REPORT",out)
if __name__=="__main__": main()
