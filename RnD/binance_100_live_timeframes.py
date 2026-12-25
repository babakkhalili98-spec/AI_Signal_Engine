#!/usr/bin/env python3
"""Incrementally derive higher timeframes from the canonical 15m raw candles.

The immutable historical 800-dataset baseline is retained. Newly closed bars
are written as small daily delta files under datasets_live/YYYY-MM-DD/.
"""
from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from RnD.binance_100_live_15m import (
        INTERVAL_SECONDS,
        latest_raw_file,
        read_rows,
    )
except ModuleNotFoundError:
    # Direct execution sets sys.path[0] to the RnD directory.
    from binance_100_live_15m import (
        INTERVAL_SECONDS,
        latest_raw_file,
        read_rows,
    )

TIMEFRAMES = {
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "4h": 14400,
    "6h": 21600,
    "8h": 28800,
    "12h": 43200,
    "1d": 86400,
}
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def aggregate_candles(symbol: str, timeframe: str, start: int, rows):
    seconds = TIMEFRAMES[timeframe]
    expected = list(range(start, start + seconds, INTERVAL_SECONDS))
    ordered = sorted(rows, key=lambda row: int(row[0]))
    actual = [int(row[0]) for row in ordered]
    if actual != expected:
        raise RuntimeError(
            f"{symbol} {timeframe} {start}: expected {len(expected)} source candles, "
            f"received {len(actual)}; first_missing="
            f"{next((x for x in expected if x not in set(actual)), None)}"
        )
    return [
        start,
        float(ordered[0][1]),
        max(float(row[2]) for row in ordered),
        min(float(row[3]) for row in ordered),
        float(ordered[-1][4]),
        sum(float(row[5]) for row in ordered),
    ]


def last_timestamp(path: Path):
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        last = None
        for row in csv.DictReader(stream):
            value = row["timestamp"]
            try:
                last = int(value)
            except ValueError:
                # The historical builder writes pandas UTC timestamps as ISO text;
                # the incremental delta files use Unix seconds.
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                last = int(parsed.timestamp())
        return last


def read_source_map(raw_dir: Path, symbol: str, start: int, end: int):
    first_day = datetime.fromtimestamp(start, timezone.utc).date()
    last_day = datetime.fromtimestamp(end - INTERVAL_SECONDS, timezone.utc).date()
    rows_by_timestamp = {}
    day = first_day
    while day <= last_day:
        path = raw_dir / symbol / f"{day.isoformat()}.csv.gz"
        if not path.exists():
            raise RuntimeError(f"{symbol}: missing canonical 15m daily file {path.name}")
        for row in read_rows(path):
            timestamp = int(row[0])
            if start <= timestamp < end:
                rows_by_timestamp[timestamp] = row
        day += timedelta(days=1)
    return rows_by_timestamp


