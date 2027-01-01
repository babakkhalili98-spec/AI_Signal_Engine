"""Run exhaustive crypto family research for one symbol and calendar-year segment.

Each year has isolated candle data, outputs, and scope checkpoints. No orders are placed.
"""
from __future__ import annotations
import argparse
import gzip
import json
from pathlib import Path
import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader, CandleDataError, normalize_timestamp
from RnD.download_btc_history import save_resampled_datasets
from RnD.exhaustive_combo_runner import run_scope

TIMEFRAMES = ("15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
DIRECTIONS = ("BUY", "SELL")


def _valid_checkpoint(path):
    if not path.exists():
        return False
    try:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            data = json.load(stream)
        return data.get("status") == "DONE" and data.get("exit_policy") == "STRUCTURAL_TP_SL_VARIANT_V3"
    except (OSError, EOFError, json.JSONDecodeError):
        return False


def run_year(root, output, start, end, year, symbol="BTCUSDT",
             timeframes=TIMEFRAMES, directions=DIRECTIONS, resume=True):
    symbol = symbol.upper()
    reader = CanonicalCandleReader(root, market="CRYPTO", asset_class="CRYPTO",
                                   provider="BINANCE_USDM_FUTURES")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / f"{symbol}_{year}_manifest.json"
    manifest = {"symbol": symbol, "year": year, "start": start,
                "end_exclusive": end, "timestamp_unit": "unix_seconds", "scopes": {}}
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            if old.get("start") == start and old.get("end_exclusive") == end:
                manifest = old
        except (OSError, json.JSONDecodeError):
            pass

    rebuilt = False
    for timeframe in timeframes:
        try:
            rows = reader.load_candles(symbol, timeframe, start=start,
                                       end=end, validate_gaps=True)
        except CandleDataError as exc:
            # Older pandas versions may have written truncated epoch seconds
            # in derived datasets. Rebuild only from the validated 15m source.
            if timeframe == "15m" or rebuilt or "unsupported timestamp:" not in str(exc):
                raise
            base = reader.load_candles(symbol, "15m", start=start,
                                       end=end, validate_gaps=True)
            start_s, end_s = normalize_timestamp(start), normalize_timestamp(end)
            if (not base or base[0]["timestamp"] != start_s
                    or base[-1]["timestamp"] != end_s - 900
                    or len(base) != (end_s - start_s) // 900):
                raise RuntimeError("Cannot rebuild: incomplete 15m source") from exc
            save_resampled_datasets(pd.DataFrame(base), Path(root) / "datasets", start_s, end_s, symbol)
            rebuilt = True
            print(f"REBUILT derived datasets from validated 15m source: {exc}", flush=True)
            rows = reader.load_candles(symbol, timeframe, start=start,
                                       end=end, validate_gaps=True)
        frame = pd.DataFrame(rows)
        minimum_candles = 200 if timeframe == "1d" else 500
        if len(frame) < minimum_candles:
            raise RuntimeError(
                f"Insufficient {symbol} {timeframe} candles for {year}: "
                f"{len(frame)} < {minimum_candles}"
            )
        for direction in directions:
            key = f"{timeframe}_{direction}"
            path = output / f"{symbol}_{year}_{timeframe}_{direction}.json.gz"
            if resume and _valid_checkpoint(path):
                manifest["scopes"][key] = {"status": "DONE", "output": path.name,
                                           "resumed": True}
                continue
            result = run_scope(frame, symbol, timeframe, direction, top_k=100, max_age=3,
                               checkpoint_path=path.with_suffix(".horizons.json.gz"))
            if result.get("status") != "DONE":
                raise RuntimeError(f"{year} {key} did not complete: {result}")
            temp = path.with_suffix(path.suffix + ".partial")
            with gzip.open(temp, "wt", encoding="utf-8") as stream:
                json.dump(result, stream, allow_nan=False)
            temp.replace(path)
            manifest["scopes"][key] = {
                "status": "DONE", "output": path.name,
                "candles": result["candles"],
                "combinations_per_horizon": result["family_level_combinations_available"]}
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(f"CHECKPOINT_COMPLETE year={year} scope={key} candles={result['candles']}", flush=True)

    expected = [f"{tf}_{direction}" for tf in timeframes for direction in directions]
    manifest["status"] = "DONE" if all(
        manifest["scopes"].get(key, {}).get("status") == "DONE" for key in expected
    ) else "PARTIAL"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"year": year, "status": manifest["status"],
                      "completed_scopes": sum(manifest["scopes"].get(k, {}).get("status") == "DONE"
                                               for k in expected),
                      "manifest": str(manifest_path)}, indent=2), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--year", type=int, required=True, choices=(2024, 2025, 2026))
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--timeframes", nargs="+", choices=TIMEFRAMES, default=list(TIMEFRAMES))
    parser.add_argument("--directions", nargs="+", choices=DIRECTIONS, default=list(DIRECTIONS))
    parser.add_argument("--no-resume", action="store_true")
    args = parser.parse_args()
    run_year(args.root, args.output, args.start, args.end, args.year, args.symbol,
             args.timeframes, args.directions, not args.no_resume)


if __name__ == "__main__":
    main()
