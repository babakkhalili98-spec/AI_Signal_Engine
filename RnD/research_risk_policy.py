"""Research-only structural exits and sizing. No exchange orders or live execution."""
from __future__ import annotations
from math import isfinite

INITIAL_EQUITY = 100_000.0
PRIMARY_STOP_DISTANCE = 0.02
MAX_STOP_DISTANCE = PRIMARY_STOP_DISTANCE
MAX_STRUCTURAL_STOP_DISTANCE = 0.025
MIN_REWARD_RISK = 1.0
MARGIN_FRACTIONS = (0.02, 0.03, 0.04, 0.05, 0.06, 0.07)
LEVERAGES = tuple(range(4, 11))

def structural_exit(direction, entry, support, resistance, buffer=0.0):
    """Use confirmed structural levels available at entry; reject weak geometry."""
    if direction not in ("BUY", "SELL") or not all(isfinite(float(x)) for x in (entry, support, resistance, buffer)): return None
    if entry <= 0 or buffer < 0 or not 0 < support < entry < resistance: return None
    if direction == "BUY": stop, target = support - buffer, resistance
    else: stop, target = resistance + buffer, support
    risk = entry - stop if direction == "BUY" else stop - entry
    reward = target - entry if direction == "BUY" else entry - target
    if stop <= 0 or risk <= 0 or risk / entry > MAX_STRUCTURAL_STOP_DISTANCE or reward / risk < MIN_REWARD_RISK: return None
    return {"sl": float(stop), "tp": float(target), "rr": float(reward/risk), "sl_distance_pct": float(risk/entry*100), "model": "STRUCTURAL_LEVELS"}

def derive_structural_exit(candles, entry, direction, *, lookback=120, pivot_left=2, pivot_right=2, atr_period=14, buffer_atr=0.10, method="SWING"):
    """Derive nearest confirmed swing levels from closed candles strictly before entry."""
    import pandas as pd
    if direction not in ("BUY", "SELL") or entry <= 0 or lookback < 10 or min(pivot_left,pivot_right) < 1 or atr_period < 2 or buffer_atr < 0: return None
    frame = pd.DataFrame(candles).tail(lookback).reset_index(drop=True)
    if len(frame) < max(atr_period+2, pivot_left+pivot_right+3) or any(c not in frame for c in ("high","low","close")): return None
    high, low, close = (pd.to_numeric(frame[c], errors="coerce") for c in ("high","low","close"))
    if not (high.map(isfinite).all() and low.map(isfinite).all() and close.map(isfinite).all()) or (high<=0).any() or (low<=0).any() or (low>high).any(): return None
    tr = pd.concat([high-low,(high-close.shift()).abs(),(low-close.shift()).abs()],axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/atr_period,adjust=False,min_periods=atr_period).mean().iloc[-1]
    if pd.isna(atr) or atr<=0: return None
    supports, resistances = [], []
    for i in range(pivot_left, len(frame)-pivot_right):
        wl, wh = low.iloc[i-pivot_left:i+pivot_right+1], high.iloc[i-pivot_left:i+pivot_right+1]
        if low.iloc[i] == wl.min() and int((wl==low.iloc[i]).sum())==1 and low.iloc[i]<entry: supports.append(float(low.iloc[i]))
        if high.iloc[i] == wh.max() and int((wh==high.iloc[i]).sum())==1 and high.iloc[i]>entry: resistances.append(float(high.iloc[i]))
    if method not in ("SWING", "PIVOT", "RANGE", "FIB", "CONFLUENCE"):
        raise ValueError("unknown structural method")
    # All levels use only candles closed before entry. Pivot points use the
    # last completed candle; RANGE uses the historical window, not future bars.
    if method == "PIVOT":
        h, l, c = float(high.iloc[-1]), float(low.iloc[-1]), float(close.iloc[-1])
        pivot = (h+l+c)/3
        levels = [pivot, 2*pivot-h, 2*pivot-l, pivot-(h-l), pivot+(h-l)]
        supports = [v for v in levels if 0 < v < entry]
        resistances = [v for v in levels if v > entry]
    elif method == "RANGE":
        supports = [float(low.min())] if low.min() < entry else []
        resistances = [float(high.max())] if high.max() > entry else []
    elif method == "FIB":
        lo, hi = float(low.min()), float(high.max())
        levels = [lo+(hi-lo)*x for x in (0, .236, .382, .5, .618, .786, .888, 1, 1.272, 1.44, 1.618)]
        supports = [v for v in levels if 0 < v < entry]
        resistances = [v for v in levels if v > entry]
    elif method == "CONFLUENCE":
        lo, hi = float(low.min()), float(high.max())
        fib = [lo+(hi-lo)*x for x in (0, .236, .382, .5, .618, .786, .888, 1)]
        tol = float(atr)*0.25
        supports = [v for v in supports if any(abs(v-f)<=tol for f in fib)]
        resistances = [v for v in resistances if any(abs(v-f)<=tol for f in fib)]
    support=max(supports) if supports else None
    resistance=min(resistances) if resistances else None
    if support is None or resistance is None: return None
    result = structural_exit(direction,float(entry),support,resistance,buffer=float(atr)*buffer_atr)
    if result is not None: result["model"] = method
    return result

def size_position(equity, entry, stop, margin_fraction, leverage, *, structural_validated=False):
    """Research sizing grid only; not a live order instruction."""
    if not all(isfinite(float(x)) for x in (equity,entry,stop)) or equity<=0 or entry<=0 or stop<=0 or stop==entry: raise ValueError("invalid equity or prices")
    if margin_fraction not in MARGIN_FRACTIONS or leverage not in LEVERAGES: raise ValueError("outside research grid")
    stop_cap = MAX_STRUCTURAL_STOP_DISTANCE if structural_validated else MAX_STOP_DISTANCE
    if abs(entry-stop)/entry > stop_cap+1e-12: raise ValueError("stop exceeds applicable price-distance cap")
    margin=equity*margin_fraction; notional=margin*leverage; qty=notional/entry
    return {"quantity":qty,"notional":notional,"margin":margin,"planned_risk":qty*abs(entry-stop)}
