"""Causal research pattern detectors. Events are emitted at confirmation, never backdated.
Heuristic definitions, not proof of predictive power. No production imports.
"""
import numpy as np
import pandas as pd

def pivots(d, left, right):
    h=d.high.to_numpy(); l=d.low.to_numpy()
    out=[]
    for i in range(left,len(d)-right):
        w=slice(i-left,i+right+1)
        high=h[i]==h[w].max() and np.count_nonzero(h[w]==h[i])==1
        low=l[i]==l[w].min() and np.count_nonzero(l[w]==l[i])==1
        # Ambiguous outside bars cannot establish an ordered swing.
        if high != low:
            out.append((i,i+right,1 if high else -1,float(h[i] if high else l[i])))
    return out

def alternating(points):
    out=[]
    for p in points:
        if out and out[-1][2]==p[2]:
            # Do not rewrite an already confirmed pivot using future data.
            continue
        else: out.append(p)
    return out

def harmonic(d, left=3, right=3, tol=.05):
    n=len(d); result={k:(np.zeros(n,bool),np.zeros(n,bool)) for k in ("Gartley","Bat","Butterfly","Crab")}
    # Ratios: AB/XA, BC/AB, CD/BC, AD/XA; tolerance applied to bounds.
    specs={"Gartley":(.618,.382,.886,1.13,1.618,.786),
           "Bat":(.5,.382,.886,1.618,2.618,.886),
           "Butterfly":(.786,.382,.886,1.618,2.618,1.272),
           "Crab":(.5,.382,.886,2.24,3.618,1.618)}
    points=alternating(pivots(d,left,right))
    for j in range(4,len(points)):
        p=points[j-4:j+1]; x,a,b,c,e=[v[3] for v in p]
        xa=abs(a-x); ab=abs(b-a); bc=abs(c-b); cd=abs(e-c)
        if min(xa,ab,bc,cd)<=0: continue
        if not (min(x,a)<b<max(x,a) and min(a,b)<c<max(a,b)): continue
        # D must extend beyond B in the direction opposite XA.
        if (a-x)*(e-b)>=0: continue
        ratios=(ab/xa,bc/ab,cd/bc,abs(e-a)/xa)
        for name,(ab0,bc0,bc1,cd0,cd1,ad0) in specs.items():
            near=lambda v,t: abs(v-t)<=tol*t
            within=lambda v,lo,hi: lo*(1-tol)<=v<=hi*(1+tol)
            if near(ratios[0],ab0) and within(ratios[1],bc0,bc1) and within(ratios[2],cd0,cd1) and near(ratios[3],ad0):
                result[name][0 if p[-1][2]==-1 else 1][p[-1][1]]=True
    return result

def classic(d,left=3,right=3,tol=.01):
    n=len(d); c=d.close.to_numpy()
    out={k:(np.zeros(n,bool),np.zeros(n,bool)) for k in ("Double","HeadShoulders","Triangle")}
    pts=alternating(pivots(d,left,right))
    # Patterns are only tradable after a close crosses the neckline/boundary.
    for j in range(2,len(pts)):
        p=pts[j-2:j+1]; a,b,e=p
        if abs(a[3]-e[3])/max(abs(a[3]),1e-12)<=tol:
            side=0 if a[2]==-1 else 1; level=b[3]; start=e[1]
            for i in range(start,min(n,start+100)):
                if (side==0 and c[i]<min(a[3],e[3])) or (side==1 and c[i]>max(a[3],e[3])): break
                if (side==0 and c[i]>level) or (side==1 and c[i]<level):
                    out["Double"][side][i]=True; break
        if j>=4:
            p=pts[j-4:j+1]; a,b,h,f,e=p
            if abs(a[3]-e[3])/max(abs(a[3]),1e-12)<=tol and abs(b[3]-f[3])/max(abs(b[3]),1e-12)<=tol:
                side=0 if a[2]==-1 else 1
                if (side==1 and h[3]>max(a[3],e[3])) or (side==0 and h[3]<min(a[3],e[3])):
                    for i in range(e[1],min(n,e[1]+100)):
                        neck=b[3]+(f[3]-b[3])*(i-b[0])/max(1,f[0]-b[0])
                        if (side==1 and c[i]>h[3]) or (side==0 and c[i]<h[3]): break
                        if (side==0 and c[i]>neck) or (side==1 and c[i]<neck):
                            out["HeadShoulders"][side][i]=True; break
            # Two highs and two lows define converging trendlines.
            highs=[q for q in p if q[2]==1]; lows=[q for q in p if q[2]==-1]
            if len(highs)>=2 and len(lows)>=2:
                u,v=highs[-2:]; s,t=lows[-2:]
                if v[3]<u[3] and t[3]>s[3]:
                    for i in range(e[1],min(n,e[1]+100)):
                        top=v[3]+(v[3]-u[3])*(i-v[0])/(v[0]-u[0])
                        bot=t[3]+(t[3]-s[3])*(i-t[0])/(t[0]-s[0])
                        if top<=bot: break
                        if c[i]>top or c[i]<bot:
                            out["Triangle"][0 if c[i]>top else 1][i]=True; break
    return out

