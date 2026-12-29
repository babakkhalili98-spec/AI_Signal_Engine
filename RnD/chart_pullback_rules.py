"""Research-only chart pullback rule; not approved for operational DNA."""
# Research default: five fully completed candles on every supported timeframe.
# This extends the 1h/2h/4h rule to the other timeframes for this experiment only.
MIN_PULLBACK_BARS = {tf: 5 for tf in ("15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")}
# Require at least five fully completed candles strictly between breakout and retest.
# No upper limit specified by user. A close through the level invalidates it.
def eligible_pullback(timeframe, breakout_index, retest_index):
    minimum = MIN_PULLBACK_BARS.get(timeframe)
    return minimum is not None and retest_index - breakout_index > minimum

def chart_events(d, timeframe, lookback):
    """Retests after at least five bars; early touches do not qualify."""
    import numpy as np
    if timeframe not in MIN_PULLBACK_BARS:
        raise ValueError("Unsupported research timeframe")
    high=d.high.shift(1).rolling(lookback).max().to_numpy()
    low=d.low.shift(1).rolling(lookback).min().to_numpy()
    c=d.close.to_numpy(); h=d.high.to_numpy(); l=d.low.to_numpy()
    out={k:np.zeros(len(d),dtype=bool) for k in ("BUY_break","SELL_break","BUY_retest","SELL_retest")}
    for side in (1,-1):
        label="BUY" if side==1 else "SELL"
        level=None; born=-1
        for i in range(lookback,len(d)):
            if level is not None:
                if (side==1 and c[i]<level) or (side==-1 and c[i]>level):
                    level=None
                elif eligible_pullback(timeframe,born,i) and ((side==1 and l[i]<=level and c[i]>level) or (side==-1 and h[i]>=level and c[i]<level)):
                    out[label+"_retest"][i]=True
                    level=None
            boundary=high[i] if side==1 else low[i]
            # Preserve the original breakout while its level remains active.
            if level is None and ((side==1 and c[i]>boundary) or (side==-1 and c[i]<boundary)):
                out[label+"_break"][i]=True
                level=boundary; born=i
    return out
