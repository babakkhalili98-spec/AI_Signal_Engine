"""Research-only pair screening. No orders, PnL or production changes."""
import argparse
import gzip
import json
from itertools import combinations
from pathlib import Path
import pandas as pd
from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.candle_research_runner import _event_sets, _metric, TIMEFRAMES, HORIZONS, MIN_EVENTS

def screen(reader, symbol, tf, top=4):
    frame = pd.DataFrame(reader.load_candles(symbol, tf, validate_gaps=True))
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if len(frame) < 250:
        return {"status": "INSUFFICIENT_CANDLES"}
    events = _event_sets(frame)
    n = len(frame)
    a, b = int(n*.6), int(n*.8)
    close = frame["close"]
    output = {}
    for direction in ("BUY", "SELL"):
        for horizon in HORIZONS:
            target = close.shift(-horizon)/close-1
            if direction == "SELL":
                target = -target
            ranges = {"train": (0, max(0,a-horizon)),
                      "validation": (a,max(a,b-horizon)),
                      "oos": (b,max(b,n-horizon))}
            def metrics(mask):
                return {name: _metric(target.iloc[l:r][mask.iloc[l:r]])
                        for name,(l,r) in ranges.items()}
            masks = {name: dirs[direction].fillna(False).astype(bool)
                     for name,dirs in events.items()}
            singles = {name: metrics(mask) for name,mask in masks.items()}
            # Rank exclusively on train and validation; OOS is not used.
            def rank(name):
                m = singles[name]
                if min(m["train"]["samples"],m["validation"]["samples"]) < MIN_EVENTS:
                    return (-1, -float("inf"))
                v=m["validation"]
                return (int(v["median_forward_return"] > 0),
                        v["median_forward_return"])
            ranked = sorted(masks, key=rank, reverse=True)
            selected = []
            families = set()
            for name in ranked:
                family = name.split("_")[0]
                if rank(name)[0] < 0 or family in families:
                    continue
                selected.append(name)
                families.add(family)
                if len(selected) >= top:
                    break
            pairs = []
            for x,y in combinations(selected,2):
                pairs.append({"tools":[x,y],"rule":"AND","metrics":metrics(masks[x]&masks[y])})
            output[direction+"_"+str(horizon)] = {
                "singles":singles, "selected":selected, "pairs":pairs}
    return {"status":"DONE","results":output}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data/historical/binance_vision_100_all")
    p.add_argument("--output",default="data/research/pair_screen")
    p.add_argument("--symbols",nargs="*")
    args=p.parse_args()
    symbols=args.symbols or json.loads(Path("RnD/binance_vision_universe_100.json").read_text())["symbols"]
    reader=CanonicalCandleReader(args.root,market="CRYPTO",asset_class="CRYPTO",provider="BINANCE_SPOT")
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    status=[]
    for symbol in symbols:
        for tf in TIMEFRAMES:
            try:
                result=screen(reader,symbol,tf)
            except Exception as exc:
                result={"status":"ERROR","error":str(exc)}
            path=out/(symbol+"_"+tf+".json.gz")
            with gzip.open(path,"wt",encoding="utf-8") as f:
                json.dump(result,f,allow_nan=False)
            status.append({"symbol":symbol,"timeframe":tf,"status":result["status"]})
    (out/"status.json").write_text(json.dumps(status,indent=2))
if __name__=="__main__":
    main()
