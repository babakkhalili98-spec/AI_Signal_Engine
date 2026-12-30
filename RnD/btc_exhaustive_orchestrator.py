"""Run all BTCUSDT timeframe/direction scopes, preserving completed scope outputs.

A completed scope is an atomic checkpoint. Re-running with --resume skips only
scopes whose output files exist and parse successfully. No orders are placed.
"""
from __future__ import annotations
import argparse
import gzip
import json
from pathlib import Path
import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.exhaustive_combo_runner import run_scope

TIMEFRAMES = ("15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
DIRECTIONS = ("BUY", "SELL")


def _valid_checkpoint(path):
    if not path.exists():
        return False
    try:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            data = json.load(stream)
        return data.get("status") == "DONE"
    except (OSError, EOFError, json.JSONDecodeError):
        return False


def run_all(root, output, timeframes=TIMEFRAMES, directions=DIRECTIONS, resume=True):
    reader = CanonicalCandleReader(root, market="CRYPTO", asset_class="CRYPTO",
                                   provider="BINANCE_USDM_FUTURES")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "BTCUSDT_manifest.json"
    manifest = {"symbol": "BTCUSDT", "start": "2024-01-01",
                "end_exclusive": "2026-12-30", "scopes": {}}
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            if old.get("start") == manifest["start"] and old.get("end_exclusive") == manifest["end_exclusive"]:
                manifest = old
        except (OSError, json.JSONDecodeError):
            pass

    for timeframe in timeframes:
        frame = pd.DataFrame(reader.load_candles("BTCUSDT", timeframe, start="2024-01-01",
                                                 end="2026-12-30", validate_gaps=True))
        if len(frame) < 500:
            raise RuntimeError(f"Insufficient BTCUSDT {timeframe} candles: {len(frame)}")
        for direction in directions:
            key = f"{timeframe}_{direction}"
            path = output / f"BTCUSDT_{timeframe}_{direction}.json.gz"
            if resume and _valid_checkpoint(path):
                manifest["scopes"][key] = {"status": "DONE", "output": path.name,
                                           "resumed": True}
                continue
            result = run_scope(frame, "BTCUSDT", timeframe, direction, top_k=100, max_age=3)
            if result.get("status") != "DONE":
                raise RuntimeError(f"{key} did not complete: {result}")
            temp = path.with_suffix(path.suffix + ".partial")
            with gzip.open(temp, "wt", encoding="utf-8") as stream:
                json.dump(result, stream, allow_nan=False)
            temp.replace(path)
            manifest["scopes"][key] = {"status": "DONE", "output": path.name,
                                       "candles": result["candles"],
                                       "combinations_per_horizon": result["family_level_combinations_available"]}
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(f"CHECKPOINT_COMPLETE {key} {result['candles']} candles", flush=True)
    manifest["status"] = "DONE" if all(
        manifest["scopes"].get(f"{tf}_{direction}", {}).get("status") == "DONE"
        for tf in timeframes for direction in directions
    ) else "PARTIAL"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "completed_scopes": len(manifest["scopes"]),
                      "manifest": str(manifest_path)}, indent=2), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="data/historical/binance_vision_100_all")
    parser.add_argument("--output", default="data/research/unified/exhaustive/BTCUSDT")
    parser.add_argument("--timeframes", nargs="+", choices=TIMEFRAMES, default=list(TIMEFRAMES))
    parser.add_argument("--directions", nargs="+", choices=DIRECTIONS, default=list(DIRECTIONS))
    parser.add_argument("--no-resume", action="store_true")
    args = parser.parse_args()
    run_all(args.root, args.output, args.timeframes, args.directions, not args.no_resume)


if __name__ == "__main__":
    main()
