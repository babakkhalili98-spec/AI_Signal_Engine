"""Download and validate public Binance spot OHLCV history for R&D.

Data acquisition only: this module never creates signals or places orders.
All timestamps are UTC candle-open times. The requested end date is inclusive.
"""
from __future__ import annotations
import argparse
import gzip
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.binance.com/api/v3/klines"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT", "LTCUSDT"]
DEFAULT_INTERVALS = ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
COLUMNS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trade_count", "taker_buy_base", "taker_buy_quote", "ignore"]
INTERVAL_MS = {"15m": 900000, "30m": 1800000, "1h": 3600000, "2h": 7200000, "4h": 14400000, "6h": 21600000, "8h": 28800000, "12h": 43200000, "1d": 86400000}

def _utc_ms(value: str, *, end_exclusive: bool = False) -> int:
    parsed = date.fromisoformat(value)
    dt = datetime.combine(parsed + (timedelta(days=1) if end_exclusive else timedelta()), datetime.min.time(), tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)

def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=5, connect=5, read=5, backoff_factor=0.7, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset(["GET"]))
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "AI-Signal-Engine-RnD/1.0"})
    return session

def fetch_klines(session: requests.Session, symbol: str, interval: str, start_ms: int, end_ms: int, pause: float = 0.12) -> pd.DataFrame:
    if interval not in INTERVAL_MS:
        raise ValueError(f"Unsupported interval: {interval}")
    rows: list[list[Any]] = []
    cursor = start_ms
    while cursor < end_ms:
        response = session.get(BASE_URL, params={"symbol": symbol, "interval": interval, "startTime": cursor, "endTime": end_ms - 1, "limit": 1000}, timeout=30)
        response.raise_for_status()
        batch = response.json()
        if not batch:
            break
        rows.extend(batch)
        next_cursor = int(batch[-1][0]) + INTERVAL_MS[interval]
        if next_cursor <= cursor:
            raise RuntimeError(f"Pagination did not advance for {symbol} {interval}")
        cursor = next_cursor
        if len(batch) < 1000:
            break
        time.sleep(pause)
    if not rows:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
    frame = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates(subset=["open_time"]).sort_values("open_time")
    for col in ("open", "high", "low", "close", "volume"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["timestamp"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    frame = frame[(frame["open_time"] >= start_ms) & (frame["open_time"] < end_ms)]
    return frame[["timestamp", "open", "high", "low", "close", "volume"]].reset_index(drop=True)

def validate_frame(frame: pd.DataFrame, interval: str) -> dict[str, Any]:
    if frame.empty:
        return {"status": "FAILED", "reason": "EMPTY_DATA", "rows": 0, "gaps": 0}
    invalid = (frame[["open", "high", "low", "close", "volume"]].isna().any().any()
        or (frame["high"] < frame["low"]).any() or (frame["open"] > frame["high"]).any()
        or (frame["open"] < frame["low"]).any() or (frame["close"] > frame["high"]).any()
        or (frame["close"] < frame["low"]).any() or (frame["volume"] < 0).any())
    delta = frame["timestamp"].diff().dropna()
    gaps = int((delta > pd.Timedelta(milliseconds=INTERVAL_MS[interval])).sum())
    duplicates = int(frame["timestamp"].duplicated().sum())
    return {"status": "FAILED" if invalid or gaps or duplicates else "VALID",
        "reason": "INVALID_OHLCV" if invalid else ("TIME_GAPS" if gaps else ("DUPLICATES" if duplicates else None)),
        "rows": int(len(frame)), "gaps": gaps, "duplicates": duplicates,
        "first_timestamp": frame["timestamp"].iloc[0].isoformat(), "last_timestamp": frame["timestamp"].iloc[-1].isoformat()}

def collect(output: Path, start_date: str, end_date: str, symbols: list[str] | None = None, intervals: list[str] | None = None) -> dict[str, Any]:
    symbols = symbols or DEFAULT_SYMBOLS
    intervals = intervals or DEFAULT_INTERVALS
    start_ms, end_ms = _utc_ms(start_date), _utc_ms(end_date, end_exclusive=True)
    if start_ms >= end_ms:
        raise ValueError("start_date must be earlier than end_date")
    output.mkdir(parents=True, exist_ok=True)
    session = make_session()
    manifest: dict[str, Any] = {"provider": "Binance Spot public REST API", "market": "spot", "start_date": start_date, "end_date_inclusive": end_date, "symbols": symbols, "timeframes": intervals, "retrieved_at": datetime.now(timezone.utc).isoformat(), "data_only_no_orders": True, "datasets": {}}
    for symbol in symbols:
        for interval in intervals:
            key = f"{symbol}_{interval}"
            frame = fetch_klines(session, symbol, interval, start_ms, end_ms)
            quality = validate_frame(frame, interval)
            target = output / f"{key}.csv.gz"
            if not frame.empty:
                with gzip.open(target, "wt", encoding="utf-8", newline="") as stream:
                    frame.to_csv(stream, index=False)
                quality["file"] = target.name
            manifest["datasets"][key] = quality
            print(f"{key}: {quality['status']} ({quality['rows']} candles, {quality['gaps']} gaps)", flush=True)
    manifest["overall_status"] = "VALID" if manifest["datasets"] and all(x["status"] == "VALID" for x in manifest["datasets"].values()) else "REVIEW_REQUIRED"
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--end", default=date.today().isoformat(), help="Inclusive UTC calendar date")
    parser.add_argument("--output", default="artifacts/binance_history")
    args = parser.parse_args()
    result = collect(Path(args.output), args.start, args.end)
    print(f"Dataset status: {result['overall_status']}")
    if result["overall_status"] != "VALID":
        raise SystemExit(2)

if __name__ == "__main__":
    main()
