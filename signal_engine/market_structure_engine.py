"""Conservative swing-structure, BOS and CHoCH analysis."""
import math


class MarketStructureEngine:
    def __init__(self, swing_radius=2, lookback=120):
        self.swing_radius = max(1, int(swing_radius))
        self.lookback = max(30, int(lookback))

    @staticmethod
    def _rows(data):
        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            return data.to_dict("records")
        if isinstance(data, dict):
            data = data.get("candles", [])
        return list(data) if isinstance(data, (list, tuple)) else []

    def analyze(self, symbol, timeframe, data):
        rows = self._rows(data)[-self.lookback:]
        base = {"engine":"MARKET_STRUCTURE","symbol":symbol,"timeframe":timeframe,
                "direction":"NONE","score":0.0,"valid":False}
        try:
            highs=[float(x["high"]) for x in rows]
            lows=[float(x["low"]) for x in rows]
            close=float(rows[-1]["close"])
            if len(rows) < max(30, self.swing_radius*2+10) or not all(
                math.isfinite(v) for v in highs+lows+[close]
            ):
                return {**base,"reason":"Insufficient or invalid OHLC data"}
            r=self.swing_radius
            sh=[i for i in range(r,len(rows)-r) if highs[i]>=max(highs[i-r:i+r+1])]
            sl=[i for i in range(r,len(rows)-r) if lows[i]<=min(lows[i-r:i+r+1])]
            if len(sh)<2 or len(sl)<2:
                return {**base,"reason":"Not enough confirmed swing highs/lows"}
            h1,h2=highs[sh[-2]],highs[sh[-1]]
            l1,l2=lows[sl[-2]],lows[sl[-1]]
            bullish=h2>h1 and l2>l1
            bearish=h2<h1 and l2<l1
            bos_up=close>h2
            bos_down=close<l2
            choch_up=(l2<l1 and close>h2)
            choch_down=(h2>h1 and close<l2)
            if bos_up or (bullish and close>h1):
                direction="BUY"
            elif bos_down or (bearish and close<l1):
                direction="SELL"
            else:
                return {**base,"reason":"No confirmed directional swing structure",
                        "swings":{"HH":h2>h1,"HL":l2>l1,"LH":h2<h1,"LL":l2<l1}}
            score=70.0
            if (bullish and direction=="BUY") or (bearish and direction=="SELL"): score+=15
            if bos_up or bos_down: score+=15
            return {**base,"direction":direction,"score":min(100.0,score),"valid":True,
                    "reason":("BOS " if bos_up or bos_down else "Trend structure ")+direction,
                    "swings":{"previous_high":h1,"latest_high":h2,"previous_low":l1,"latest_low":l2,
                              "HH":h2>h1,"HL":l2>l1,"LH":h2<h1,"LL":l2<l1},
                    "bos":"UP" if bos_up else "DOWN" if bos_down else "NONE",
                    "choch":"UP" if choch_up else "DOWN" if choch_down else "NONE"}
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
            return {**base,"reason":f"Market structure unavailable: {exc}"}
