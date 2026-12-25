#!/usr/bin/env python3
"""Incrementally synchronize closed Binance Spot 15m candles for the 100-symbol R&D universe.

Historical Binance Vision archives remain immutable. New closed candles are stored
separately under data/live/binance_100_15m/<SYMBOL>.csv.gz.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

INTERVAL_MS = 15 * 60 * 1000
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
ENDPOINTS = [
    "https://data-api.binance.vision/api/v3/klines",
    "https://api.binance.com/api/v3/klines",
]


def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=5, connect=5, read=5, backoff_factor=1,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-Live-Research/1.0"
    return session


def read_last_timestamp(path: Path) -> int | None:
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        last = None
        for row in rows:
            last = int(row["timestamp"])
    return last


def archive_last_timestamp(raw_dir: Path, symbol: str) -> int:
    files = sorted((raw_dir / symbol).glob("*.csv.gz"))
    if not files:
        raise RuntimeError(f"No historical archive files found for {symbol}")
    last = read_last_timestamp(files[-1])
    if last is None:
        raise RuntimeError(f"Latest historical archive is empty for {symbol}")
    return last


def fetch_page(session: requests.Session, symbol: str, start_ms: int, now_ms: int):
    errors = []
    for endpoint in ENDPOINTS:
        try:
            response = session.get(
                endpoint,
                params={"symbol": symbol, "interval": "15m", "startTime": start_ms, "endTime": now_ms - 1, "limit": 1000},
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise RuntimeError(f"Unexpected Binance response: {payload}")
            return payload
        except Exception as exc:
            errors.append(f"{endpoint}: {type(exc).__name__}: {exc}")
    raise RuntimeError("All Binance kline endpoints failed: " + " | ".join(errors))


def fetch_closed_candles(session: requests.Session, symbol: str, start_ms: int, now_ms: int):
    expected_last_open = (now_ms // INTERVAL_MS) * INTERVAL_MS - INTERVAL_MS
    if start_ms > expected_last_open:
        return []
    output = []
    cursor = start_ms
    while cursor <= expected_last_open:
        batch = fetch_page(session, symbol, cursor, now_ms)
        if not batch:
            break
        for item in batch:
            open_ms = int(item[0])
            close_ms = int(item[6])
            if close_ms >= now_ms:
                continue
            values = [float(item[i]) for i in range(1, 6)]
            output.append([open_ms // 1000, *values])
        newest = int(batch[-1][0])
        next_cursor = newest + INTERVAL_MS
        if next_cursor <= cursor:
            raise RuntimeError(f"Pagination did not advance for {symbol}")
        cursor = next_cursor
        if len(batch) < 1000:
            break

    output.sort(key=lambda row: row[0])
    deduped = {}
    for row in output:
        deduped[row[0]] = row
    rows = [deduped[key] for key in sorted(deduped)]
    if rows:
        expected = list(range(start_ms // 1000, rows[-1][0] + 900, 900))
        actual = [row[0] for row in rows]
        if actual != expected:
            missing = sorted(set(expected) - set(actual))
            raise RuntimeError(f"{symbol}: {len(missing)} missing 15m timestamps; first={missing[:5]}")
    return rows


def validate_row(symbol: str, row):
    timestamp, op, hi, lo, cl, vol = row
    if timestamp % 900:
        raise RuntimeError(f"{symbol}: unaligned timestamp {timestamp}")
    values = [op, hi, lo, cl, vol]
    if not all(math.isfinite(x) for x in values):
        raise RuntimeError(f"{symbol}: non-finite OHLCV")
    if min(op, hi, lo, cl) <= 0 or vol < 0:
        raise RuntimeError(f"{symbol}: invalid OHLCV sign")
    if hi < max(op, cl, lo) or lo > min(op, cl, hi):
        raise RuntimeError(f"{symbol}: inconsistent OHLC range")


def write_symbol(path: Path, existing_path: Path, rows):
    old_rows = []
    if existing_path.exists():
        with gzip.open(existing_path, "rt", encoding="utf-8", newline="") as stream:
            old_rows = list(csv.DictReader(stream))
    by_timestamp = {
        int(row["timestamp"]): [int(row["timestamp"]), float(row["open"]), float(row["high"]),
                                float(row["low"]), float(row["close"]), float(row["volume"])]
        for row in old_rows
    }
    for row in rows:
        by_timestamp[int(row[0])] = row
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(temp, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for timestamp in sorted(by_timestamp):
            writer.writerow(by_timestamp[timestamp])
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="RnD/binance_vision_universe_100.json")
    parser.add_argument("--raw-dir", default="data/historical/binance_vision_100_all/raw")
    parser.add_argument("--output", default="data/live/binance_100_15m")
    parser.add_argument("--status", default="data/live/binance_100_15m_status.json")
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    symbols = manifest.get("symbols") if isinstance(manifest, dict) else manifest
    if not isinstance(symbols, list):
        raise RuntimeError("Universe manifest must contain a symbols list")
    symbols = [str(symbol).upper() for symbol in symbols]
    if len(symbols) != 100 or len(set(symbols)) != 100:
        raise RuntimeError(f"Expected exactly 100 unique symbols; got {len(symbols)}")

    now_ms = int(time.time() * 1000)
    session = make_session()
    output_dir = Path(args.output)
    raw_dir = Path(args.raw_dir)
    summary = {
        "provider": "Binance Spot public REST klines",
        "source_interval": "15m",
        "symbols_expected": 100,
        "symbols_updated": 0,
        "new_candles": 0,
        "latest_closed_candle_utc": None,
        "status": "RUNNING",
        "errors": [],
    }

    # Stage all symbol results in memory first: no partial files are written if any
    # symbol fails validation or has a gap.
    staged = {}
    for index, symbol in enumerate(symbols, start=1):
        try:
            archive_last = archive_last_timestamp(raw_dir, symbol)
            live_path = output_dir / f"{symbol}.csv.gz"
            live_last = read_last_timestamp(live_path)
            last_seen = max(archive_last, live_last if live_last is not None else archive_last)
            start_ms = (last_seen + 900) * 1000
            rows = fetch_closed_candles(session, symbol, start_ms, now_ms)
            for row in rows:
                validate_row(symbol, row)
            staged[symbol] = rows
            summary["symbols_updated"] += 1
            summary["new_candles"] += len(rows)
            print(f"[{index}/100] {symbol}: +{len(rows)} closed 15m candles (last={rows[-1][0] if rows else last_seen})", flush=True)
        except Exception as exc:
            summary["errors"].append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[{index}/100] {symbol}: ERROR {exc}", flush=True)

    if summary["errors"]:
        summary["status"] = "FAILED"
        Path(args.status).parent.mkdir(parents=True, exist_ok=True)
        Path(args.status).write_text(json.dumps(summary, indent=2), encoding="utf-8")
        raise SystemExit(f"Refusing partial update: {len(summary['errors'])} symbol errors")

    for symbol, rows in staged.items():
        write_symbol(output_dir / f"{symbol}.csv.gz", output_dir / f"{symbol}.csv.gz", rows)

    if summary["new_candles"]:
        latest = max(
            (read_last_timestamp(output_dir / f"{symbol}.csv.gz") for symbol in symbols),
            default=None,
        )
        summary["latest_closed_candle_utc"] = datetime.fromtimestamp(latest, timezone.utc).isoformat() if latest else None
    else:
        summary["latest_closed_candle_utc"] = datetime.fromtimestamp(
            (now_ms // INTERVAL_MS) * INTERVAL_MS / 1000 - 900, timezone.utc
        ).isoformat()
    summary["status"] = "SUCCESS"
    summary["updated_at"] = datetime.now(timezone.utc).isoformat()
    Path(args.status).parent.mkdir(parents=True, exist_ok=True)
    Path(args.status).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
