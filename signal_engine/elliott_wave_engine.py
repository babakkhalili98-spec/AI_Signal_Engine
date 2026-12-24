"""Conservative Elliott-style five-swing impulse candidate detector.

This is a heuristic candidate counter, not a definitive Elliott wave count.
It requires alternating confirmed pivots and basic non-overlap/extension checks.
"""
import math


class ElliottWaveEngine:
    def __init__(self, radius=2, lookback=180):
        self.radius=max(1,int(radius)); self.lookback=max(50,int(lookback))

    def analyze(self,symbol,timeframe,data):
        rows=data.get("candles",[]) if isinstance(data,dict) else data
        rows=rows[-self.lookback:]
        base={"engine":"ELLIOTT_WAVE","symbol":symbol,"timeframe":timeframe,
              "direction":"NONE","score":0.0,"valid":False}
        try:
            highs=[float(x["high"]) for x in rows]; lows=[float(x["low"]) for x in rows]
            close=float(rows[-1]["close"]); r=self.radius
            if len(rows)<50 or not all(math.isfinite(v) for v in highs+lows+[close]):
                return {**base,"reason":"Insufficient or invalid swing data"}
            pivots=[]
            for i in range(r,len(rows)-r):
                if highs[i]>=max(highs[i-r:i+r+1]): pivots.append((i,"H",highs[i]))
                if lows[i]<=min(lows[i-r:i+r+1]): pivots.append((i,"L",lows[i]))
            pivots.sort()
            alternating=[]
            for p in pivots:
                if alternating and alternating[-1][1]==p[1]:
                    if (p[2]>alternating[-1][2] and p[1]=="H") or (p[2]<alternating[-1][2] and p[1]=="L"):
                        alternating[-1]=p
                else: alternating.append(p)
            if len(alternating)<6: return {**base,"reason":"Not enough alternating confirmed pivots"}
            pts=alternating[-6:]
            vals=[p[2] for p in pts]
            # Five impulse legs require rising highs/lows (bullish) or falling highs/lows (bearish).
            bull=pts[0][1]=="L" and pts[1][1]=="H" and pts[2][1]=="L" and pts[3][1]=="H" and pts[4][1]=="L" and pts[5][1]=="H"
            bear=pts[0][1]=="H" and pts[1][1]=="L" and pts[2][1]=="H" and pts[3][1]=="L" and pts[4][1]=="H" and pts[5][1]=="L"
            if bull:
                w1=vals[1]-vals[0]; w2=vals[1]-vals[2]; w3=vals[3]-vals[2]; w4=vals[3]-vals[4]; w5=vals[5]-vals[4]
                valid=w1>0 and w3>0 and w5>0 and vals[2]>vals[0] and vals[4]>vals[1] and w3>=min(w1,w5)
                direction="BUY"
            elif bear:
                w1=vals[0]-vals[1]; w2=vals[2]-vals[1]; w3=vals[2]-vals[3]; w4=vals[4]-vals[3]; w5=vals[4]-vals[5]
                valid=w1>0 and w3>0 and w5>0 and vals[2]<vals[0] and vals[4]<vals[1] and w3>=min(w1,w5)
                direction="SELL"
            else: valid=False; direction="NONE"
            if not valid or direction=="NONE": return {**base,"reason":"No conservative five-wave impulse candidate"}
            return {**base,"direction":direction,"score":72.0,"valid":True,
                    "reason":f"Five-wave impulse candidate ({direction}); heuristic count",
                    "wave_pivots":[{"index":p[0],"type":p[1],"price":p[2]} for p in pts],
                    "warning":"Elliott count is heuristic and requires backtest validation"}
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
            return {**base,"reason":f"Elliott analysis unavailable: {exc}"}
