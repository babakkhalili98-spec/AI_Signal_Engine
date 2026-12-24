"""ADX trend-strength and directional-movement engine."""
import math


class ADXEngine:
    def __init__(self, period=14, trend_threshold=20.0):
        self.period=int(period); self.trend_threshold=float(trend_threshold)

    def analyze(self,symbol,timeframe,data):
        rows=data.get("candles",[]) if isinstance(data,dict) else data
        base={"engine":"ADX","symbol":symbol,"timeframe":timeframe,
              "direction":"NONE","score":0.0,"valid":False}
        try:
            if len(rows)<self.period*2+1: return {**base,"reason":"Insufficient ADX history"}
            high=[float(x["high"]) for x in rows]; low=[float(x["low"]) for x in rows]
            close=[float(x["close"]) for x in rows]
            if not all(math.isfinite(v) for v in high+low+close): return {**base,"reason":"Invalid OHLC values"}
            plus=[]; minus=[]; tr=[]
            for i in range(1,len(rows)):
                up=high[i]-high[i-1]; down=low[i-1]-low[i]
                plus.append(up if up>down and up>0 else 0.0)
                minus.append(down if down>up and down>0 else 0.0)
                tr.append(max(high[i]-low[i],abs(high[i]-close[i-1]),abs(low[i]-close[i-1])))
            p=sum(plus[-self.period:]); m=sum(minus[-self.period:]); t=sum(tr[-self.period:])
            if t<=0: return {**base,"reason":"Zero true range"}
            pdi=100*p/t; mdi=100*m/t
            dx=100*abs(pdi-mdi)/max(pdi+mdi,1e-12)
            # Rolling DX mean is a stable short-window ADX approximation.
            dxs=[]
            for end in range(self.period,len(tr)+1):
                tt=sum(tr[end-self.period:end])
                pp=sum(plus[end-self.period:end]); mm=sum(minus[end-self.period:end])
                if tt>0: dxs.append(100*abs(pp-mm)/max(pp+mm,1e-12))
            adx=sum(dxs[-self.period:])/len(dxs[-self.period:]) if dxs else dx
            if adx<self.trend_threshold: return {**base,"reason":f"Weak trend (ADX {adx:.1f})",
                                                   "adx":adx,"plus_di":pdi,"minus_di":mdi}
            direction="BUY" if pdi>mdi else "SELL" if mdi>pdi else "NONE"
            if direction=="NONE": return {**base,"reason":"DI lines are tied","adx":adx}
            score=min(100.0,60.0+max(0.0,adx-self.trend_threshold)*1.5)
            return {**base,"direction":direction,"score":score,"valid":True,
                    "reason":f"ADX {adx:.1f}, directional movement {direction}",
                    "adx":adx,"plus_di":pdi,"minus_di":mdi}
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
            return {**base,"reason":f"ADX unavailable: {exc}"}
