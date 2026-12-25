"""Forecast-only candle research sweep. No orders, simulated positions or PnL.

Evaluates simple, predeclared indicator events against future candle returns.
Results are research evidence only and never update operational DNA or scores.
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader

TIMEFRAMES = ["30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
HORIZONS = [1, 3, 6, 12]
MIN_EVENTS = 30


def _rsi(close: pd.Series, period: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def _event_sets(frame: pd.DataFrame) -> dict[str, dict[str, pd.Series]]:
    close = frame["close"]
    events: dict[str, dict[str, pd.Series]] = {}
    for fast, slow in ((5, 20), (10, 30), (20, 50)):
        f = close.ewm(span=fast, adjust=False, min_periods=slow).mean()
        s = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        key = f"ema_cross_fast_{fast}_slow_{slow}"
        events[key] = {"BUY": f > s, "SELL": f < s}
    for period in (7, 14, 21):
        rsi = _rsi(close, period)
        for threshold in (30, 40):
            events[f"rsi_{period}_oversold_{threshold}"] = {
                "BUY": rsi < threshold, "SELL": pd.Series(False, index=frame.index)
            }
        for threshold in (60, 70):
            events[f"rsi_{period}_overbought_{threshold}"] = {
                "BUY": pd.Series(False, index=frame.index), "SELL": rsi > threshold
            }
    for period in (20, 50):
        mean = close.rolling(period, min_periods=period).mean()
        std = close.rolling(period, min_periods=period).std(ddof=0)
        z = (close - mean) / std.replace(0, float("nan"))
        for threshold in (1.5, 2.0):
            events[f"bollinger_{period}_z_{threshold}"] = {
                "BUY": z < -threshold, "SELL": z > threshold
            }
    return events


def _metric(values: pd.Series) -> dict[str, Any]:
    values = values.dropna()
    n = int(len(values))
    if not n:
        return {"samples": 0, "mean_forward_return": None,
                "median_forward_return": None, "directional_hit_rate": None}
    return {
        "samples": n,
        "mean_forward_return": float(values.mean()),
        "median_forward_return": float(values.median()),
        "directional_hit_rate": float((values > 0).mean()),
    }


def evaluate_symbol(reader: CanonicalCandleReader, symbol: str, timeframe: str) -> list[dict]:
    rows = reader.load_candles(symbol, timeframe, validate_gaps=True)
    frame = pd.DataFrame(rows)
    if len(frame) < 250:
        return []
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    n = len(frame)
    train_end, validation_end = int(n * 0.6), int(n * 0.8)
    events = _event_sets(frame)
    results = []
    close = frame["close"]
    for tool, directions in events.items():
        for direction, event in directions.items():
            selected = event.fillna(False)
            for horizon in HORIZONS:
                # Forward returns are labels only; they are never used to place trades.
                forward = close.shift(-horizon) / close - 1
                signed = forward if direction == "BUY" else -forward
                valid = selected & signed.notna()
                # Purge the final horizon bars from each split so labels
                # never consume prices from the following chronological split.
                for split, left, right in (
                    ("train", 0, max(0, train_end - horizon)),
                    ("validation", train_end, max(train_end, validation_end - horizon)),
                    ("oos", validation_end, max(validation_end, n - horizon)),
                ):
                    values = signed.iloc[left:right][valid.iloc[left:right]]
                    metrics = _metric(values)
                    results.append({
                        "symbol": symbol, "timeframe": timeframe,
                        "direction": direction, "tool": tool,
                        "horizon_bars": horizon, "split": split, **metrics,
                        "evidence_status": "INSUFFICIENT_SAMPLE" if metrics["samples"] < MIN_EVENTS else "RESEARCH_ONLY",
                    })
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="data/historical/binance_vision_100_all")
    parser.add_argument("--symbols", nargs="*", default=None)
    parser.add_argument("--timeframes", nargs="*", default=TIMEFRAMES)
    parser.add_argument("--output", default="data/research/candle_baseline")
    args = parser.parse_args()
    manifest = json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols = [str(x).upper() for x in (args.symbols or manifest["symbols"])]
    reader = CanonicalCandleReader(
        args.root, market="CRYPTO", asset_class="CRYPTO", provider="BINANCE_SPOT"
    )
    all_results = []
    coverage = []
    for symbol in symbols:
        for timeframe in args.timeframes:
            try:
                rows = reader.load_candles(symbol, timeframe, validate_gaps=True)
                coverage.append({"symbol": symbol, "timeframe": timeframe,
                                 "candles": len(rows), "status": "VALID"})
                all_results.extend(evaluate_symbol(reader, symbol, timeframe))
            except Exception as exc:
                coverage.append({"symbol": symbol, "timeframe": timeframe,
                                 "candles": 0, "status": "REJECTED",
                                 "error": f"{type(exc).__name__}: {exc}"})
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {
        "run_id": f"candle-baseline-{stamp}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": {"symbols": symbols, "timeframes": args.timeframes,
                  "directions": ["BUY", "SELL"], "horizons_bars": HORIZONS},
        "method": "indicator event vs forward-return labels; chronological 60/20/20 split",
        "execution_mode": "FORECAST_EVALUATION_ONLY_NO_ORDERS_NO_SIMULATED_POSITIONS",
        "dna_state": "RESEARCH_ONLY_PENDING_USER_APPROVAL",
        "coverage": coverage,
        "results": all_results,
        "summary": {
            "asset_timeframe_pairs": len(coverage),
            "valid_pairs": sum(x["status"] == "VALID" for x in coverage),
            "rejected_pairs": sum(x["status"] == "REJECTED" for x in coverage),
            "evaluations": len(all_results),
        },
    }
    path = output / f"{payload['run_id']}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
    summary_path = output / "latest_summary.json"
    summary_path.write_text(json.dumps({
        "run_id": payload["run_id"],
        "created_at": payload["created_at"],
        "scope": payload["scope"],
        "method": payload["method"],
        "execution_mode": payload["execution_mode"],
        "dna_state": payload["dna_state"],
        "summary": payload["summary"],
        "coverage": coverage,
        "report_artifact": path.name,
    }, indent=2), encoding="utf-8")
    print(json.dumps({**payload["summary"], "report": str(path),
                      "summary_file": str(summary_path)}, indent=2))


if __name__ == "__main__":
    main()
