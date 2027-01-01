"""Run the exhaustive BTCUSDT USD-M Futures research engine on 2026 daily bars.

Source data: validated Binance USD-M Futures 4h candles, aggregated to UTC 1d.
Research only: no exchange orders, paper trading, or operational DNA changes.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader, TIMEFRAME_SECONDS
from RnD.exhaustive_combo_runner import run_scope


YEAR_START = pd.Timestamp("2026-01-01T00:00:00Z")
YEAR_END = pd.Timestamp("2027-01-01T00:00:00Z")
EXPECTED_4H = 365 * 6
EXPECTED_1D = 365


def load_daily(root: str, symbol: str) -> pd.DataFrame:
    reader = CanonicalCandleReader(
        root, market="CRYPTO", asset_class="CRYPTO",
        provider="BINANCE_USDM_FUTURES",
    )
    raw = pd.DataFrame(reader.load_candles(
        symbol, "4h", validate_gaps=False,
    ))
    if raw.empty:
        raise RuntimeError("NO_BINANCE_USDM_FUTURES_CANDLES")

    timestamps = pd.to_datetime(raw["timestamp"], unit="s", utc=True)
    raw = raw.loc[(timestamps >= YEAR_START) & (timestamps < YEAR_END)].copy()
    raw = raw.sort_values("timestamp", kind="stable").reset_index(drop=True)

    if len(raw) != EXPECTED_4H:
        raise RuntimeError(
            f"INCOMPLETE_2026_4H_COVERAGE: expected={EXPECTED_4H}, actual={len(raw)}"
        )
    if not raw["timestamp"].diff().dropna().eq(TIMEFRAME_SECONDS["4h"]).all():
        raise RuntimeError("GAPPED_OR_MISALIGNED_2026_4H_COVERAGE")

    raw["day"] = (raw["timestamp"] // TIMEFRAME_SECONDS["1d"]) * TIMEFRAME_SECONDS["1d"]
    daily = raw.groupby("day", sort=True).agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
    ).reset_index().rename(columns={"day": "timestamp"})

    per_day = raw.groupby("day", sort=True).size()
    if len(daily) != EXPECTED_1D or not per_day.eq(6).all():
        raise RuntimeError(
            f"INCOMPLETE_2026_DAILY_AGGREGATION: days={len(daily)}, "
            f"per_day_counts={sorted(per_day.unique().tolist())}"
        )
    return daily


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="data/historical/binance_usdm_futures")
    parser.add_argument("--symbol", default="BTCUSDT", choices=("BTCUSDT",))
    parser.add_argument("--direction", choices=("BUY", "SELL", "BOTH"), default="BOTH")
    parser.add_argument("--top-k", type=int, default=100)
    parser.add_argument("--output", default="data/research/unified/exhaustive")
    args = parser.parse_args()

    if args.top_k < 1:
        raise ValueError("--top-k must be >= 1")

    frame = load_daily(args.root, args.symbol)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    directions = ("BUY", "SELL") if args.direction == "BOTH" else (args.direction,)
    summary = []

    print(
        f"{args.symbol} BINANCE USD-M FUTURES 1D 2026: "
        f"{len(frame)} validated daily candles aggregated from {EXPECTED_4H} 4h candles",
        flush=True,
    )

    for direction in directions:
        checkpoint = out / f"{args.symbol}_1d_{direction}.checkpoint.json.gz"
        result = run_scope(
            frame, args.symbol, "1d", direction,
            top_k=args.top_k,
            checkpoint_path=checkpoint,
        )
        result_path = out / f"{args.symbol}_1d_{direction}.json.gz"
        with gzip.open(result_path, "wt", encoding="utf-8") as stream:
            json.dump(result, stream, allow_nan=False)
        summary.append({
            "direction": direction,
            "status": result.get("status"),
            "output": str(result_path),
            "checkpoint": str(checkpoint),
            "family_level_combinations": result.get("family_level_combinations_available"),
            "variant_level_combinations": result.get("variant_level_combinations_available"),
            "evaluated_variant_combinations": (
                result.get("results", {}).get("TP_SL", {}).get("evaluated_variant_combinations")
            ),
        })
        print(json.dumps(summary[-1], ensure_ascii=False), flush=True)

    print(json.dumps({
        "symbol": args.symbol,
        "timeframe": "1d",
        "year": 2026,
        "provider": "BINANCE_USDM_FUTURES",
        "results": summary,
        "research_only": True,
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
