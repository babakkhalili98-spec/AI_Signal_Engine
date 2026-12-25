#!/usr/bin/env python3
"""Incrementally append closed Binance Spot 15m candles to the canonical archive.

Historical Binance Vision monthly/daily files and live REST candles share the
same raw/<SYMBOL>/ directory. Existing timestamps are never duplicated.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import re
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

INTERVAL_SECONDS = 900
INTERVAL_MS = INTERVAL_SECONDS * 1000
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
ENDPOINTS = [
    "https://data-api.binance.vision/api/v3/klines",
    "https://api.binance.com/api/v3/klines",
]
DAILY_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.csv\.gz$")


def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=5, connect=5, read=5, backoff_factor=1,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-Live-Research/1.1"
    return session


def read_rows(path: Path):
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        return [
            [int(row["timestamp"]), float(row["open"]), float(row["high"]),
             float(row["low"]), float(row["close"]), float(row["volume"])]
            for row in csv.DictReader(stream)
        ]


def latest_raw_file(symbol_dir: Path) -> Path:
    files = list(symbol_dir.glob("*.csv.gz"))
    if not files:
        raise RuntimeError(f"No historical archive files found for {symbol_dir.name}")
    daily = sorted(p for p in files if DAILY_NAME.match(p.name))
    # Daily files represent the current partial month and take precedence over
    # the older monthly archives. This also handles the next month boundary.
    return daily[-1] if daily else sorted(files)[-1]


def archive_last_timestamp(raw_dir: Path, symbol: str) -> int:
    path = latest_raw_file(raw_dir / symbol)
    rows = read_rows(path)
    if not rows:
        raise RuntimeError(f"Latest historical archive is empty for {symbol}: {path.name}")
    return max(int(row[0]) for row in rows)


def fetch_page(session: requests.Session, symbol: str, start_ms: int, now_ms: int):
    errors = []
    for endpoint in ENDPOINTS:
        try:
            response = session.get(
                endpoint,
                params={"symbol": symbol, "interval": "15m", "startTime": start_ms,
                        "endTime": now_ms - 1, "limit": 1000},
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
            raise RuntimeError(
                f"{symbol}: Binance returned no candles although closed 15m data "
                f"was expected from {cursor}"
            )
        for item in batch:
            open_ms = int(item[0])
            close_ms = int(item[6])
            if close_ms >= now_ms:
                continue
            output.append([open_ms // 1000, *[float(item[i]) for i in range(1, 6)]])
        newest = int(batch[-1][0])
        next_cursor = newest + INTERVAL_MS
        if next_cursor <= cursor:
            raise RuntimeError(f"Pagination did not advance for {symbol}")
        cursor = next_cursor
        if len(batch) < 1000:
            break

    output.sort(key=lambda row: row[0])
    deduped = {int(row[0]): row for row in output}
    rows = [deduped[key] for key in sorted(deduped)]
    if rows:
        expected = list(range(start_ms // 1000, rows[-1][0] + INTERVAL_SECONDS, INTERVAL_SECONDS))
        actual = [int(row[0]) for row in rows]
        if actual != expected:
            missing = sorted(set(expected) - set(actual))
            raise RuntimeError(f"{symbol}: {len(missing)} missing 15m timestamps; first={missing[:5]}")
        expected_latest = expected_last_open // 1000
        if actual[-1] != expected_latest:
            raise RuntimeError(
                f"{symbol}: latest closed candle is missing; expected {expected_latest}, got {actual[-1]}"
            )
    return rows


def validate_row(symbol: str, row):
    timestamp, op, hi, lo, cl, vol = row
    if int(timestamp) % INTERVAL_SECONDS:
        raise RuntimeError(f"{symbol}: unaligned timestamp {timestamp}")
    values = [float(op), float(hi), float(lo), float(cl), float(vol)]
    if not all(math.isfinite(x) for x in values):
        raise RuntimeError(f"{symbol}: non-finite OHLCV")
    if min(float(op), float(hi), float(lo), float(cl)) <= 0 or float(vol) < 0:
        raise RuntimeError(f"{symbol}: invalid OHLCV sign")
    if float(hi) < max(float(op), float(cl), float(lo)) or float(lo) > min(float(op), float(cl), float(hi)):
        raise RuntimeError(f"{symbol}: inconsistent OHLC range")


def validate_continuity(symbol: str, previous_timestamp: int, rows):
    ordered = sorted(rows, key=lambda row: int(row[0]))
    expected = previous_timestamp + INTERVAL_SECONDS
    for row in ordered:
        if int(row[0]) != expected:
            raise RuntimeError(
                f"{symbol}: expected next 15m timestamp {expected}, got {row[0]}"
            )
        expected += INTERVAL_SECONDS


def write_daily_rows(raw_dir: Path, symbol: str, rows):
    by_day = defaultdict(list)
    for row in rows:
        day = datetime.fromtimestamp(int(row[0]), timezone.utc).date().isoformat()
        by_day[day].append(row)

    for day, incoming in by_day.items():
        path = raw_dir / symbol / f"{day}.csv.gz"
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="RnD/binance_vision_universe_100.json")
    parser.add_argument("--raw-dir", default="data/historical/binance_vision_100_all/raw")
    parser.add_argument("--legacy-dir", default="data/live/binance_100_15m")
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
    raw_dir = Path(args.raw_dir)
    legacy_dir = Path(args.legacy_dir)
    summary = {
        "provider": "Binance Spot public REST klines",
        "source_interval": "15m",
        "storage": "canonical historical raw/<SYMBOL>/ daily files",
        "symbols_expected": 100,
        "symbols_updated": 0,
        "new_candles": 0,
        "migrated_legacy_candles": 0,
        "latest_closed_candle_utc": None,
        "status": "RUNNING",
        "errors": [],
    }

    staged = {}
    latest_by_symbol = {}
    legacy_paths = []
    for index, symbol in enumerate(symbols, start=1):
        try:
            archive_last = archive_last_timestamp(raw_dir, symbol)
            legacy_path = legacy_dir / f"{symbol}.csv.gz"
            legacy_rows = [r for r in read_rows(legacy_path) if int(r[0]) > archive_last]
            legacy_rows.sort(key=lambda row: int(row[0]))
            if legacy_rows:
                validate_continuity(symbol, archive_last, legacy_rows)
                for row in legacy_rows:
                    validate_row(symbol, row)
                legacy_paths.append(legacy_path)

            last_seen = int(legacy_rows[-1][0]) if legacy_rows else archive_last
            fetched = fetch_closed_candles(session, symbol, (last_seen + INTERVAL_SECONDS) * 1000, now_ms)
            for row in fetched:
                validate_row(symbol, row)
            if fetched:
                validate_continuity(symbol, last_seen, fetched)

            combined = legacy_rows + fetched
            if combined:
                validate_continuity(symbol, archive_last, combined)
            staged[symbol] = combined
            summary["symbols_updated"] += 1
            summary["new_candles"] += len(fetched)
            summary["migrated_legacy_candles"] += len(legacy_rows)
            latest_by_symbol[symbol] = int(combined[-1][0]) if combined else archive_last
            print(
                f"[{index}/100] {symbol}: +{len(fetched)} new, "
                f"{len(legacy_rows)} migrated; last={latest_by_symbol[symbol]}",
                flush=True,
            )
        except Exception as exc:
            summary["errors"].append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[{index}/100] {symbol}: ERROR {exc}", flush=True)

    if summary["errors"]:
        summary["status"] = "FAILED"
        Path(args.status).parent.mkdir(parents=True, exist_ok=True)
        Path(args.status).write_text(json.dumps(summary, indent=2), encoding="utf-8")
        raise SystemExit(f"Refusing partial update: {len(summary['errors'])} symbol errors")

    for symbol, rows in staged.items():
        if rows:
            write_daily_rows(raw_dir, symbol, rows)

    # Remove the old parallel copy only after all 100 symbols have been merged.
    for path in legacy_paths:
        path.unlink(missing_ok=True)

    latest = min(latest_by_symbol.values()) if latest_by_symbol else None
    summary["latest_closed_candle_utc"] = (
        datetime.fromtimestamp(latest, timezone.utc).isoformat() if latest is not None else None
    )
    summary["symbols_with_same_latest_candle"] = sum(
        1 for value in latest_by_symbol.values() if value == latest
    )
    summary["status"] = "SUCCESS"
    summary["updated_at"] = datetime.now(timezone.utc).isoformat()
    Path(args.status).parent.mkdir(parents=True, exist_ok=True)
    Path(args.status).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