def fan(d,left=3,right=3,ratios=(.236,.382,.5,.618,.786,.888,1.,1.272,1.44,1.618)):
    n=len(d); out={r:(np.zeros(n,bool),np.zeros(n,bool)) for r in ratios}
    pts=alternating(pivots(d,left,right)); c=d.close.to_numpy()
    # Fan rays through A and the specified retracement fraction at B's time.
    for j in range(1,len(pts)):
        a,b=pts[j-1],pts[j]; start=b[1]; dt=b[0]-a[0]
        if dt<=0: continue
        for r in ratios:
            slope=(b[3]-a[3])*r/dt
            for i in range(max(start,1), min(n,pts[j+1][1] if j+1<len(pts) else n)):
                prev=a[3]+slope*(i-1-a[0]); now=a[3]+slope*(i-a[0])
                if c[i-1]<=prev and c[i]>now: out[r][0][i]=True
                if c[i-1]>=prev and c[i]<now: out[r][1][i]=True
    return out

def smc(d,left=3,right=3):
    n=len(d); c=d.close.to_numpy(); h=d.high.to_numpy(); l=d.low.to_numpy(); o=d.open.to_numpy()
    out={k:(np.zeros(n,bool),np.zeros(n,bool)) for k in ("BOS","CHoCH","FVG","OB_retest")}
    pts=pivots(d,left,right); at={}
    for p in pts: at.setdefault(p[1],[]).append(p)
    hi=lo=None; trend=0; usedhi=usedlo=-1; zones=[]
    for i in range(n):
        for p in at.get(i,[]):
            if p[2]==1: hi=p
            else: lo=p
        if i>=2:
            if l[i]>h[i-2]: out["FVG"][0][i]=True
            if h[i]<l[i-2]: out["FVG"][1][i]=True
        for side,point in ((1,hi),(-1,lo)):
            if point is None: continue
            used=usedhi if side==1 else usedlo
            if point[0]==used or side*(c[i]-point[3])<=0: continue
            kind="CHoCH" if trend==-side else "BOS"
            out[kind][0 if side==1 else 1][i]=True
            trend=side
            if side==1: usedhi=point[0]
            else: usedlo=point[0]
            # Last opposite candle before break; zone active only after break.
            for k in range(i-1,max(-1,point[0]-1),-1):
                if side*(c[k]-o[k])<0:
                    zones.append((side,l[k],h[k],i)); break
        keep=[]
        for side,low,high,born in zones:
            if side==1 and c[i]<low or side==-1 and c[i]>high: continue
            if i>born and l[i]<=high and h[i]>=low:
                out["OB_retest"][0 if side==1 else 1][i]=True
            else: keep.append((side,low,high,born))
        zones=keep
    return out