def write_delta_rows(root: Path, symbol: str, timeframe: str, rows):
    by_day = defaultdict(list)
    for row in rows:
        day = datetime.fromtimestamp(int(row[0]), timezone.utc).date().isoformat()
        by_day[day].append(row)
    for day, incoming in by_day.items():
        path = root / day / f"{symbol}_{timeframe}.csv.gz"
        merged = {int(row[0]): row for row in read_rows(path)}
        for row in incoming:
            merged[int(row[0])] = row
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        with gzip.open(temp, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(COLUMNS)
            for timestamp in sorted(merged):
                writer.writerow(merged[timestamp])
        temp.replace(path)


def main():
    root = Path("data/historical/binance_vision_100_all")
    raw_dir = root / "raw"
    base_dir = root / "datasets"
    delta_dir = root / "datasets_live"
    manifest = json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols = [str(x).upper() for x in manifest["symbols"]]
    if len(symbols) != 100 or len(set(symbols)) != 100:
        raise RuntimeError("Expected exactly 100 unique symbols")

    latest_by_symbol = {}
    for symbol in symbols:
        rows = read_rows(latest_raw_file(raw_dir / symbol))
        if not rows:
            raise RuntimeError(f"{symbol}: latest raw file is empty")
        latest_by_symbol[symbol] = int(rows[-1][0])
    common_latest = min(latest_by_symbol.values())
    common_end = common_latest + INTERVAL_SECONDS

    staged = {}
    added_by_tf = {tf: 0 for tf in TIMEFRAMES}
    for symbol in symbols:
        symbol_rows = {}
        next_by_tf = {}
        for tf, seconds in TIMEFRAMES.items():
            base_path = base_dir / f"{symbol}_{tf}.csv.gz"
            base_last = last_timestamp(base_path)
            delta_paths = sorted(delta_dir.glob(f"*/{symbol}_{tf}.csv.gz"))
            delta_last = last_timestamp(delta_paths[-1]) if delta_paths else None
            previous = max(x for x in (base_last, delta_last) if x is not None)
            next_by_tf[tf] = previous + seconds

        source_map = read_source_map(
            raw_dir, symbol, min(next_by_tf.values()), common_end
        )
        for tf, seconds in TIMEFRAMES.items():
            next_start = next_by_tf[tf]
            new_rows = []
            while next_start + seconds <= common_end:
                expected = range(next_start, next_start + seconds, INTERVAL_SECONDS)
                source = [source_map[t] for t in expected if t in source_map]
                candle = aggregate_candles(symbol, tf, next_start, source)
                new_rows.append(candle)
                next_start += seconds
            symbol_rows[tf] = new_rows
            added_by_tf[tf] += len(new_rows)
        staged[symbol] = symbol_rows

    # All symbols/timeframes are validated before any delta file is changed.
    for symbol, tf_rows in staged.items():
        for tf, rows in tf_rows.items():
            if rows:
                write_delta_rows(delta_dir, symbol, tf, rows)

    latest_utc = datetime.fromtimestamp(common_latest, timezone.utc).isoformat()
    summary = {
        "status": "SUCCESS",
        "source_interval": "15m",
        "symbols_expected": 100,
        "symbols_updated": 100,
        "timeframes": list(TIMEFRAMES),
        "bars_added_by_timeframe": added_by_tf,
        "total_bars_added": sum(added_by_tf.values()),
        "latest_common_source_candle_utc": latest_utc,
        "derived_storage": "data/historical/binance_vision_100_all/datasets_live/YYYY-MM-DD/",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    # Publish one canonical catalog so every consumer discovers historical base
    # candles and live deltas through a single documented root and reader.
    base_counts = {
        tf: sum(1 for _ in base_dir.glob(f"*_{tf}.csv.gz"))
        for tf in TIMEFRAMES
    }
    delta_counts = {
        tf: sum(1 for _ in delta_dir.glob(f"*/ *_{tf}.csv.gz"))
        for tf in TIMEFRAMES
    }
    # pathlib's glob does not treat whitespace as a wildcard; count explicitly.
    delta_counts = {
        tf: sum(1 for day_dir in delta_dir.iterdir() if day_dir.is_dir()
                for _ in day_dir.glob(f"*_{tf}.csv.gz"))
        if delta_dir.exists() else 0
        for tf in TIMEFRAMES
    }
    catalog = {
        "schema_version": 1,
        "canonical_root": str(root),
        "raw_15m": "raw/<SYMBOL>/YYYY-MM-DD.csv.gz",
        "historical_base": "datasets/<SYMBOL>_<TIMEFRAME>.csv.gz",
        "live_higher_timeframe_deltas": "datasets_live/YYYY-MM-DD/<SYMBOL>_<TIMEFRAME>.csv.gz",
        "logical_read_interface": "RnD.canonical_candle_reader.CanonicalCandleReader",
        "supported_timeframes": ["15m", *TIMEFRAMES.keys()],
        "symbols_expected": 100,
        "historical_base_files_by_timeframe": base_counts,
        "live_delta_files_by_timeframe": delta_counts,
        "last_live_update_utc": summary["updated_at"],
        "latest_common_source_candle_utc": latest_utc,
        "storage_semantics": (
            "One logical canonical archive: immutable historical base plus "
            "date-partitioned live deltas. Consumers must use CanonicalCandleReader; "
            "do not read either storage layer independently."
        ),
    }
    (root / "CANONICAL_DATA_CATALOG.json").write_text(
        json.dumps(catalog, indent=2), encoding="utf-8"
    )
    summary["canonical_catalog"] = str(root / "CANONICAL_DATA_CATALOG.json")
    summary["historical_base_files_by_timeframe"] = base_counts
    summary["live_delta_files_by_timeframe"] = delta_counts

    out = Path("data/live/binance_100_timeframes_status.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
