"""Research-only audit. No production imports or market downloads."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from RnD.btc_distinct4_helpers_3y import signals, helper_masks
from RnD.usdm_futures_btc_research import make_returns, metric
from RnD.chart_pullback_rules import eligible_pullback

def main():
    n=1600
    rng=np.random.default_rng(42)
    c=100*np.exp(np.cumsum(rng.normal(0,0.008,n)))
    o=np.r_[c[0],c[:-1]]
    d=pd.DataFrame(dict(open=o,close=c,high=np.maximum(o,c)*1.003,low=np.minimum(o,c)*.997,volume=rng.uniform(10,100,n),open_time=1700000000000+np.arange(n)*3600000))
    assert not eligible_pullback("1h",10,14) and eligible_pullback("1h",10,15)
    assert not eligible_pullback("4h",10,14) and eligible_pullback("4h",10,15)
    r=make_returns(d,3)
    assert np.isclose(r[10],(c[13]/o[11]-1)*100) and np.isnan(r[-3:]).all()
    assert metric(np.zeros(n,dtype=bool),r,0,n)["n"]==0
    assert metric(np.ones(n,dtype=bool),r,0,n)["n"]==n-3
    s=signals(d,"1h")
    for name,(family,buy,sell) in s.items():
        assert buy.shape==(n,) and sell.shape==(n,) and buy.dtype==bool and sell.dtype==bool, name
    duplicates=[]
    names=list(s)
    for i,x in enumerate(names):
        for y in names[i+1:]:
            if s[x][0]==s[y][0]: continue
            for side in (1,2):
                a=s[x][side]; b=s[y][side]
                if a.any() and np.array_equal(a,b):
                    duplicates.append(dict(a=x,b=y,side="BUY" if side==1 else "SELL"))
    helpers=helper_masks(d)
    assert all(v.shape==(n,) and v.dtype==bool for v in helpers.values())
    report=dict(scope="synthetic deterministic data only; not proof on market data",variants=len(s),families=sorted(set(v[0] for v in s.values())),cross_family_identical_masks=duplicates,checks="passed",warning="Duplicate masks must be excluded from independent confirmations; audit real data separately.")
    p=Path("data/research/audit"); p.mkdir(parents=True,exist_ok=True)
    (p/"synthetic_audit.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__=="__main__": main()
