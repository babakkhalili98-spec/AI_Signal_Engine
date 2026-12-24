"""MACD momentum and signal-line crossover engine."""
import math


class MACDEngine:
    def __init__(self, fast=12, slow=26, signal=9):
        if not (0 < fast < slow and signal > 0):
            raise ValueError("Invalid MACD periods")
        self.fast,self.slow,self.signal_period=fast,slow,signal

    @staticmethod
    def _ema(values, period):
        alpha=2.0/(period+1.0); out=[]; current=None
        for value in values:
            current=value if current is None else alpha*value+(1-alpha)*current
            out.append(current)
        return out

    def analyze(self,symbol,timeframe,data):
        rows=data.get("candles",[]) if isinstance(data,dict) else data
        base={"engine":"MACD","symbol":symbol,"timeframe":timeframe,
              "direction":"NONE","score":0.0,"valid":False}
        try:
            closes=[float(x["close"]) for x in rows]
            if len(closes)<self.slow+self.signal_period or not all(math.isfinite(x) for x in closes):
                return {**base,"reason":"Insufficient valid close history"}
            macd=[a-b for a,b in zip(self._ema(closes,self.fast),self._ema(closes,self.slow))]
            sig=self._ema(macd,self.signal_period)
            hist=macd[-1]-sig[-1]; prev=macd[-2]-sig[-2]
            if hist>0: direction="BUY"
            elif hist<0: direction="SELL"
            else: return {**base,"reason":"MACD histogram is neutral"}
            crossed=(prev<=0<hist) if direction=="BUY" else (prev>=0>hist)
            score=70.0+(20.0 if crossed else 0.0)+(10.0 if abs(hist)>abs(prev) else 0.0)
            return {**base,"direction":direction,"score":min(score,100.0),"valid":True,
                    "reason":f"MACD histogram {direction}"+(" crossover" if crossed else ""),
                    "macd":macd[-1],"signal_line":sig[-1],"histogram":hist,"crossover":crossed}
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
            return {**base,"reason":f"MACD unavailable: {exc}"}
