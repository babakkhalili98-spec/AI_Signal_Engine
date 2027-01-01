"""Daily USD-M futures diagnostic; not an exhaustive backtest."""
from pathlib import Path
import pandas as pd
from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.exhaustive_combo_runner import _family_variant_masks
from RnD.research_events import _event_sets

r=CanonicalCandleReader("data/historical/binance_usdm_futures",provider="BINANCE_USDM_FUTURES")
df=pd.DataFrame(r.load_candles("BTCUSDT","4h",start=1767225600,end=1798761600,validate_gaps=True))
if len(df)!=2190:
    raise RuntimeError(f"Expected 2190 futures 4h candles, got {len(df)}")
df["day"]=(df.timestamp//86400)*86400
if not df.groupby("day").size().eq(6).all():
    raise RuntimeError("Incomplete daily groups")
d=df.sort_values("timestamp").groupby("day",as_index=False).agg(open=("open","first"),high=("high","max"),low=("low","min"),close=("close","last"),volume=("volume","sum")).rename(columns={"day":"timestamp"})
if len(d)!=365:
    raise RuntimeError("Expected 365 daily candles")
print("BTCUSDT USD-M FUTURES 2026: 365 daily candles from 4h",flush=True)
events=_event_sets(d)
for direction in ("BUY","SELL"):
    masks=_family_variant_masks(d,direction,events)
    print(direction,"families",len(masks),"variants",sum(len(v) for v in masks.values()),flush=True)
    for family,variants in sorted(masks.items()):
        print(family,len(variants),flush=True)
print("DIAGNOSTIC ONLY: no exhaustive combinations or trade replay",flush=True)
