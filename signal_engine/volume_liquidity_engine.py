"""Relative-volume and confirmed range-breakout evidence."""
import math


class VolumeLiquidityEngine:
    def __init__(self, volume_period=20, breakout_period=20):
        self.volume_period=int(volume_period); self.breakout_period=int(breakout_period)

    def analyze(self,symbol,timeframe,data):
        rows=data.get("candles",[]) if isinstance(data,dict) else data
        base={"engine":"VOLUME_LIQUIDITY","symbol":symbol,"timeframe":timeframe,
              "direction":"NONE","score":0.0,"valid":False}
        try:
            need=max(self.volume_period,self.breakout_period)+2
            if len(rows)<need: return {**base,"reason":"Insufficient volume/liquidity history"}
            volumes=[float(x.get("volume",0) or 0) for x in rows]
            highs=[float(x["high"]) for x in rows]; lows=[float(x["low"]) for x in rows]
            close=float(rows[-1]["close"])
            if not all(math.isfinite(v) and v>=0 for v in volumes) or not all(
                math.isfinite(v) for v in highs+lows+[close]):
                return {**base,"reason":"Invalid OHLCV values"}
            avg=sum(volumes[-self.volume_period-1:-1])/self.volume_period
            if avg<=0: return {**base,"reason":"Volume history unavailable or zero"}
            relative=volumes[-1]/avg
            prior_high=max(highs[-self.breakout_period-1:-1])
            prior_low=min(lows[-self.breakout_period-1:-1])
            direction="BUY" if close>prior_high else "SELL" if close<prior_low else "NONE"
            if direction=="NONE" or relative<1.2:
                return {**base,"reason":"No range breakout with supporting relative volume",
                        "relative_volume":round(relative,3)}
            score=min(100.0,65.0+min(35.0,(relative-1.2)*25.0))
            return {**base,"direction":direction,"score":score,"valid":True,
                    "reason":f"{direction} range breakout with {relative:.2f}x relative volume",
                    "relative_volume":round(relative,3),"breakout_level":prior_high if direction=="BUY" else prior_low}
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
            return {**base,"reason":f"Volume/liquidity unavailable: {exc}"}
